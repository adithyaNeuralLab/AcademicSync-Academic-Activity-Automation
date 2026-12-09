"""Faculty Academic Portfolio management (qualifications, FDPs, certifications, consultancy)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError


@dataclass
class FacultyPortfolio:
    """Comprehensive academic dossier for a faculty member."""

    faculty_id: str
    highest_qualification: str = ""
    specialization: str = ""
    teaching_experience_years: float = 0.0
    industry_experience_years: float = 0.0
    qualifications: List[Dict[str, Any]] = field(default_factory=list)
    courses_handled: List[Dict[str, Any]] = field(default_factory=list)
    fdps: List[Dict[str, Any]] = field(default_factory=list)
    certifications: List[Dict[str, Any]] = field(default_factory=list)  # NPTEL, Coursera, etc.
    workshops_attended: List[Dict[str, Any]] = field(default_factory=list)
    conference_presentations: List[Dict[str, Any]] = field(default_factory=list)
    memberships: List[str] = field(default_factory=list)
    consultancy_projects: List[Dict[str, Any]] = field(default_factory=list)
    institutional_responsibilities: List[str] = field(default_factory=list)
    awards: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "faculty_id": self.faculty_id,
            "highest_qualification": self.highest_qualification,
            "specialization": self.specialization,
            "teaching_experience_years": self.teaching_experience_years,
            "industry_experience_years": self.industry_experience_years,
            "qualifications": list(self.qualifications),
            "courses_handled": list(self.courses_handled),
            "fdps": list(self.fdps),
            "certifications": list(self.certifications),
            "workshops_attended": list(self.workshops_attended),
            "conference_presentations": list(self.conference_presentations),
            "memberships": list(self.memberships),
            "consultancy_projects": list(self.consultancy_projects),
            "institutional_responsibilities": list(self.institutional_responsibilities),
            "awards": list(self.awards),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FacultyPortfolio":
        return cls(**data)


class FacultyPortfolioManager:
    """Maintains individual faculty portfolios, FDP/NPTEL certifications, consultancy, and responsibilities."""

    def __init__(self) -> None:
        self.portfolios: Dict[str, FacultyPortfolio] = {}

    def create_or_update_portfolio(
        self,
        faculty_id: str,
        highest_qualification: str = "",
        specialization: str = "",
        teaching_experience_years: float = 0.0,
        industry_experience_years: float = 0.0,
        memberships: Optional[List[str]] = None,
        institutional_responsibilities: Optional[List[str]] = None,
    ) -> FacultyPortfolio:
        if faculty_id in self.portfolios:
            p = self.portfolios[faculty_id]
            if highest_qualification:
                p.highest_qualification = highest_qualification
            if specialization:
                p.specialization = specialization
            if teaching_experience_years:
                p.teaching_experience_years = float(teaching_experience_years)
            if industry_experience_years:
                p.industry_experience_years = float(industry_experience_years)
            if memberships is not None:
                p.memberships = list(memberships)
            if institutional_responsibilities is not None:
                p.institutional_responsibilities = list(institutional_responsibilities)
            return p

        p = FacultyPortfolio(
            faculty_id=faculty_id,
            highest_qualification=highest_qualification,
            specialization=specialization,
            teaching_experience_years=float(teaching_experience_years),
            industry_experience_years=float(industry_experience_years),
            memberships=list(memberships or []),
            institutional_responsibilities=list(institutional_responsibilities or []),
        )
        self.portfolios[faculty_id] = p
        return p

    def get_portfolio(self, faculty_id: str) -> FacultyPortfolio:
        if faculty_id not in self.portfolios:
            raise NotFoundError(f"Portfolio for faculty '{faculty_id}' not found.")
        return self.portfolios[faculty_id]

    def add_fdp(
        self,
        faculty_id: str,
        title: str,
        organizer: str,
        start_date: str,
        days: int = 5,
        academic_year: str = "",
    ) -> Dict[str, Any]:
        p = self.get_portfolio(faculty_id)
        item = {
            "title": title,
            "organizer": organizer,
            "start_date": start_date,
            "days": int(days),
            "academic_year": academic_year,
        }
        p.fdps.append(item)
        return item

    def add_certification(
        self,
        faculty_id: str,
        title: str,
        provider: str = "NPTEL",
        score_pct: Optional[float] = None,
        date_completed: str = "",
        certificate_id: str = "",
    ) -> Dict[str, Any]:
        p = self.get_portfolio(faculty_id)
        item = {
            "title": title,
            "provider": provider,
            "score_pct": score_pct,
            "date_completed": date_completed,
            "certificate_id": certificate_id,
        }
        p.certifications.append(item)
        return item

    def add_consultancy(
        self,
        faculty_id: str,
        title: str,
        client: str,
        amount: float,
        year: str,
        status: str = "completed",
    ) -> Dict[str, Any]:
        p = self.get_portfolio(faculty_id)
        item = {
            "title": title,
            "client": client,
            "amount": float(amount),
            "year": year,
            "status": status,
        }
        p.consultancy_projects.append(item)
        return item

    def summary_stats(self) -> Dict[str, Any]:
        total_fdps = sum(len(p.fdps) for p in self.portfolios.values())
        total_certs = sum(len(p.certifications) for p in self.portfolios.values())
        total_consultancy = sum(
            c["amount"] for p in self.portfolios.values() for c in p.consultancy_projects
        )
        phd_count = sum(
            1 for p in self.portfolios.values() if "ph" in p.highest_qualification.lower()
        )
        return {
            "faculty_portfolios": len(self.portfolios),
            "phd_holders": phd_count,
            "total_fdps": total_fdps,
            "total_certifications": total_certs,
            "total_consultancy_amount": round(total_consultancy, 2),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {"portfolios": {fid: p.to_dict() for fid, p in self.portfolios.items()}}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FacultyPortfolioManager":
        mgr = cls()
        for fid, pdata in data.get("portfolios", {}).items():
            mgr.portfolios[fid] = FacultyPortfolio.from_dict(pdata)
        return mgr
