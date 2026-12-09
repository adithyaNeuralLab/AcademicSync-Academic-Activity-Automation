"""Configurable academic policy management (university regulations, grading, OBE, attendance)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .exceptions import ConflictError, NotFoundError, ValidationError


@dataclass
class GradeBand:
    """Grade band mapping percentage range to letter grade and grade point."""

    min_percentage: float
    letter_grade: str
    grade_point: float
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "min_percentage": self.min_percentage,
            "letter_grade": self.letter_grade,
            "grade_point": self.grade_point,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GradeBand":
        return cls(**data)


@dataclass
class AcademicPolicy:
    """Institutional/university regulation policy profile."""

    policy_id: str
    name: str
    regulation_body: str = "Standard"
    min_attendance_pct: float = 75.0
    condonation_attendance_pct: float = 65.0
    warning_attendance_pct: float = 85.0
    cie_weightage_pct: float = 50.0
    see_weightage_pct: float = 50.0
    min_cie_pass_pct: float = 40.0
    min_see_pass_pct: float = 35.0
    min_aggregate_pass_pct: float = 40.0
    obe_direct_weight: float = 0.8
    obe_indirect_weight: float = 0.2
    obe_level_thresholds: List[Tuple[float, int]] = field(
        default_factory=lambda: [(70.0, 3), (60.0, 2), (50.0, 1)]
    )
    grade_scale: List[GradeBand] = field(
        default_factory=lambda: [
            GradeBand(90.0, "O", 10.0, "Outstanding"),
            GradeBand(80.0, "A+", 9.0, "Excellent"),
            GradeBand(70.0, "A", 8.0, "Very Good"),
            GradeBand(60.0, "B+", 7.0, "Good"),
            GradeBand(55.0, "B", 6.0, "Above Average"),
            GradeBand(50.0, "C", 5.5, "Average"),
            GradeBand(40.0, "P", 4.0, "Pass"),
            GradeBand(0.0, "F", 0.0, "Fail"),
        ]
    )

    def resolve_grade(self, percentage: float, passed: bool = True) -> Tuple[str, float]:
        """Return (letter_grade, grade_point) for a given percentage and pass flag."""
        if not passed:
            return "F", 0.0
        for band in sorted(self.grade_scale, key=lambda b: b.min_percentage, reverse=True):
            if percentage >= band.min_percentage:
                return band.letter_grade, band.grade_point
        return "F", 0.0

    def evaluate_exam_result(
        self,
        cie_obtained: float,
        cie_max: float,
        see_obtained: float,
        see_max: float,
    ) -> Dict[str, Any]:
        """Evaluate CIE, SEE, and aggregate passing gates under this policy."""
        cie_pct = (cie_obtained / cie_max) * 100.0 if cie_max > 0 else 0.0
        see_pct = (see_obtained / see_max) * 100.0 if see_max > 0 else 0.0
        scaled_cie = (cie_pct / 100.0) * self.cie_weightage_pct
        scaled_see = (see_pct / 100.0) * self.see_weightage_pct
        total_pct = scaled_cie + scaled_see

        cie_pass = cie_pct >= self.min_cie_pass_pct
        see_pass = see_pct >= self.min_see_pass_pct
        agg_pass = total_pct >= self.min_aggregate_pass_pct
        passed = cie_pass and see_pass and agg_pass
        letter, gp = self.resolve_grade(total_pct, passed=passed)
        return {
            "cie_pct": round(cie_pct, 2),
            "see_pct": round(see_pct, 2),
            "total_pct": round(total_pct, 2),
            "cie_pass": cie_pass,
            "see_pass": see_pass,
            "aggregate_pass": agg_pass,
            "passed": passed,
            "letter_grade": letter,
            "grade_point": gp,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "name": self.name,
            "regulation_body": self.regulation_body,
            "min_attendance_pct": self.min_attendance_pct,
            "condonation_attendance_pct": self.condonation_attendance_pct,
            "warning_attendance_pct": self.warning_attendance_pct,
            "cie_weightage_pct": self.cie_weightage_pct,
            "see_weightage_pct": self.see_weightage_pct,
            "min_cie_pass_pct": self.min_cie_pass_pct,
            "min_see_pass_pct": self.min_see_pass_pct,
            "min_aggregate_pass_pct": self.min_aggregate_pass_pct,
            "obe_direct_weight": self.obe_direct_weight,
            "obe_indirect_weight": self.obe_indirect_weight,
            "obe_level_thresholds": [list(t) for t in self.obe_level_thresholds],
            "grade_scale": [g.to_dict() for g in self.grade_scale],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AcademicPolicy":
        return cls(
            policy_id=data["policy_id"],
            name=data["name"],
            regulation_body=data.get("regulation_body", "Standard"),
            min_attendance_pct=float(data.get("min_attendance_pct", 75.0)),
            condonation_attendance_pct=float(data.get("condonation_attendance_pct", 65.0)),
            warning_attendance_pct=float(data.get("warning_attendance_pct", 85.0)),
            cie_weightage_pct=float(data.get("cie_weightage_pct", 50.0)),
            see_weightage_pct=float(data.get("see_weightage_pct", 50.0)),
            min_cie_pass_pct=float(data.get("min_cie_pass_pct", 40.0)),
            min_see_pass_pct=float(data.get("min_see_pass_pct", 35.0)),
            min_aggregate_pass_pct=float(data.get("min_aggregate_pass_pct", 40.0)),
            obe_direct_weight=float(data.get("obe_direct_weight", 0.8)),
            obe_indirect_weight=float(data.get("obe_indirect_weight", 0.2)),
            obe_level_thresholds=[(float(a), int(b)) for a, b in data.get("obe_level_thresholds", [(70.0, 3), (60.0, 2), (50.0, 1)])],
            grade_scale=[GradeBand.from_dict(g) for g in data.get("grade_scale", [])] or AcademicPolicy("tmp", "tmp").grade_scale,
        )


def builtin_vtu_2022_policy() -> AcademicPolicy:
    """VTU 2022/2025 Scheme regulation preset (85% attendance, Three-Gate 40/35/40)."""
    return AcademicPolicy(
        policy_id="VTU-2022",
        name="VTU 2022/2025 UG Regulation",
        regulation_body="VTU",
        min_attendance_pct=85.0,
        condonation_attendance_pct=75.0,
        warning_attendance_pct=90.0,
        cie_weightage_pct=50.0,
        see_weightage_pct=50.0,
        min_cie_pass_pct=40.0,
        min_see_pass_pct=35.0,
        min_aggregate_pass_pct=40.0,
        obe_direct_weight=0.8,
        obe_indirect_weight=0.2,
        obe_level_thresholds=[(70.0, 3), (60.0, 2), (50.0, 1)],
    )


def builtin_aicte_obe_policy() -> AcademicPolicy:
    """AICTE / NBA Standard OBE policy (75% attendance, 40/60 CIE-SEE)."""
    return AcademicPolicy(
        policy_id="AICTE-OBE",
        name="AICTE Standard OBE Regulation",
        regulation_body="AICTE",
        min_attendance_pct=75.0,
        condonation_attendance_pct=65.0,
        warning_attendance_pct=85.0,
        cie_weightage_pct=40.0,
        see_weightage_pct=60.0,
        min_cie_pass_pct=40.0,
        min_see_pass_pct=40.0,
        min_aggregate_pass_pct=40.0,
        obe_direct_weight=0.8,
        obe_indirect_weight=0.2,
        obe_level_thresholds=[(60.0, 3), (50.0, 2), (40.0, 1)],
    )


class PolicyManager:
    """Manages institutional academic policy presets and active regulation profiles."""

    def __init__(self) -> None:
        self.policies: Dict[str, AcademicPolicy] = {
            "AICTE-OBE": builtin_aicte_obe_policy(),
            "VTU-2022": builtin_vtu_2022_policy(),
        }
        self.active_policy_id: str = "AICTE-OBE"

    def register_policy(self, policy: AcademicPolicy, activate: bool = False) -> AcademicPolicy:
        if policy.policy_id in self.policies:
            raise ConflictError(f"Policy '{policy.policy_id}' already exists.")
        if abs((policy.cie_weightage_pct + policy.see_weightage_pct) - 100.0) > 1e-6:
            raise ValidationError("cie_weightage_pct + see_weightage_pct must equal 100.")
        if abs((policy.obe_direct_weight + policy.obe_indirect_weight) - 1.0) > 1e-6:
            raise ValidationError("obe_direct_weight + obe_indirect_weight must equal 1.0.")
        self.policies[policy.policy_id] = policy
        if activate:
            self.active_policy_id = policy.policy_id
        return policy

    def set_active_policy(self, policy_id: str) -> AcademicPolicy:
        if policy_id not in self.policies:
            raise NotFoundError(f"Policy '{policy_id}' not found.")
        self.active_policy_id = policy_id
        return self.policies[policy_id]

    def get_active_policy(self) -> AcademicPolicy:
        return self.policies[self.active_policy_id]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "active_policy_id": self.active_policy_id,
            "policies": {pid: p.to_dict() for pid, p in self.policies.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PolicyManager":
        mgr = cls()
        for pid, pdata in data.get("policies", {}).items():
            mgr.policies[pid] = AcademicPolicy.from_dict(pdata)
        if data.get("active_policy_id") in mgr.policies:
            mgr.active_policy_id = data["active_policy_id"]
        return mgr
