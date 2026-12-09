"""Automated assignment, lab record, mini-project, and capstone project evaluation with rubrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import parse_date


@dataclass
class RubricCriterion:
    """Single rubric evaluation criterion."""

    name: str
    max_marks: float
    co_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "max_marks": self.max_marks, "co_code": self.co_code}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RubricCriterion":
        return cls(**data)


@dataclass
class CourseworkTask:
    """Assignment, lab record, mini-project, or major project definition."""

    task_id: str
    course_code: str
    title: str
    task_type: str  # assignment | lab_record | mini_project | capstone_project
    due_date: date
    rubric: List[RubricCriterion] = field(default_factory=list)
    co_codes: List[str] = field(default_factory=list)
    max_plagiarism_pct: float = 20.0

    @property
    def total_max_marks(self) -> float:
        return round(sum(c.max_marks for c in self.rubric), 2)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "course_code": self.course_code,
            "title": self.title,
            "task_type": self.task_type,
            "due_date": self.due_date.isoformat(),
            "rubric": [r.to_dict() for r in self.rubric],
            "co_codes": list(self.co_codes),
            "max_plagiarism_pct": self.max_plagiarism_pct,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CourseworkTask":
        return cls(
            task_id=data["task_id"],
            course_code=data["course_code"],
            title=data["title"],
            task_type=data["task_type"],
            due_date=parse_date(data["due_date"]),
            rubric=[RubricCriterion.from_dict(r) for r in data.get("rubric", [])],
            co_codes=list(data.get("co_codes", [])),
            max_plagiarism_pct=float(data.get("max_plagiarism_pct", 20.0)),
        )


@dataclass
class CourseworkSubmission:
    """Student submission, plagiarism check result, and rubric-based evaluation."""

    task_id: str
    student_id: str
    submitted_date: date
    is_late: bool = False
    plagiarism_pct: float = 0.0
    plagiarism_flagged: bool = False
    rubric_scores: Dict[str, float] = field(default_factory=dict)
    total_marks: float = 0.0
    comments: str = ""
    evaluated: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "student_id": self.student_id,
            "submitted_date": self.submitted_date.isoformat(),
            "is_late": self.is_late,
            "plagiarism_pct": self.plagiarism_pct,
            "plagiarism_flagged": self.plagiarism_flagged,
            "rubric_scores": dict(self.rubric_scores),
            "total_marks": self.total_marks,
            "comments": self.comments,
            "evaluated": self.evaluated,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CourseworkSubmission":
        return cls(
            task_id=data["task_id"],
            student_id=data["student_id"],
            submitted_date=parse_date(data["submitted_date"]),
            is_late=bool(data.get("is_late", False)),
            plagiarism_pct=float(data.get("plagiarism_pct", 0.0)),
            plagiarism_flagged=bool(data.get("plagiarism_flagged", False)),
            rubric_scores={k: float(v) for k, v in data.get("rubric_scores", {}).items()},
            total_marks=float(data.get("total_marks", 0.0)),
            comments=data.get("comments", ""),
            evaluated=bool(data.get("evaluated", False)),
        )


class CourseworkEvaluationManager:
    """Tracks assignments, lab records, mini-projects, and capstone projects with rubric scoring."""

    def __init__(self) -> None:
        self.tasks: Dict[str, CourseworkTask] = {}
        self.submissions: Dict[tuple[str, str], CourseworkSubmission] = {}

    def create_task(
        self,
        task_id: str,
        course_code: str,
        title: str,
        task_type: str,
        due_date: date | str,
        rubric: List[Dict[str, Any]],
        co_codes: Optional[List[str]] = None,
        max_plagiarism_pct: float = 20.0,
    ) -> CourseworkTask:
        if task_id in self.tasks:
            raise ConflictError(f"Coursework task '{task_id}' already exists.")
        if not rubric:
            raise ValidationError("At least one rubric criterion is required.")
        criteria = [
            RubricCriterion(name=r["name"], max_marks=float(r["max_marks"]), co_code=r.get("co_code"))
            for r in rubric
        ]
        task = CourseworkTask(
            task_id=task_id,
            course_code=course_code,
            title=title,
            task_type=task_type,
            due_date=parse_date(due_date),
            rubric=criteria,
            co_codes=list(co_codes or []),
            max_plagiarism_pct=float(max_plagiarism_pct),
        )
        self.tasks[task_id] = task
        return task

    def record_submission_and_evaluate(
        self,
        task_id: str,
        student_id: str,
        submitted_date: date | str,
        rubric_scores: Dict[str, float],
        plagiarism_pct: float = 0.0,
        comments: str = "",
    ) -> CourseworkSubmission:
        if task_id not in self.tasks:
            raise NotFoundError(f"Coursework task '{task_id}' not found.")
        task = self.tasks[task_id]
        sub_date = parse_date(submitted_date)
        crit_map = {c.name: c.max_marks for c in task.rubric}
        for cname, val in rubric_scores.items():
            if cname not in crit_map:
                raise ValidationError(f"Unknown rubric criterion '{cname}'.")
            if val < 0 or val > crit_map[cname]:
                raise ValidationError(f"Score for '{cname}' must be between 0 and {crit_map[cname]}.")

        total = round(sum(float(v) for v in rubric_scores.values()), 2)
        sub = CourseworkSubmission(
            task_id=task_id,
            student_id=student_id,
            submitted_date=sub_date,
            is_late=sub_date > task.due_date,
            plagiarism_pct=round(float(plagiarism_pct), 2),
            plagiarism_flagged=float(plagiarism_pct) > task.max_plagiarism_pct,
            rubric_scores={k: float(v) for k, v in rubric_scores.items()},
            total_marks=total,
            comments=comments,
            evaluated=True,
        )
        self.submissions[(task_id, student_id)] = sub
        return sub

    def task_progress_report(self, task_id: str) -> Dict[str, Any]:
        if task_id not in self.tasks:
            raise NotFoundError(f"Coursework task '{task_id}' not found.")
        task = self.tasks[task_id]
        subs = [s for (tid, _), s in self.submissions.items() if tid == task_id]
        late_count = sum(1 for s in subs if s.is_late)
        plag_count = sum(1 for s in subs if s.plagiarism_flagged)
        avg_score = round(sum(s.total_marks for s in subs) / len(subs), 2) if subs else 0.0
        return {
            "task_id": task_id,
            "course_code": task.course_code,
            "title": task.title,
            "task_type": task.task_type,
            "max_marks": task.total_max_marks,
            "submission_count": len(subs),
            "late_submissions": late_count,
            "plagiarism_flagged": plag_count,
            "average_marks": avg_score,
            "submissions": [s.to_dict() for s in sorted(subs, key=lambda x: x.student_id)],
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tasks": {tid: t.to_dict() for tid, t in self.tasks.items()},
            "submissions": [s.to_dict() for s in self.submissions.values()],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CourseworkEvaluationManager":
        mgr = cls()
        for tid, tdata in data.get("tasks", {}).items():
            mgr.tasks[tid] = CourseworkTask.from_dict(tdata)
        for sdata in data.get("submissions", []):
            sub = CourseworkSubmission.from_dict(sdata)
            mgr.submissions[(sub.task_id, sub.student_id)] = sub
        return mgr
