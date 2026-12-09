"""OBE Question Paper Management: question bank, CO/BTL tagging, blueprints, and coverage."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import BloomLevel


@dataclass
class QuestionItem:
    """Question bank entry tagged with CO, Bloom's Taxonomy Level, and difficulty."""

    question_id: str
    course_code: str
    text: str
    marks: float
    co_code: str
    bloom_level: BloomLevel = BloomLevel.UNDERSTAND
    difficulty: str = "medium"  # easy | medium | hard
    unit_number: int = 1
    topic: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "question_id": self.question_id,
            "course_code": self.course_code,
            "text": self.text,
            "marks": self.marks,
            "co_code": self.co_code,
            "bloom_level": self.bloom_level.value,
            "difficulty": self.difficulty,
            "unit_number": self.unit_number,
            "topic": self.topic,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuestionItem":
        return cls(
            question_id=data["question_id"],
            course_code=data["course_code"],
            text=data["text"],
            marks=float(data["marks"]),
            co_code=data["co_code"],
            bloom_level=BloomLevel(data.get("bloom_level", BloomLevel.UNDERSTAND.value)),
            difficulty=data.get("difficulty", "medium"),
            unit_number=int(data.get("unit_number", 1)),
            topic=data.get("topic", ""),
        )


@dataclass
class QuestionPaper:
    """Generated OBE question paper and blueprint coverage metrics."""

    paper_id: str
    course_code: str
    title: str
    total_marks: float
    question_ids: List[str] = field(default_factory=list)
    co_distribution: Dict[str, float] = field(default_factory=dict)
    bloom_distribution: Dict[str, float] = field(default_factory=dict)
    difficulty_distribution: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "course_code": self.course_code,
            "title": self.title,
            "total_marks": self.total_marks,
            "question_ids": list(self.question_ids),
            "co_distribution": dict(self.co_distribution),
            "bloom_distribution": dict(self.bloom_distribution),
            "difficulty_distribution": dict(self.difficulty_distribution),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuestionPaper":
        return cls(**data)


