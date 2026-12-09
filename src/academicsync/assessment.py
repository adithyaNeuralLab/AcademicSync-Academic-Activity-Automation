"""Internal assessment component management, scoring, grades, and analytics."""

from __future__ import annotations

import csv
import io
import statistics
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import AssessmentComponent, AssessmentScore, parse_date


class InternalAssessmentManager:
    """Manages internal assessment components, student marks, best-of rules, and marksheets."""

    def __init__(self) -> None:
        self.components: Dict[Tuple[str, str], AssessmentComponent] = {}
        self.scores: Dict[Tuple[str, str, str], AssessmentScore] = {}
        # Optional best-of-N rules per (course_code, group_name) -> int
        self.group_best_n: Dict[Tuple[str, str], int] = {}

    def add_component(
        self,
        component_id: str,
        course_code: str,
        name: str,
        max_marks: float,
        weightage: float,
        conducted_date: Optional[date | str] = None,
        co_weights: Optional[Dict[str, float]] = None,
        group: Optional[str] = None,
    ) -> AssessmentComponent:
        """Define an assessment component (e.g., CIA-1, Quiz, Assignment, Lab)."""
        key = (course_code, component_id)
        if key in self.components:
            raise ConflictError(f"Component '{component_id}' already exists for '{course_code}'.")
        if max_marks <= 0:
            raise ValidationError("max_marks must be positive.")
        if weightage < 0:
            raise ValidationError("weightage cannot be negative.")
        comp = AssessmentComponent(
            component_id=component_id,
            course_code=course_code,
            name=name,
            max_marks=float(max_marks),
            weightage=float(weightage),
            conducted_date=parse_date(conducted_date) if conducted_date else None,
            co_weights={k: float(v) for k, v in (co_weights or {}).items()},
            group=group,
        )
        self.components[key] = comp
        return comp

    def set_group_best_n(self, course_code: str, group: str, best_n: int) -> None:
        """Configure a 'best N out of group' aggregation rule (e.g., best 2 of 3 quizzes)."""
        if best_n <= 0:
            raise ValidationError("best_n must be positive.")
        self.group_best_n[(course_code, group)] = int(best_n)

    def get_component(self, course_code: str, component_id: str) -> AssessmentComponent:
        key = (course_code, component_id)
        if key not in self.components:
            raise NotFoundError(f"Assessment component '{component_id}' not found for '{course_code}'.")
        return self.components[key]

    def list_components(self, course_code: Optional[str] = None) -> List[AssessmentComponent]:
        items = [c for (cc, _), c in self.components.items() if course_code is None or cc == course_code]
        items.sort(key=lambda c: (c.course_code, c.conducted_date or date.max, c.component_id))
        return items

    def record_score(
        self,
        course_code: str,
        component_id: str,
        student_id: str,
        marks_obtained: float,
        is_absent: bool = False,
        remarks: str = "",
    ) -> AssessmentScore:
        """Record or update a student's marks for an assessment component."""
        comp = self.get_component(course_code, component_id)
        if is_absent:
            marks = 0.0
        else:
            marks = float(marks_obtained)
            if marks < 0 or marks > comp.max_marks:
                raise ValidationError(
                    f"marks_obtained ({marks}) must be between 0 and max_marks ({comp.max_marks})."
                )
        score = AssessmentScore(
            course_code=course_code,
            component_id=component_id,
            student_id=student_id,
            marks_obtained=marks,
            is_absent=is_absent,
            remarks=remarks,
        )
        self.scores[(course_code, component_id, student_id)] = score
        return score

    def bulk_record_scores(
        self,
        course_code: str,
        component_id: str,
        scores_by_student: Dict[str, Optional[float]],
    ) -> List[AssessmentScore]:
        """Bulk record marks for a component (pass None for absent)."""
        results: List[AssessmentScore] = []
        for student_id, marks in scores_by_student.items():
            if marks is None:
                results.append(self.record_score(course_code, component_id, student_id, 0.0, is_absent=True))
            else:
                results.append(self.record_score(course_code, component_id, student_id, marks, is_absent=False))
        return results

    def list_scores(self, course_code: str, component_id: Optional[str] = None) -> List[AssessmentScore]:
        return [
            sc
            for (cc, cid, _), sc in self.scores.items()
            if cc == course_code and (component_id is None or cid == component_id)
        ]

    def student_summary(
        self,
        course_code: str,
        student_id: str,
        pass_percentage: float = 40.0,
    ) -> Dict[str, Any]:
        """Compute weighted internal total, percentage, grade, and component breakdown for a student."""
        components = self.list_components(course_code)
        if not components:
            raise NotFoundError(f"No assessment components defined for '{course_code}'.")

        ungrouped: List[AssessmentComponent] = []
        grouped: Dict[str, List[AssessmentComponent]] = {}
        for comp in components:
            if comp.group:
                grouped.setdefault(comp.group, []).append(comp)
            else:
                ungrouped.append(comp)

        breakdown: Dict[str, Dict[str, Any]] = {}
        total_weighted = 0.0
        max_weightage = 0.0

        def eval_comp(comp: AssessmentComponent) -> Tuple[float, Dict[str, Any]]:
            sc = self.scores.get((course_code, comp.component_id, student_id))
            if sc is None:
                obtained = 0.0
                absent = False
                recorded = False
            else:
                obtained = sc.marks_obtained
                absent = sc.is_absent
                recorded = True
            weighted = 0.0 if absent else (obtained / comp.max_marks) * comp.weightage
            return weighted, {
                "component_id": comp.component_id,
                "name": comp.name,
                "marks_obtained": obtained,
                "max_marks": comp.max_marks,
                "weightage": comp.weightage,
                "weighted_score": round(weighted, 2),
                "is_absent": absent,
                "recorded": recorded,
            }

        for comp in ungrouped:
            w_score, detail = eval_comp(comp)
            detail["counted"] = True
            breakdown[comp.component_id] = detail
            total_weighted += w_score
            max_weightage += comp.weightage

        for group_name, group_comps in grouped.items():
            best_n = self.group_best_n.get((course_code, group_name), len(group_comps))
            evaluated = []
            for comp in group_comps:
                w_score, detail = eval_comp(comp)
                evaluated.append((w_score, comp, detail))
            evaluated.sort(key=lambda item: item[0], reverse=True)
            for idx, (w_score, comp, detail) in enumerate(evaluated):
                counted = idx < best_n
                detail["counted"] = counted
                detail["group"] = group_name
                breakdown[comp.component_id] = detail
                if counted:
                    total_weighted += w_score
                    max_weightage += comp.weightage

        pct = round((total_weighted / max_weightage) * 100.0, 2) if max_weightage > 0 else 0.0
        grade = _letter_grade(pct)
        return {
            "course_code": course_code,
            "student_id": student_id,
            "total_marks": round(total_weighted, 2),
            "max_marks": round(max_weightage, 2),
            "percentage": pct,
            "grade": grade,
            "passed": pct >= pass_percentage,
            "components": breakdown,
        }

    def course_marksheet(
        self,
        course_code: str,
        student_ids: Optional[Iterable[str]] = None,
        pass_percentage: float = 40.0,
    ) -> Dict[str, Any]:
        """Generate complete internal assessment marksheet and class statistics for a course."""
        components = self.list_components(course_code)
        discovered_ids = sorted({sid for (cc, _, sid) in self.scores.keys() if cc == course_code})
        target_ids = sorted(set(student_ids) | set(discovered_ids)) if student_ids is not None else discovered_ids

        rows = [
            self.student_summary(course_code, sid, pass_percentage=pass_percentage)
            for sid in target_ids
        ]
        percentages = [r["percentage"] for r in rows]
        pass_count = sum(1 for r in rows if r["passed"])

        stats: Dict[str, Any]
        if percentages:
            stats = {
                "student_count": len(rows),
                "mean_pct": round(statistics.mean(percentages), 2),
                "median_pct": round(statistics.median(percentages), 2),
                "min_pct": round(min(percentages), 2),
                "max_pct": round(max(percentages), 2),
                "std_dev_pct": round(statistics.pstdev(percentages), 2) if len(percentages) > 1 else 0.0,
                "pass_count": pass_count,
                "fail_count": len(rows) - pass_count,
                "pass_rate_pct": round((pass_count / len(rows)) * 100.0, 2),
            }
        else:
            stats = {
                "student_count": 0,
                "mean_pct": 0.0,
                "median_pct": 0.0,
                "min_pct": 0.0,
                "max_pct": 0.0,
                "std_dev_pct": 0.0,
                "pass_count": 0,
                "fail_count": 0,
                "pass_rate_pct": 0.0,
            }

        return {
            "course_code": course_code,
            "components": [c.to_dict() for c in components],
            "statistics": stats,
            "students": rows,
        }

    def export_csv(self, course_code: str) -> str:
        """Export internal assessment marksheet for a course as CSV."""
        marksheet = self.course_marksheet(course_code)
        comp_ids = [c["component_id"] for c in marksheet["components"]]
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["student_id", *comp_ids, "total_marks", "max_marks", "percentage", "grade", "passed"])
        for row in marksheet["students"]:
            comp_vals = [
                "AB" if row["components"][cid]["is_absent"] else row["components"][cid]["marks_obtained"]
                for cid in comp_ids
            ]
            writer.writerow(
                [
                    row["student_id"],
                    *comp_vals,
                    row["total_marks"],
                    row["max_marks"],
                    row["percentage"],
                    row["grade"],
                    str(row["passed"]),
                ]
            )
        return buf.getvalue()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "components": [c.to_dict() for c in self.components.values()],
            "scores": [s.to_dict() for s in self.scores.values()],
            "group_best_n": [
                {"course_code": cc, "group": grp, "best_n": n}
                for (cc, grp), n in self.group_best_n.items()
            ],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InternalAssessmentManager":
        mgr = cls()
        for cdata in data.get("components", []):
            comp = AssessmentComponent.from_dict(cdata)
            mgr.components[(comp.course_code, comp.component_id)] = comp
        for sdata in data.get("scores", []):
            sc = AssessmentScore.from_dict(sdata)
            mgr.scores[(sc.course_code, sc.component_id, sc.student_id)] = sc
        for rule in data.get("group_best_n", []):
            mgr.group_best_n[(rule["course_code"], rule["group"])] = int(rule["best_n"])
        return mgr


def _letter_grade(pct: float) -> str:
    if pct >= 90:
        return "O"
    if pct >= 80:
        return "A+"
    if pct >= 70:
        return "A"
    if pct >= 60:
        return "B+"
    if pct >= 50:
        return "B"
    if pct >= 40:
        return "C"
    return "F"
