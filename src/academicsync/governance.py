"""Multi-institution/department/programme hierarchy, RBAC, privacy controls, and encrypted backups."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import zlib
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationError


class AcademicRole(str, Enum):
    """Institutional RBAC roles."""

    ADMINISTRATOR = "administrator"
    PRINCIPAL = "principal"
    HOD = "hod"
    FACULTY = "faculty"
    CLASS_COORDINATOR = "class_coordinator"
    MENTOR = "mentor"
    EXAMINATION_COORDINATOR = "examination_coordinator"
    ACCREDITATION_COORDINATOR = "accreditation_coordinator"


ROLE_PERMISSIONS: Dict[AcademicRole, Set[str]] = {
    AcademicRole.ADMINISTRATOR: {"*"},
    AcademicRole.PRINCIPAL: {
        "view_all",
        "approve_documents",
        "manage_policies",
        "manage_governance",
        "view_analytics",
        "view_accreditation",
        "generate_reports",
        "manage_meetings",
    },
    AcademicRole.HOD: {
        "view_department",
        "approve_documents",
        "manage_workload",
        "manage_timetable",
        "manage_leave",
        "view_analytics",
        "view_accreditation",
        "generate_reports",
        "manage_meetings",
        "manage_newsletter",
    },
    AcademicRole.FACULTY: {
        "manage_lesson_plan",
        "mark_attendance",
        "manage_assessments",
        "manage_question_bank",
        "manage_portfolio",
        "view_courses",
        "submit_documents",
    },
    AcademicRole.CLASS_COORDINATOR: {
        "view_department",
        "mark_attendance",
        "manage_timetable",
        "manage_mentoring",
        "view_analytics",
        "generate_reports",
    },
    AcademicRole.MENTOR: {
        "manage_mentoring",
        "view_students",
        "view_analytics",
    },
    AcademicRole.EXAMINATION_COORDINATOR: {
        "manage_exams",
        "manage_question_bank",
        "process_results",
        "manage_revaluation",
        "generate_reports",
    },
    AcademicRole.ACCREDITATION_COORDINATOR: {
        "manage_accreditation",
        "view_accreditation",
        "manage_documents",
        "view_analytics",
        "generate_reports",
    },
}


@dataclass
class InstitutionUnit:
    """Multi-tenant institution, department, programme, and academic-year registration."""

    unit_id: str
    institution_name: str
    department: str
    programme: str
    academic_year: str
    intake: int = 60
    hod_name: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "unit_id": self.unit_id,
            "institution_name": self.institution_name,
            "department": self.department,
            "programme": self.programme,
            "academic_year": self.academic_year,
            "intake": self.intake,
            "hod_name": self.hod_name,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InstitutionUnit":
        return cls(**data)


@dataclass
class UserAccount:
    """RBAC user identity."""

    user_id: str
    name: str
    roles: List[AcademicRole] = field(default_factory=lambda: [AcademicRole.FACULTY])
    department: str = ""
    email: str = ""
    active: bool = True

    def has_permission(self, permission: str) -> bool:
        if not self.active:
            return False
        for role in self.roles:
            perms = ROLE_PERMISSIONS.get(role, set())
            if "*" in perms or permission in perms:
                return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "name": self.name,
            "roles": [r.value for r in self.roles],
            "department": self.department,
            "email": self.email,
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserAccount":
        return cls(
            user_id=data["user_id"],
            name=data["name"],
            roles=[AcademicRole(r) for r in data.get("roles", [AcademicRole.FACULTY.value])],
            department=data.get("department", ""),
            email=data.get("email", ""),
            active=bool(data.get("active", True)),
        )


@dataclass
class RetentionPolicy:
    """Data retention and privacy control settings."""

    attendance_years: int = 5
    assessment_years: int = 7
    accreditation_years: int = 10
    audit_log_years: int = 7
    mask_pii_in_exports: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "attendance_years": self.attendance_years,
            "assessment_years": self.assessment_years,
            "accreditation_years": self.accreditation_years,
            "audit_log_years": self.audit_log_years,
            "mask_pii_in_exports": self.mask_pii_in_exports,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RetentionPolicy":
        return cls(**data)


def _derive_keys(passphrase: str, salt: bytes) -> tuple[bytes, bytes]:
    dk = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, 100_000, dklen=64)
    return dk[:32], dk[32:]


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: List[bytes] = []
    counter = 0
    produced = 0
    while produced < length:
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(8, "big")).digest()
        blocks.append(block)
        produced += len(block)
        counter += 1
    return b"".join(blocks)[:length]


class GovernanceManager:
    """Manages multi-institution units, RBAC users, audit events, retention, and encrypted backups."""

    def __init__(self) -> None:
        self.units: Dict[str, InstitutionUnit] = {}
        self.users: Dict[str, UserAccount] = {}
        self.retention = RetentionPolicy()
        self.security_audit: List[Dict[str, Any]] = []

    def add_unit(
        self,
        unit_id: str,
        institution_name: str,
        department: str,
        programme: str,
        academic_year: str,
        intake: int = 60,
        hod_name: str = "",
    ) -> InstitutionUnit:
        if unit_id in self.units:
            raise ConflictError(f"Institution unit '{unit_id}' already exists.")
        unit = InstitutionUnit(
            unit_id=unit_id,
            institution_name=institution_name,
            department=department,
            programme=programme,
            academic_year=academic_year,
            intake=int(intake),
            hod_name=hod_name,
        )
        self.units[unit_id] = unit
        return unit

    def register_user(
        self,
        user_id: str,
        name: str,
        roles: List[AcademicRole | str],
        department: str = "",
        email: str = "",
    ) -> UserAccount:
        if user_id in self.users:
            raise ConflictError(f"User '{user_id}' already exists.")
        parsed = [r if isinstance(r, AcademicRole) else AcademicRole(r) for r in roles]
        account = UserAccount(user_id=user_id, name=name, roles=parsed, department=department, email=email)
        self.users[user_id] = account
        self.record_audit(user_id, "register_user", f"Registered with roles {[r.value for r in parsed]}")
        return account

    def authorize(self, user_id: str, permission: str) -> UserAccount:
        if user_id not in self.users:
            raise NotFoundError(f"User '{user_id}' not found.")
        user = self.users[user_id]
        if not user.has_permission(permission):
            self.record_audit(user_id, "access_denied", f"Missing permission '{permission}'")
            raise AuthorizationError(f"User '{user_id}' lacks permission '{permission}'.")
        return user

    def record_audit(self, actor: str, action: str, details: str) -> Dict[str, Any]:
        entry = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "actor": actor,
            "action": action,
            "details": details,
        }
        self.security_audit.append(entry)
        return entry

    def redact_pii(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Mask email, phone, and parent contact fields when privacy mode is enabled."""
        if not self.retention.mask_pii_in_exports:
            return payload

        def _mask_val(key: str, val: Any) -> Any:
            lower = key.lower()
            if isinstance(val, dict):
                return {k: _mask_val(k, v) for k, v in val.items()}
            if isinstance(val, list):
                return [_mask_val(key, item) for item in val]
            if isinstance(val, str) and val:
                if "email" in lower and "@" in val:
                    local, dom = val.split("@", 1)
                    return f"{local[:2]}***@{dom}"
                if any(tok in lower for tok in ("phone", "mobile", "contact")):
                    return f"***{val[-4:]}" if len(val) >= 4 else "****"
            return val

        return {k: _mask_val(k, v) for k, v in payload.items()}

    def create_encrypted_backup(
        self,
        workspace_dict: Dict[str, Any],
        passphrase: str,
        output_path: str | Path,
    ) -> Path:
        """Create an authenticated, compressed, encrypted backup archive."""
        if not passphrase or len(passphrase) < 6:
            raise ValidationError("Backup passphrase must be at least 6 characters.")
        plaintext = zlib.compress(json.dumps(workspace_dict).encode("utf-8"), level=6)
        salt = os.urandom(16)
        nonce = os.urandom(16)
        enc_key, mac_key = _derive_keys(passphrase, salt)
        stream = _keystream(enc_key, nonce, len(plaintext))
        ciphertext = bytes(a ^ b for a, b in zip(plaintext, stream))
        mac = hmac.new(mac_key, salt + nonce + ciphertext, hashlib.sha256).digest()
        envelope = {
            "format": "academicsync-backup-v1",
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "salt": base64.b64encode(salt).decode("ascii"),
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "mac": base64.b64encode(mac).decode("ascii"),
            "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        }
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
        self.record_audit("system", "encrypted_backup", f"Backup written to {target}")
        return target

    def restore_encrypted_backup(
        self,
        backup_path: str | Path,
        passphrase: str,
    ) -> Dict[str, Any]:
        """Verify HMAC integrity and decrypt an AcademicSync backup archive."""
        envelope = json.loads(Path(backup_path).read_text(encoding="utf-8"))
        if envelope.get("format") != "academicsync-backup-v1":
            raise ValidationError("Unsupported backup format.")
        salt = base64.b64decode(envelope["salt"])
        nonce = base64.b64decode(envelope["nonce"])
        expected_mac = base64.b64decode(envelope["mac"])
        ciphertext = base64.b64decode(envelope["ciphertext"])
        enc_key, mac_key = _derive_keys(passphrase, salt)
        actual_mac = hmac.new(mac_key, salt + nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(expected_mac, actual_mac):
            raise AuthorizationError("Backup integrity check failed or incorrect passphrase.")
        stream = _keystream(enc_key, nonce, len(ciphertext))
        plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
        return json.loads(zlib.decompress(plaintext).decode("utf-8"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "units": {uid: u.to_dict() for uid, u in self.units.items()},
            "users": {uid: u.to_dict() for uid, u in self.users.items()},
            "retention": self.retention.to_dict(),
            "security_audit": list(self.security_audit),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GovernanceManager":
        mgr = cls()
        for uid, udata in data.get("units", {}).items():
            mgr.units[uid] = InstitutionUnit.from_dict(udata)
        for uid, udata in data.get("users", {}).items():
            mgr.users[uid] = UserAccount.from_dict(udata)
        if "retention" in data:
            mgr.retention = RetentionPolicy.from_dict(data["retention"])
        mgr.security_audit = list(data.get("security_audit", []))
        return mgr
