"""Faculty workload allocation, norm compliance, and department reporting."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import AcademicDuty, Faculty, TeachingAllocation


class WorkloadManager:
    """Manages faculty profiles, teaching allocations, academic duties, and workload norms."""

    def __init__(self) -> None:
        self.faculty: Dict[str, Faculty] = {}
        self.allocations: Dict[str, TeachingAllocation] = {}
        self.duties: Dict[str, AcademicDuty] = {}

    def add_faculty(
        self,
        faculty_id: str,
        name: str,
        designation: str,
        department: str,
        max_weekly_hours: float = 16.0,
        min_weekly_hours: float = 8.0,
        email: str = "",
    ) -> Faculty:
        if faculty_id in self.faculty:
            raise ConflictError(f"Faculty '{faculty_id}' already exists.")
        if min_weekly_hours < 0 or max_weekly_hours <= 0 or min_weekly_hours > max_weekly_hours:
            raise ValidationError("Invalid weekly hour norms for faculty.")
        member = Faculty(
            faculty_id=faculty_id,
            name=name,
            designation=designation,
            department=department,
            max_weekly_hours=float(max_weekly_hours),
            min_weekly_hours=float(min_weekly_hours),
            email=email,
        )
        self.faculty[faculty_id] = member
        return member

    def get_faculty(self, faculty_id: str) -> Faculty:
        if faculty_id not in self.faculty:
            raise NotFoundError(f"Faculty '{faculty_id}' not found.")
        return self.faculty[faculty_id]

    def assign_teaching(
        self,
        allocation_id: str,
        faculty_id: str,
        course_code: str,
        semester: str,
        lecture_hours: float = 0.0,
        tutorial_hours: float = 0.0,
        practical_hours: float = 0.0,
        lab_batches: int = 1,
        section: str = "A",
    ) -> TeachingAllocation:
        self.get_faculty(faculty_id)
        if allocation_id in self.allocations:
            raise ConflictError(f"Teaching allocation '{allocation_id}' already exists.")
        if lecture_hours < 0 or tutorial_hours < 0 or practical_hours < 0 or lab_batches < 1:
            raise ValidationError("Teaching hours cannot be negative and lab_batches must be >= 1.")
        alloc = TeachingAllocation(
            allocation_id=allocation_id,
            faculty_id=faculty_id,
            course_code=course_code,
            semester=semester,
            lecture_hours=float(lecture_hours),
            tutorial_hours=float(tutorial_hours),
            practical_hours=float(practical_hours),
            lab_batches=int(lab_batches),
            section=section,
        )
        self.allocations[allocation_id] = alloc
        return alloc

    def assign_duty(
        self,
        duty_id: str,
        faculty_id: str,
        title: str,
        category: str,
        weekly_hours: float,
        semester: str,
        description: str = "",
    ) -> AcademicDuty:
        self.get_faculty(faculty_id)
        if duty_id in self.duties:
            raise ConflictError(f"Academic duty '{duty_id}' already exists.")
        if weekly_hours < 0:
            raise ValidationError("weekly_hours cannot be negative.")
        duty = AcademicDuty(
            duty_id=duty_id,
            faculty_id=faculty_id,
            title=title,
            category=category,
            weekly_hours=float(weekly_hours),
            semester=semester,
            description=description,
        )
        self.duties[duty_id] = duty
        return duty

    def faculty_workload(
        self,
        faculty_id: str,
        semester: Optional[str] = None,
        weeks_in_semester: int = 15,
    ) -> Dict[str, Any]:
        """Compute detailed weekly and semester workload for a faculty member."""
        member = self.get_faculty(faculty_id)
        allocs = [
            a
            for a in self.allocations.values()
            if a.faculty_id == faculty_id and (semester is None or a.semester == semester)
        ]
        duties = [
            d
            for d in self.duties.values()
            if d.faculty_id == faculty_id and (semester is None or d.semester == semester)
        ]

        lecture_hrs = sum(a.lecture_hours for a in allocs)
        tutorial_hrs = sum(a.tutorial_hours for a in allocs)
        practical_hrs = sum(a.practical_hours * a.lab_batches for a in allocs)
        teaching_weekly = round(lecture_hrs + tutorial_hrs + practical_hrs, 2)
        duty_weekly = round(sum(d.weekly_hours for d in duties), 2)
        total_weekly = round(teaching_weekly + duty_weekly, 2)

        if total_weekly > member.max_weekly_hours:
            status = "overloaded"
            variance = round(total_weekly - member.max_weekly_hours, 2)
        elif total_weekly < member.min_weekly_hours:
            status = "underloaded"
            variance = round(total_weekly - member.min_weekly_hours, 2)
        else:
            status = "optimal"
            variance = 0.0

        utilization_pct = (
            round((total_weekly / member.max_weekly_hours) * 100.0, 2)
            if member.max_weekly_hours > 0
            else 0.0
        )

        return {
            "faculty_id": member.faculty_id,
            "name": member.name,
            "designation": member.designation,
            "department": member.department,
            "semester": semester or "all",
            "min_weekly_hours": member.min_weekly_hours,
            "max_weekly_hours": member.max_weekly_hours,
            "lecture_hours": round(lecture_hrs, 2),
            "tutorial_hours": round(tutorial_hrs, 2),
            "practical_hours": round(practical_hrs, 2),
            "teaching_weekly_hours": teaching_weekly,
            "duty_weekly_hours": duty_weekly,
            "total_weekly_hours": total_weekly,
            "total_semester_hours": round(total_weekly * weeks_in_semester, 2),
            "utilization_pct": utilization_pct,
            "status": status,
            "norm_variance_hours": variance,
            "courses": [
                {
                    "allocation_id": a.allocation_id,
                    "course_code": a.course_code,
                    "section": a.section,
                    "semester": a.semester,
                    "ltp": f"{a.lecture_hours:g}-{a.tutorial_hours:g}-{a.practical_hours:g} (x{a.lab_batches})",
                    "weekly_hours": a.total_weekly_hours,
                }
                for a in allocs
            ],
            "duties": [d.to_dict() for d in duties],
        }

    def department_summary(
        self,
        semester: Optional[str] = None,
        department: Optional[str] = None,
        weeks_in_semester: int = 15,
    ) -> Dict[str, Any]:
        """Aggregate workload across all faculty with overload/underload alerts."""
        target_faculty = [
            f for f in self.faculty.values() if department is None or f.department == department
        ]
        target_faculty.sort(key=lambda f: f.faculty_id)
        reports = [
            self.faculty_workload(f.faculty_id, semester=semester, weeks_in_semester=weeks_in_semester)
            for f in target_faculty
        ]
        overloaded = [r for r in reports if r["status"] == "overloaded"]
        underloaded = [r for r in reports if r["status"] == "underloaded"]
        total_weekly = round(sum(r["total_weekly_hours"] for r in reports), 2)
        avg_weekly = round(total_weekly / len(reports), 2) if reports else 0.0

        return {
            "department": department or "all",
            "semester": semester or "all",
            "faculty_count": len(reports),
            "total_weekly_hours": total_weekly,
            "average_weekly_hours": avg_weekly,
            "overloaded_count": len(overloaded),
            "underloaded_count": len(underloaded),
            "optimal_count": len(reports) - len(overloaded) - len(underloaded),
            "faculty_reports": reports,
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "faculty": {fid: f.to_dict() for fid, f in self.faculty.items()},
            "allocations": {aid: a.to_dict() for aid, a in self.allocations.items()},
            "duties": {did: d.to_dict() for did, d in self.duties.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkloadManager":
        mgr = cls()
        for fid, fdata in data.get("faculty", {}).items():
            mgr.faculty[fid] = Faculty.from_dict(fdata)
        for aid, adata in data.get("allocations", {}).items():
            mgr.allocations[aid] = TeachingAllocation.from_dict(adata)
        for did, ddata in data.get("duties", {}).items():
            mgr.duties[did] = AcademicDuty.from_dict(ddata)
        return mgr
