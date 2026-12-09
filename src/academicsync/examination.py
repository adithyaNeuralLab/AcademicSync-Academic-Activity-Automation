"""Examination management: scheduling, evaluation tracking, result processing, and revaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import parse_date
from .policies import AcademicPolicy, builtin_aicte_obe_policy


@dataclass
class ExamSchedule:
    """Scheduled internal or semester-end examination."""

    exam_id: str
    course_code: str
    title: str
    exam_type: str  # internal | see | practical
    exam_date: date
    max_marks: float
    paper_id: Optional[str] = None
    room_id: Optional[str] = None
    evaluation_status: str = "scheduled"  # scheduled | in_evaluation | evaluated | moderated | published

    def to_dict(self) -> Dict[str, Any]:
        return {
            "exam_id": self.exam_id,
            "course_code": self.course_code,
            "title": self.title,
            "exam_type": self.exam_type,
            "exam_date": self.exam_date.isoformat(),
            "max_marks": self.max_marks,
            "paper_id": self.paper_id,
            "room_id": self.room_id,
            "evaluation_status": self.evaluation_status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExamSchedule":
        return cls(
            exam_id=data["exam_id"],
            course_code=data["course_code"],
            title=data["title"],
            exam_type=data["exam_type"],
            exam_date=parse_date(data["exam_date"]),
            max_marks=float(data["max_marks"]),
            paper_id=data.get("paper_id"),
            room_id=data.get("room_id"),
            evaluation_status=data.get("evaluation_status", "scheduled"),
        )


@dataclass
class ExamResultRecord:
    """Processed course examination result for a student."""

    course_code: str
    student_id: str
    semester_label: str
    cie_marks: float
    cie_max: float
    see_marks: float
    see_max: float
    total_pct: float
    letter_grade: str
    grade_point: float
    passed: bool
    cie_pass: bool
    see_pass: bool
    revaluation_history: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "course_code": self.course_code,
            "student_id": self.student_id,
            "semester_label": self.semester_label,
            "cie_marks": self.cie_marks,
            "cie_max": self.cie_max,
            "see_marks": self.see_marks,
            "see_max": self.see_max,
            "total_pct": self.total_pct,
            "letter_grade": self.letter_grade,
            "grade_point": self.grade_point,
            "passed": self.passed,
            "cie_pass": self.cie_pass,
            "see_pass": self.see_pass,
            "revaluation_history": list(self.revaluation_history),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExamResultRecord":
        return cls(**data)


class ExaminationManager:
    """Manages exam schedules, evaluation workflows, policy-based result processing, and revaluation."""

    def __init__(self) -> None:
        self.schedules: Dict[str, ExamSchedule] = {}
        # (semester_label, course_code, student_id) -> ExamResultRecord
        self.results: Dict[tuple[str, str, str], ExamResultRecord] = {}

    def schedule_exam(
        self,
        exam_id: str,
        course_code: str,
        title: str,
        exam_type: str,
        exam_date: date | str,
        max_marks: float,
        paper_id: Optional[str] = None,
        room_id: Optional[str] = None,
    ) -> ExamSchedule:
        if exam_id in self.schedules:
            raise ConflictError(f"Exam '{exam_id}' already exists.")
        if max_marks <= 0:
            raise ValidationError("max_marks must be positive.")
        sched = ExamSchedule(
            exam_id=exam_id,
            course_code=course_code,
            title=title,
            exam_type=exam_type,
            exam_date=parse_date(exam_date),
            max_marks=float(max_marks),
            paper_id=paper_id,
            room_id=room_id,
        )
        self.schedules[exam_id] = sched
        return sched

    def update_evaluation_status(self, exam_id: str, status: str) -> ExamSchedule:
        if exam_id not in self.schedules:
            raise NotFoundError(f"Exam '{exam_id}' not found.")
        if status not in {"scheduled", "in_evaluation", "evaluated", "moderated", "published"}:
            raise ValidationError(f"Invalid evaluation status '{status}'.")
        self.schedules[exam_id].evaluation_status = status
        return self.schedules[exam_id]

    def process_student_result(
        self,
        semester_label: str,
        course_code: str,
        student_id: str,
        cie_marks: float,
        cie_max: float,
        see_marks: float,
        see_max: float,
        policy: Optional[AcademicPolicy] = None,
    ) -> ExamResultRecord:
        pol = policy or builtin_aicte_obe_policy()
        eval_res = pol.evaluate_exam_result(cie_marks, cie_max, see_marks, see_max)
        rec = ExamResultRecord(
            course_code=course_code,
            student_id=student_id,
            semester_label=semester_label,
            cie_marks=round(float(cie_marks), 2),
            cie_max=float(cie_max),
            see_marks=round(float(see_marks), 2),
            see_max=float(see_max),
            total_pct=eval_res["total_pct"],
            letter_grade=eval_res["letter_grade"],
            grade_point=eval_res["grade_point"],
            passed=eval_res["passed"],
            cie_pass=eval_res["cie_pass"],
            see_pass=eval_res["see_pass"],
        )
        self.results[(semester_label, course_code, student_id)] = rec
        return rec

    def record_revaluation(
        self,
        semester_label: str,
        course_code: str,
        student_id: str,
        new_see_marks: float,
        remarks: str = "",
        policy: Optional[AcademicPolicy] = None,
    ) -> ExamResultRecord:
        key = (semester_label, course_code, student_id)
        if key not in self.results:
            raise NotFoundError("Result record not found for revaluation.")
        rec = self.results[key]
        old_see = rec.see_marks
        old_grade = rec.letter_grade
        pol = policy or builtin_aicte_obe_policy()
        eval_res = pol.evaluate_exam_result(rec.cie_marks, rec.cie_max, new_see_marks, rec.see_max)
        rec.see_marks = round(float(new_see_marks), 2)
        rec.total_pct = eval_res["total_pct"]
        rec.letter_grade = eval_res["letter_grade"]
        rec.grade_point = eval_res["grade_point"]
        rec.passed = eval_res["passed"]
        rec.cie_pass = eval_res["cie_pass"]
        rec.see_pass = eval_res["see_pass"]
        rec.revaluation_history.append(
            {
                "old_see_marks": old_see,
                "new_see_marks": rec.see_marks,
                "old_grade": old_grade,
                "new_grade": rec.letter_grade,
                "changed": abs(rec.see_marks - old_see) > 1e-6,
                "remarks": remarks,
            }
        )
        return rec

    def consolidated_result_analysis(self, semester_label: str, course_code: Optional[str] = None) -> Dict[str, Any]:
        records = [
            r
            for (sem, cc, _), r in self.results.items()
            if sem == semester_label and (course_code is None or cc == course_code)
        ]
        total = len(records)
        passed = sum(1 for r in records if r.passed)
        cie_failures = sum(1 for r in records if not r.cie_pass)
        see_failures = sum(1 for r in records if not r.see_pass)
        grade_dist: Dict[str, int] = {}
        for r in records:
            grade_dist[r.letter_grade] = grade_dist.get(r.letter_grade, 0) + 1
        avg_pct = round(sum(r.total_pct for r in records) / total, 2) if total else 0.0
        return {
            "semester_label": semester_label,
            "course_code": course_code or "all",
            "total_appeared": total,
            "passed": passed,
            "failed": total - passed,
            "pass_percentage": round((passed / total) * 100.0, 2) if total else 0.0,
            "average_percentage": avg_pct,
            "cie_gate_failures": cie_failures,
            "see_gate_failures": see_failures,
            "grade_distribution": grade_dist,
            "revaluations_count": sum(len(r.revaluation_history) for r in records),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schedules": {eid: e.to_dict() for eid, e in self.schedules.items()},
            "results": [r.to_dict() for r in self.results.values()],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExaminationManager":
        mgr = cls()
        for eid, edata in data.get("schedules", {}).items():
            mgr.schedules[eid] = ExamSchedule.from_dict(edata)
        for rdata in data.get("results", []):
            rec = ExamResultRecord.from_dict(rdata)
            mgr.results[(rec.semester_label, rec.course_code, rec.student_id)] = rec
        return mgr
