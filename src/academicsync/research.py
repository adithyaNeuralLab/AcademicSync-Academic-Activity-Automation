"""Research, publication, citation metrics, funded projects, and patent management."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .exceptions import ConflictError


@dataclass
class Publication:
    """Journal or conference publication record."""

    pub_id: str
    title: str
    authors: List[str]
    owner_id: str  # faculty_id or student_id
    pub_type: str  # journal | conference | book_chapter
    venue: str
    year: int
    doi: str = ""
    indexing: str = "Scopus"  # SCI | SCIE | Scopus | UGC-CARE | Web of Science | IEEE
    citations: int = 0
    owner_role: str = "faculty"  # faculty | student

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pub_id": self.pub_id,
            "title": self.title,
            "authors": list(self.authors),
            "owner_id": self.owner_id,
            "pub_type": self.pub_type,
            "venue": self.venue,
            "year": self.year,
            "doi": self.doi,
            "indexing": self.indexing,
            "citations": self.citations,
            "owner_role": self.owner_role,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Publication":
        return cls(**data)


@dataclass
class FundedProject:
    """Funded research project or grant proposal."""

    project_id: str
    title: str
    pi_id: str
    agency: str
    amount: float
    year: int
    status: str = "ongoing"  # proposed | sanctioned | ongoing | completed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "title": self.title,
            "pi_id": self.pi_id,
            "agency": self.agency,
            "amount": self.amount,
            "year": self.year,
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FundedProject":
        return cls(**data)


@dataclass
class PatentRecord:
    """Patent or intellectual property filing."""

    patent_id: str
    title: str
    inventors: List[str]
    owner_id: str
    application_number: str
    year: int
    status: str = "filed"  # filed | published | granted

    def to_dict(self) -> Dict[str, Any]:
        return {
            "patent_id": self.patent_id,
            "title": self.title,
            "inventors": list(self.inventors),
            "owner_id": self.owner_id,
            "application_number": self.application_number,
            "year": self.year,
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PatentRecord":
        return cls(**data)


class ResearchManager:
    """Tracks publications, citation metrics (h-index, i10-index), funded projects, and patents."""

    def __init__(self) -> None:
        self.publications: Dict[str, Publication] = {}
        self.projects: Dict[str, FundedProject] = {}
        self.patents: Dict[str, PatentRecord] = {}

    def add_publication(
        self,
        pub_id: str,
        title: str,
        authors: List[str],
        owner_id: str,
        pub_type: str,
        venue: str,
        year: int,
        doi: str = "",
        indexing: str = "Scopus",
        citations: int = 0,
        owner_role: str = "faculty",
    ) -> Publication:
        if pub_id in self.publications:
            raise ConflictError(f"Publication '{pub_id}' already exists.")
        pub = Publication(
            pub_id=pub_id,
            title=title,
            authors=list(authors),
            owner_id=owner_id,
            pub_type=pub_type,
            venue=venue,
            year=int(year),
            doi=doi,
            indexing=indexing,
            citations=int(citations),
            owner_role=owner_role,
        )
        self.publications[pub_id] = pub
        return pub

    def add_funded_project(
        self,
        project_id: str,
        title: str,
        pi_id: str,
        agency: str,
        amount: float,
        year: int,
        status: str = "ongoing",
    ) -> FundedProject:
        if project_id in self.projects:
            raise ConflictError(f"Funded project '{project_id}' already exists.")
        proj = FundedProject(
            project_id=project_id,
            title=title,
            pi_id=pi_id,
            agency=agency,
            amount=float(amount),
            year=int(year),
            status=status,
        )
        self.projects[project_id] = proj
        return proj

    def add_patent(
        self,
        patent_id: str,
        title: str,
        inventors: List[str],
        owner_id: str,
        application_number: str,
        year: int,
        status: str = "filed",
    ) -> PatentRecord:
        if patent_id in self.patents:
            raise ConflictError(f"Patent '{patent_id}' already exists.")
        pat = PatentRecord(
            patent_id=patent_id,
            title=title,
            inventors=list(inventors),
            owner_id=owner_id,
            application_number=application_number,
            year=int(year),
            status=status,
        )
        self.patents[patent_id] = pat
        return pat

    def citation_metrics(self, owner_id: Optional[str] = None) -> Dict[str, Any]:
        """Compute total publications, total citations, h-index, and i10-index."""
        pubs = [
            p for p in self.publications.values() if owner_id is None or p.owner_id == owner_id
        ]
        cites = sorted((p.citations for p in pubs), reverse=True)
        h_index = sum(1 for idx, c in enumerate(cites, start=1) if c >= idx)
        i10_index = sum(1 for c in cites if c >= 10)
        by_indexing: Dict[str, int] = {}
        for p in pubs:
            by_indexing[p.indexing] = by_indexing.get(p.indexing, 0) + 1
        return {
            "owner_id": owner_id or "all",
            "publication_count": len(pubs),
            "total_citations": sum(cites),
            "h_index": h_index,
            "i10_index": i10_index,
            "by_indexing": by_indexing,
        }

    def research_summary(self) -> Dict[str, Any]:
        sanctioned_amount = sum(
            pr.amount for pr in self.projects.values() if pr.status in {"sanctioned", "ongoing", "completed"}
        )
        return {
            **self.citation_metrics(),
            "funded_projects_count": len(self.projects),
            "total_sanctioned_funding": round(sanctioned_amount, 2),
            "patents_count": len(self.patents),
            "granted_patents": sum(1 for pt in self.patents.values() if pt.status == "granted"),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "publications": {pid: p.to_dict() for pid, p in self.publications.items()},
            "projects": {pid: pr.to_dict() for pid, pr in self.projects.items()},
            "patents": {pid: pt.to_dict() for pid, pt in self.patents.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResearchManager":
        mgr = cls()
        for pid, pdata in data.get("publications", {}).items():
            mgr.publications[pid] = Publication.from_dict(pdata)
        for pid, prdata in data.get("projects", {}).items():
            mgr.projects[pid] = FundedProject.from_dict(prdata)
        for pid, ptdata in data.get("patents", {}).items():
            mgr.patents[pid] = PatentRecord.from_dict(ptdata)
        return mgr
