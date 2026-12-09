"""Student placement and internship tracking module."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError


@dataclass
class PlacementDrive:
    """Campus placement or internship drive with eligibility criteria."""

    drive_id: str
    company_name: str
    role: str
    ctc_lpa: float
    min_cgpa: float = 6.0
    max_active_backlogs: int = 0
    allowed_departments: List[str] = field(default_factory=list)
    drive_type: str = "placement"  # placement | internship
    drive_date: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "drive_id": self.drive_id,
            "company_name": self.company_name,
            "role": self.role,
            "ctc_lpa": self.ctc_lpa,
            "min_cgpa": self.min_cgpa,
            "max_active_backlogs": self.max_active_backlogs,
            "allowed_departments": list(self.allowed_departments),
            "drive_type": self.drive_type,
            "drive_date": self.drive_date,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PlacementDrive":
        return cls(**data)


@dataclass
class PlacementApplication:
    """Student progress across aptitude, technical interviews, and offers."""

    drive_id: str
    student_id: str
    aptitude_cleared: bool = False
    technical_cleared: bool = False
    hr_cleared: bool = False
    offer_received: bool = False
    offered_ctc_lpa: float = 0.0
    status: str = "applied"  # applied | aptitude | technical | offered | rejected

    def to_dict(self) -> Dict[str, Any]:
        return {
            "drive_id": self.drive_id,
            "student_id": self.student_id,
            "aptitude_cleared": self.aptitude_cleared,
            "technical_cleared": self.technical_cleared,
            "hr_cleared": self.hr_cleared,
            "offer_received": self.offer_received,
            "offered_ctc_lpa": self.offered_ctc_lpa,
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PlacementApplication":
        return cls(**data)


@dataclass
class InternshipRecord:
    """Student internship tracking and certificate metadata."""

    internship_id: str
    student_id: str
    company_name: str
    domain: str
    start_date: str
    end_date: str
    duration_weeks: int
    stipend_monthly: float = 0.0
    certificate_id: str = ""
    completed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "internship_id": self.internship_id,
            "student_id": self.student_id,
            "company_name": self.company_name,
            "domain": self.domain,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "duration_weeks": self.duration_weeks,
            "stipend_monthly": self.stipend_monthly,
            "certificate_id": self.certificate_id,
            "completed": self.completed,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InternshipRecord":
        return cls(**data)


class PlacementManager:
    """Tracks campus placement drives, eligibility, interview stages, offers, and internships."""

    def __init__(self) -> None:
        self.drives: Dict[str, PlacementDrive] = {}
        self.applications: Dict[tuple[str, str], PlacementApplication] = {}
        self.internships: Dict[str, InternshipRecord] = {}

    def add_drive(
        self,
        drive_id: str,
        company_name: str,
        role: str,
        ctc_lpa: float,
        min_cgpa: float = 6.0,
        max_active_backlogs: int = 0,
        allowed_departments: Optional[List[str]] = None,
        drive_type: str = "placement",
        drive_date: str = "",
    ) -> PlacementDrive:
        if drive_id in self.drives:
            raise ConflictError(f"Placement drive '{drive_id}' already exists.")
        if ctc_lpa < 0:
            raise ValidationError("ctc_lpa cannot be negative.")
        drive = PlacementDrive(
            drive_id=drive_id,
            company_name=company_name,
            role=role,
            ctc_lpa=float(ctc_lpa),
            min_cgpa=float(min_cgpa),
            max_active_backlogs=int(max_active_backlogs),
            allowed_departments=list(allowed_departments or []),
            drive_type=drive_type,
            drive_date=drive_date,
        )
        self.drives[drive_id] = drive
        return drive

    def check_eligibility(
        self,
        drive_id: str,
        student_metrics: List[Dict[str, Any]],
    ) -> List[str]:
        """Filter eligible student IDs given dicts with {'student_id', 'cgpa', 'backlogs', 'department'}."""
        if drive_id not in self.drives:
            raise NotFoundError(f"Placement drive '{drive_id}' not found.")
        drive = self.drives[drive_id]
        eligible: List[str] = []
        for s in student_metrics:
            if float(s.get("cgpa", 0.0)) < drive.min_cgpa:
                continue
            if int(s.get("backlogs", 0)) > drive.max_active_backlogs:
                continue
            if drive.allowed_departments and s.get("department") not in drive.allowed_departments:
                continue
            eligible.append(s["student_id"])
        return sorted(eligible)

    def record_application_stage(
        self,
        drive_id: str,
        student_id: str,
        aptitude_cleared: bool = False,
        technical_cleared: bool = False,
        hr_cleared: bool = False,
        offer_received: bool = False,
        offered_ctc_lpa: Optional[float] = None,
    ) -> PlacementApplication:
        if drive_id not in self.drives:
            raise NotFoundError(f"Placement drive '{drive_id}' not found.")
        drive = self.drives[drive_id]
        ctc = float(offered_ctc_lpa) if offered_ctc_lpa is not None else (drive.ctc_lpa if offer_received else 0.0)
        if offer_received:
            status = "offered"
        elif technical_cleared:
            status = "technical"
        elif aptitude_cleared:
            status = "aptitude"
        else:
            status = "applied"
        app = PlacementApplication(
            drive_id=drive_id,
            student_id=student_id,
            aptitude_cleared=aptitude_cleared,
            technical_cleared=technical_cleared,
            hr_cleared=hr_cleared,
            offer_received=offer_received,
            offered_ctc_lpa=ctc,
            status=status,
        )
        self.applications[(drive_id, student_id)] = app
        return app

    def add_internship(
        self,
        internship_id: str,
        student_id: str,
        company_name: str,
        domain: str,
        start_date: str,
        end_date: str,
        duration_weeks: int,
        stipend_monthly: float = 0.0,
        certificate_id: str = "",
        completed: bool = False,
    ) -> InternshipRecord:
        if internship_id in self.internships:
            raise ConflictError(f"Internship '{internship_id}' already exists.")
        rec = InternshipRecord(
            internship_id=internship_id,
            student_id=student_id,
            company_name=company_name,
            domain=domain,
            start_date=start_date,
            end_date=end_date,
            duration_weeks=int(duration_weeks),
            stipend_monthly=float(stipend_monthly),
            certificate_id=certificate_id,
            completed=completed,
        )
        self.internships[internship_id] = rec
        return rec

    def placement_statistics(self, total_eligible_cohort: Optional[int] = None) -> Dict[str, Any]:
        offers = [a for a in self.applications.values() if a.offer_received]
        placed_students = sorted({a.student_id for a in offers})
        ctcs = [a.offered_ctc_lpa for a in offers if a.offered_ctc_lpa > 0]
        cohort_size = total_eligible_cohort or len({a.student_id for a in self.applications.values()})
        return {
            "total_drives": len(self.drives),
            "total_offers": len(offers),
            "unique_students_placed": len(placed_students),
            "placement_percentage": round((len(placed_students) / cohort_size) * 100.0, 2) if cohort_size else 0.0,
            "highest_ctc_lpa": round(max(ctcs), 2) if ctcs else 0.0,
            "average_ctc_lpa": round(statistics.mean(ctcs), 2) if ctcs else 0.0,
            "median_ctc_lpa": round(statistics.median(ctcs), 2) if ctcs else 0.0,
            "internships_count": len(self.internships),
            "completed_internships": sum(1 for i in self.internships.values() if i.completed),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "drives": {did: d.to_dict() for did, d in self.drives.items()},
            "applications": [a.to_dict() for a in self.applications.values()],
            "internships": {iid: i.to_dict() for iid, i in self.internships.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PlacementManager":
        mgr = cls()
        for did, ddata in data.get("drives", {}).items():
            mgr.drives[did] = PlacementDrive.from_dict(ddata)
        for adata in data.get("applications", []):
            app = PlacementApplication.from_dict(adata)
            mgr.applications[(app.drive_id, app.student_id)] = app
        for iid, idata in data.get("internships", {}).items():
            mgr.internships[iid] = InternshipRecord.from_dict(idata)
        return mgr
