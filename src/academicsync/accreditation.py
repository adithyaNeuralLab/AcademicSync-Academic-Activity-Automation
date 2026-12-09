"""NBA SAR and NAAC SSR Accreditation Management (criteria, metrics, evidence, and reports)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError


NAAC_CRITERIA_WEIGHTS: Dict[str, Dict[str, Any]] = {
    "NAAC-C1": {"title": "Curricular Aspects", "max_marks": 100},
    "NAAC-C2": {"title": "Teaching-Learning and Evaluation", "max_marks": 350},
    "NAAC-C3": {"title": "Research, Innovations and Extension", "max_marks": 110},
    "NAAC-C4": {"title": "Infrastructure and Learning Resources", "max_marks": 100},
    "NAAC-C5": {"title": "Student Support and Progression", "max_marks": 140},
    "NAAC-C6": {"title": "Governance, Leadership and Management", "max_marks": 100},
    "NAAC-C7": {"title": "Institutional Values and Best Practices", "max_marks": 100},
}

NBA_CRITERIA_WEIGHTS: Dict[str, Dict[str, Any]] = {
    "NBA-C1": {"title": "Vision, Mission and Program Educational Objectives", "max_marks": 60},
    "NBA-C2": {"title": "Program Curriculum and Teaching-Learning Processes", "max_marks": 120},
    "NBA-C3": {"title": "Course Outcomes and Program Outcomes", "max_marks": 120},
    "NBA-C4": {"title": "Students' Performance", "max_marks": 150},
    "NBA-C5": {"title": "Faculty Information and Contributions", "max_marks": 200},
    "NBA-C6": {"title": "Facilities and Technical Support", "max_marks": 80},
    "NBA-C7": {"title": "Continuous Improvement", "max_marks": 50},
    "NBA-C8": {"title": "First Year Academics", "max_marks": 50},
    "NBA-C9": {"title": "Student Support Systems", "max_marks": 50},
    "NBA-C10": {"title": "Governance, Institutional Support and Financial Resources", "max_marks": 120},
}


@dataclass
class AccreditationMetric:
    """Single NBA/NAAC criterion metric (QnM or QlM) with evidence and score."""

    metric_id: str
    framework: str  # NBA | NAAC
    criterion_id: str
    title: str
    metric_type: str = "QnM"  # QnM | QlM
    max_marks: float = 10.0
    achieved_marks: float = 0.0
    narrative: str = ""
    evidence_refs: List[str] = field(default_factory=list)
    status: str = "pending"  # pending | partial | verified

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metric_id": self.metric_id,
            "framework": self.framework,
            "criterion_id": self.criterion_id,
            "title": self.title,
            "metric_type": self.metric_type,
            "max_marks": self.max_marks,
            "achieved_marks": self.achieved_marks,
            "narrative": self.narrative,
            "evidence_refs": list(self.evidence_refs),
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AccreditationMetric":
        return cls(**data)


class AccreditationManager:
    """Manages NBA SAR & NAAC SSR criteria evidence, metrics, SFR/PhD/OBE calculations, and readiness."""

    def __init__(self) -> None:
        self.metrics: Dict[str, AccreditationMetric] = {}

    def add_metric(
        self,
        metric_id: str,
        framework: str,
        criterion_id: str,
        title: str,
        metric_type: str = "QnM",
        max_marks: float = 10.0,
        achieved_marks: float = 0.0,
        narrative: str = "",
        evidence_refs: Optional[List[str]] = None,
        status: str = "pending",
    ) -> AccreditationMetric:
        if metric_id in self.metrics:
            raise ConflictError(f"Accreditation metric '{metric_id}' already exists.")
        if framework not in {"NBA", "NAAC"}:
            raise ValidationError("framework must be 'NBA' or 'NAAC'.")
        metric = AccreditationMetric(
            metric_id=metric_id,
            framework=framework,
            criterion_id=criterion_id,
            title=title,
            metric_type=metric_type,
            max_marks=float(max_marks),
            achieved_marks=float(achieved_marks),
            narrative=narrative,
            evidence_refs=list(evidence_refs or []),
            status=status,
        )
        self.metrics[metric_id] = metric
        return metric

    def attach_evidence(
        self,
        metric_id: str,
        evidence_ref: str,
        achieved_marks: Optional[float] = None,
        verified: bool = False,
    ) -> AccreditationMetric:
        if metric_id not in self.metrics:
            raise NotFoundError(f"Metric '{metric_id}' not found.")
        m = self.metrics[metric_id]
        if evidence_ref not in m.evidence_refs:
            m.evidence_refs.append(evidence_ref)
        if achieved_marks is not None:
            m.achieved_marks = min(m.max_marks, max(0.0, float(achieved_marks)))
        if verified:
            m.status = "verified"
        elif m.evidence_refs:
            m.status = "partial"
        return m

    def calculate_nba_faculty_indicators(
        self,
        total_students: int,
        total_faculty: int,
        phd_faculty: int,
    ) -> Dict[str, Any]:
        """Compute NBA Criterion 5 Student-Faculty Ratio (SFR) and Faculty Qualification Index (FQI)."""
        sfr = round(total_students / total_faculty, 2) if total_faculty > 0 else 0.0
        # NBA standard SFR score (20 marks max: SFR<=15 -> 20, <=17 -> 18, <=19 -> 16, <=21 -> 14, <=25 -> 10, else 0)
        if total_faculty == 0:
            sfr_score = 0.0
        elif sfr <= 15.0:
            sfr_score = 20.0
        elif sfr <= 17.0:
            sfr_score = 18.0
        elif sfr <= 19.0:
            sfr_score = 16.0
        elif sfr <= 21.0:
            sfr_score = 14.0
        elif sfr <= 25.0:
            sfr_score = 10.0
        else:
            sfr_score = 0.0

        phd_pct = round((phd_faculty / total_faculty) * 100.0, 2) if total_faculty > 0 else 0.0
        return {
            "total_students": total_students,
            "total_faculty": total_faculty,
            "phd_faculty": phd_faculty,
            "student_faculty_ratio": sfr,
            "sfr_score_out_of_20": sfr_score,
            "phd_percentage": phd_pct,
        }

    def readiness_report(self, framework: str) -> Dict[str, Any]:
        """Generate criterion-wise readiness, missing evidence count, and overall score."""
        if framework not in {"NBA", "NAAC"}:
            raise ValidationError("framework must be 'NBA' or 'NAAC'.")
        criteria_defs = NBA_CRITERIA_WEIGHTS if framework == "NBA" else NAAC_CRITERIA_WEIGHTS
        fw_metrics = [m for m in self.metrics.values() if m.framework == framework]

        criteria_summary: List[Dict[str, Any]] = []
        total_achieved = 0.0
        total_defined_max = 0.0
        missing_evidence: List[str] = []

        for cid, meta in criteria_defs.items():
            c_metrics = [m for m in fw_metrics if m.criterion_id == cid]
            c_max = sum(m.max_marks for m in c_metrics)
            c_ach = sum(m.achieved_marks for m in c_metrics)
            verified = sum(1 for m in c_metrics if m.status == "verified")
            for m in c_metrics:
                if not m.evidence_refs:
                    missing_evidence.append(m.metric_id)
            total_achieved += c_ach
            total_defined_max += c_max
            criteria_summary.append(
                {
                    "criterion_id": cid,
                    "title": meta["title"],
                    "official_max_marks": meta["max_marks"],
                    "metrics_count": len(c_metrics),
                    "verified_metrics": verified,
                    "defined_max_marks": round(c_max, 2),
                    "achieved_marks": round(c_ach, 2),
                    "readiness_pct": round((verified / len(c_metrics)) * 100.0, 2) if c_metrics else 0.0,
                }
            )

        overall_pct = round((total_achieved / total_defined_max) * 100.0, 2) if total_defined_max > 0 else 0.0
        naac_cgpa = round((overall_pct / 100.0) * 4.0, 2) if framework == "NAAC" else None
        return {
            "framework": framework,
            "total_metrics": len(fw_metrics),
            "verified_metrics": sum(1 for m in fw_metrics if m.status == "verified"),
            "missing_evidence_metrics": missing_evidence,
            "achieved_marks": round(total_achieved, 2),
            "defined_max_marks": round(total_defined_max, 2),
            "score_percentage": overall_pct,
            "estimated_naac_cgpa": naac_cgpa,
            "criteria": criteria_summary,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {"metrics": {mid: m.to_dict() for mid, m in self.metrics.items()}}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AccreditationManager":
        mgr = cls()
        for mid, mdata in data.get("metrics", {}).items():
            mgr.metrics[mid] = AccreditationMetric.from_dict(mdata)
        return mgr