class QuestionBankManager:
    """Manages OBE question banks, automated paper blueprint assembly, and CO coverage analysis."""

    def __init__(self) -> None:
        self.questions: Dict[str, QuestionItem] = {}
        self.papers: Dict[str, QuestionPaper] = {}

    def add_question(
        self,
        question_id: str,
        course_code: str,
        text: str,
        marks: float,
        co_code: str,
        bloom_level: BloomLevel | str = BloomLevel.UNDERSTAND,
        difficulty: str = "medium",
        unit_number: int = 1,
        topic: str = "",
    ) -> QuestionItem:
        if question_id in self.questions:
            raise ConflictError(f"Question '{question_id}' already exists.")
        if marks <= 0:
            raise ValidationError("Question marks must be positive.")
        if difficulty not in {"easy", "medium", "hard"}:
            raise ValidationError("difficulty must be 'easy', 'medium', or 'hard'.")
        bloom = bloom_level if isinstance(bloom_level, BloomLevel) else BloomLevel(bloom_level)
        q = QuestionItem(
            question_id=question_id,
            course_code=course_code,
            text=text,
            marks=float(marks),
            co_code=co_code,
            bloom_level=bloom,
            difficulty=difficulty,
            unit_number=int(unit_number),
            topic=topic,
        )
        self.questions[question_id] = q
        return q

    def list_questions(
        self,
        course_code: Optional[str] = None,
        co_code: Optional[str] = None,
        bloom_level: Optional[BloomLevel | str] = None,
        difficulty: Optional[str] = None,
    ) -> List[QuestionItem]:
        bloom = (
            bloom_level
            if (bloom_level is None or isinstance(bloom_level, BloomLevel))
            else BloomLevel(bloom_level)
        )
        res = []
        for q in self.questions.values():
            if course_code and q.course_code != course_code:
                continue
            if co_code and q.co_code != co_code:
                continue
            if bloom and q.bloom_level != bloom:
                continue
            if difficulty and q.difficulty != difficulty:
                continue
            res.append(q)
        res.sort(key=lambda item: (item.course_code, item.unit_number, item.question_id))
        return res

    def generate_question_paper(
        self,
        paper_id: str,
        course_code: str,
        title: str,
        blueprint: Sequence[Dict[str, Any]],
    ) -> QuestionPaper:
        """Assemble a question paper matching a blueprint of slots.

        Each blueprint entry:
          {"co_code": "CO1", "marks": 10, "bloom_level": ... (opt), "difficulty": ... (opt)}
        """
        if paper_id in self.papers:
            raise ConflictError(f"Question paper '{paper_id}' already exists.")
        pool = self.list_questions(course_code=course_code)
        used_ids: set[str] = set()
        selected: List[QuestionItem] = []

        for spec in blueprint:
            req_marks = float(spec["marks"])
            req_co = spec.get("co_code")
            req_btl = spec.get("bloom_level")
            if req_btl and not isinstance(req_btl, BloomLevel):
                req_btl = BloomLevel(req_btl)
            req_diff = spec.get("difficulty")

            candidates = [
                q
                for q in pool
                if q.question_id not in used_ids
                and (req_co is None or q.co_code == req_co)
                and (req_btl is None or q.bloom_level == req_btl)
                and (req_diff is None or q.difficulty == req_diff)
            ]
            # Try exact match first, otherwise combine smaller questions up to req_marks
            exact = next((q for q in candidates if abs(q.marks - req_marks) < 1e-6), None)
            if exact:
                selected.append(exact)
                used_ids.add(exact.question_id)
                continue

            acc = 0.0
            chosen_subset: List[QuestionItem] = []
            for q in sorted(candidates, key=lambda x: x.marks, reverse=True):
                if acc + q.marks <= req_marks + 1e-6:
                    chosen_subset.append(q)
                    acc += q.marks
                if abs(acc - req_marks) < 1e-6:
                    break
            if abs(acc - req_marks) > 1e-6:
                raise ValidationError(
                    f"Unable to satisfy blueprint slot ({req_co}, {req_marks} marks) from question bank."
                )
            for q in chosen_subset:
                selected.append(q)
                used_ids.add(q.question_id)

        paper = self._build_paper_summary(paper_id, course_code, title, selected)
        self.papers[paper_id] = paper
        return paper

    def _build_paper_summary(
        self,
        paper_id: str,
        course_code: str,
        title: str,
        questions: List[QuestionItem],
    ) -> QuestionPaper:
        total_marks = sum(q.marks for q in questions)
        co_dist: Dict[str, float] = {}
        btl_dist: Dict[str, float] = {}
        diff_dist: Dict[str, float] = {}
        for q in questions:
            co_dist[q.co_code] = round(co_dist.get(q.co_code, 0.0) + q.marks, 2)
            btl_dist[q.bloom_level.value] = round(btl_dist.get(q.bloom_level.value, 0.0) + q.marks, 2)
            diff_dist[q.difficulty] = round(diff_dist.get(q.difficulty, 0.0) + q.marks, 2)
        return QuestionPaper(
            paper_id=paper_id,
            course_code=course_code,
            title=title,
            total_marks=round(total_marks, 2),
            question_ids=[q.question_id for q in questions],
            co_distribution=co_dist,
            bloom_distribution=btl_dist,
            difficulty_distribution=diff_dist,
        )

    def analyze_co_coverage(self, paper_id: str, expected_cos: Sequence[str]) -> Dict[str, Any]:
        if paper_id not in self.papers:
            raise NotFoundError(f"Question paper '{paper_id}' not found.")
        paper = self.papers[paper_id]
        covered = set(paper.co_distribution.keys())
        missing = [co for co in expected_cos if co not in covered]
        pct_by_co = {
            co: round((paper.co_distribution.get(co, 0.0) / paper.total_marks) * 100.0, 2)
            if paper.total_marks
            else 0.0
            for co in expected_cos
        }
        return {
            "paper_id": paper.paper_id,
            "course_code": paper.course_code,
            "total_marks": paper.total_marks,
            "covered_cos": sorted(covered),
            "missing_cos": missing,
            "co_percentage_share": pct_by_co,
            "bloom_distribution": paper.bloom_distribution,
            "difficulty_distribution": paper.difficulty_distribution,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "questions": {qid: q.to_dict() for qid, q in self.questions.items()},
            "papers": {pid: p.to_dict() for pid, p in self.papers.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuestionBankManager":
        mgr = cls()
        for qid, qdata in data.get("questions", {}).items():
            mgr.questions[qid] = QuestionItem.from_dict(qdata)
        for pid, pdata in data.get("papers", {}).items():
            mgr.papers[pid] = QuestionPaper.from_dict(pdata)
        return mgr
