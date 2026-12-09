"""Centralized Document Management System (version control, approval workflows, signatures, expiry)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import parse_date


@dataclass
class DocumentVersion:
    """Single immutable version of a managed academic document."""

    version_number: int
    content: str
    content_sha256: str
    uploaded_by: str
    uploaded_at: str
    change_note: str = ""
    signature_hash: Optional[str] = None
    signed_by: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version_number": self.version_number,
            "content": self.content,
            "content_sha256": self.content_sha256,
            "uploaded_by": self.uploaded_by,
            "uploaded_at": self.uploaded_at,
            "change_note": self.change_note,
            "signature_hash": self.signature_hash,
            "signed_by": self.signed_by,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentVersion":
        return cls(**data)


@dataclass
class ManagedDocument:
    """Academic record stored in the centralized DMS."""

    doc_id: str
    title: str
    category: str  # syllabus | course_file | minutes | accreditation_evidence | circular | policy
    owner_id: str
    evidence_tags: List[str] = field(default_factory=list)
    approval_status: str = "draft"  # draft | submitted | approved | rejected
    approver_id: Optional[str] = None
    expiry_date: Optional[date] = None
    versions: List[DocumentVersion] = field(default_factory=list)

    @property
    def latest_version(self) -> Optional[DocumentVersion]:
        return self.versions[-1] if self.versions else None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "category": self.category,
            "owner_id": self.owner_id,
            "evidence_tags": list(self.evidence_tags),
            "approval_status": self.approval_status,
            "approver_id": self.approver_id,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "versions": [v.to_dict() for v in self.versions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ManagedDocument":
        return cls(
            doc_id=data["doc_id"],
            title=data["title"],
            category=data["category"],
            owner_id=data["owner_id"],
            evidence_tags=list(data.get("evidence_tags", [])),
            approval_status=data.get("approval_status", "draft"),
            approver_id=data.get("approver_id"),
            expiry_date=parse_date(data["expiry_date"]) if data.get("expiry_date") else None,
            versions=[DocumentVersion.from_dict(v) for v in data.get("versions", [])],
        )


class DocumentRepository:
    """Manages versioned academic records, approvals, digital signatures, and expiry reminders."""

    def __init__(self) -> None:
        self.documents: Dict[str, ManagedDocument] = {}

    def create_document(
        self,
        doc_id: str,
        title: str,
        category: str,
        owner_id: str,
        content: str,
        evidence_tags: Optional[List[str]] = None,
        expiry_date: Optional[date | str] = None,
        change_note: str = "Initial version",
    ) -> ManagedDocument:
        if doc_id in self.documents:
            raise ConflictError(f"Document '{doc_id}' already exists.")
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        v1 = DocumentVersion(
            version_number=1,
            content=content,
            content_sha256=digest,
            uploaded_by=owner_id,
            uploaded_at=datetime.now().isoformat(timespec="seconds"),
            change_note=change_note,
        )
        doc = ManagedDocument(
            doc_id=doc_id,
            title=title,
            category=category,
            owner_id=owner_id,
            evidence_tags=list(evidence_tags or []),
            expiry_date=parse_date(expiry_date) if expiry_date else None,
            versions=[v1],
        )
        self.documents[doc_id] = doc
        return doc

    def add_version(
        self,
        doc_id: str,
        content: str,
        uploaded_by: str,
        change_note: str = "",
    ) -> DocumentVersion:
        doc = self.get_document(doc_id)
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        ver = DocumentVersion(
            version_number=len(doc.versions) + 1,
            content=content,
            content_sha256=digest,
            uploaded_by=uploaded_by,
            uploaded_at=datetime.now().isoformat(timespec="seconds"),
            change_note=change_note,
        )
        doc.versions.append(ver)
        doc.approval_status = "draft"
        return ver

    def get_document(self, doc_id: str) -> ManagedDocument:
        if doc_id not in self.documents:
            raise NotFoundError(f"Document '{doc_id}' not found.")
        return self.documents[doc_id]

    def submit_for_approval(self, doc_id: str) -> ManagedDocument:
        doc = self.get_document(doc_id)
        doc.approval_status = "submitted"
        return doc

    def approve_and_sign(self, doc_id: str, approver_id: str, approve: bool = True) -> ManagedDocument:
        doc = self.get_document(doc_id)
        latest = doc.latest_version
        if latest is None:
            raise ValidationError("Document has no versions.")
        doc.approver_id = approver_id
        doc.approval_status = "approved" if approve else "rejected"
        if approve:
            sig_payload = f"{doc.doc_id}:v{latest.version_number}:{latest.content_sha256}:{approver_id}"
            latest.signature_hash = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()
            latest.signed_by = approver_id
        return doc

    def expiring_documents(self, as_of: Optional[date | str] = None, within_days: int = 30) -> List[Dict[str, Any]]:
        ref = parse_date(as_of) if as_of else date.today()
        alerts: List[Dict[str, Any]] = []
        for doc in self.documents.values():
            if doc.expiry_date is None:
                continue
            days_left = (doc.expiry_date - ref).days
            if days_left <= within_days:
                alerts.append(
                    {
                        "doc_id": doc.doc_id,
                        "title": doc.title,
                        "expiry_date": doc.expiry_date.isoformat(),
                        "days_remaining": days_left,
                        "expired": days_left < 0,
                    }
                )
        return alerts

    def search_by_tag(self, tag: str) -> List[ManagedDocument]:
        return [d for d in self.documents.values() if tag in d.evidence_tags]

    def to_dict(self) -> Dict[str, Any]:
        return {"documents": {did: d.to_dict() for did, d in self.documents.items()}}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentRepository":
        repo = cls()
        for did, ddata in data.get("documents", {}).items():
            repo.documents[did] = ManagedDocument.from_dict(ddata)
        return repo
