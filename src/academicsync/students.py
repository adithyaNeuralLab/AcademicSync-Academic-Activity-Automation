"""Comprehensive Student Information Management (SIM) module."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError


@dataclass
class StudentProfile:
    """Extended student profile with USN, batch, progression, and academic history."""

    student_id: str
    name: str
    usn: str = ""
    program: str = ""
    department: str = ""
    batch: str = ""
    admission_year: int = 2024
    current_semester: int = 1
    section: str = "A"
    email: str = ""
    phone: str = ""
    guardian_name: str = ""
    guardian_contact: str = ""
    status: str = "active"  # active | graduated | detained | withdrawn
    course_registrations: Dict[str, List[str]] = field(default_factory=dict)  # semester_label -> [course_codes]
    academic_history: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "student_id": self.student_id,
            "name": self.name,
            "usn": self.usn or self.student_id,
            "program": self.program,
            "department": self.department,
            "batch": self.batch,
            "admission_year": self.admission_year,
            "current_semester": self.current_semester,
            "section": self.section,
            "email": self.email,
            "phone": self.phone,
            "guardian_name": self.guardian_name,
            "guardian_contact": self.guardian_contact,
            "status": self.status,
            "course_registrations": {k: list(v) for k, v in self.course_registrations.items()},
            "academic_history": list(self.academic_history),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StudentProfile":
        return cls(
            student_id=data["student_id"],
            name=data["name"],
            usn=data.get("usn", ""),
            program=data.get("program", ""),
            department=data.get("department", ""),
            batch=data.get("batch", ""),
            admission_year=int(data.get("admission_year", 2024)),
            current_semester=int(data.get("current_semester", 1)),
            section=data.get("section", "A"),
            email=data.get("email", ""),
            phone=data.get("phone", ""),
            guardian_name=data.get("guardian_name", ""),
            guardian_contact=data.get("guardian_contact", ""),
            status=data.get("status", "active"),
            course_registrations={k: list(v) for k, v in data.get("course_registrations", {}).items()},
            academic_history=list(data.get("academic_history", [])),
        )


class StudentInformationManager:
    """Manages student profiles, USN lookup, semester progression, and academic history."""

    def __init__(self) -> None:
        self.profiles: Dict[str, StudentProfile] = {}

    def register_student(
        self,
        student_id: str,
        name: str,
        usn: str = "",
        program: str = "",
        department: str = "",
        batch: str = "",
        admission_year: int = 2024,
        current_semester: int = 1,
        section: str = "A",
        email: str = "",
        phone: str = "",
        guardian_name: str = "",
        guardian_contact: str = "",
    ) -> StudentProfile:
        if student_id in self.profiles:
            raise ConflictError(f"Student profile '{student_id}' already exists.")
        if current_semester < 1:
            raise ValidationError("current_semester must be >= 1.")
        profile = StudentProfile(
            student_id=student_id,
            name=name,
            usn=usn or student_id,
            program=program,
            department=department,
            batch=batch or f"{admission_year}-{admission_year + 4}",
            admission_year=int(admission_year),
            current_semester=int(current_semester),
            section=section,
            email=email,
            phone=phone,
            guardian_name=guardian_name,
            guardian_contact=guardian_contact,
        )
        self.profiles[student_id] = profile
        return profile

    def get_student(self, student_id: str) -> StudentProfile:
        if student_id not in self.profiles:
            raise NotFoundError(f"Student '{student_id}' not found.")
        return self.profiles[student_id]

    def find_by_usn(self, usn: str) -> StudentProfile:
        for prof in self.profiles.values():
            if prof.usn == usn or prof.student_id == usn:
                return prof
        raise NotFoundError(f"Student with USN '{usn}' not found.")

    def register_courses(self, student_id: str, semester_label: str, course_codes: List[str]) -> List[str]:
        prof = self.get_student(student_id)
        reg = prof.course_registrations.setdefault(semester_label, [])
        for code in course_codes:
            if code not in reg:
                reg.append(code)
        return list(reg)

    def record_semester_result(
        self,
        student_id: str,
        semester_number: int,
        semester_label: str,
        sgpa: float,
        credits_attempted: float,
        credits_earned: float,
        backlogs: int = 0,
        subject_records: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        prof = self.get_student(student_id)
        if not (0.0 <= sgpa <= 10.0):
            raise ValidationError("sgpa must be between 0.0 and 10.0.")
        entry = {
            "semester_number": int(semester_number),
            "semester_label": semester_label,
            "sgpa": round(float(sgpa), 2),
            "credits_attempted": float(credits_attempted),
            "credits_earned": float(credits_earned),
            "backlogs": int(backlogs),
            "subject_records": list(subject_records or []),
        }
        # Replace existing record for same semester_number if present
        prof.academic_history = [h for h in prof.academic_history if h["semester_number"] != semester_number]
        prof.academic_history.append(entry)
        prof.academic_history.sort(key=lambda h: h["semester_number"])
        return entry

    def progress_semester(
        self,
        student_id: str,
        promote: bool = True,
        max_semesters: int = 8,
    ) -> StudentProfile:
        prof = self.get_student(student_id)
        if not promote:
            prof.status = "detained"
            return prof
        if prof.current_semester >= max_semesters:
            prof.status = "graduated"
        else:
            prof.current_semester += 1
            prof.status = "active"
        return prof

    def batch_summary(self, batch: Optional[str] = None, department: Optional[str] = None) -> Dict[str, Any]:
        selected = [
            p
            for p in self.profiles.values()
            if (batch is None or p.batch == batch) and (department is None or p.department == department)
        ]
        by_sem: Dict[int, int] = {}
        by_status: Dict[str, int] = {}
        for p in selected:
            by_sem[p.current_semester] = by_sem.get(p.current_semester, 0) + 1
            by_status[p.status] = by_status.get(p.status, 0) + 1
        return {
            "total_students": len(selected),
            "by_semester": by_sem,
            "by_status": by_status,
            "students": [p.to_dict() for p in sorted(selected, key=lambda s: s.student_id)],
        }

    def to_dict(self) -> Dict[str, Any]:
        return {"profiles": {sid: p.to_dict() for sid, p in self.profiles.items()}}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StudentInformationManager":
        mgr = cls()
        for sid, pdata in data.get("profiles", {}).items():
            mgr.profiles[sid] = StudentProfile.from_dict(pdata)
        return mgr
