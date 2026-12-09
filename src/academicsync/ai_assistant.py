"""AI-powered academic assistance with Bloom classification, CO-PO suggestions, and faculty approval."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence

from .models import BloomLevel, CourseOutcome, ProgramOutcome


BLOOM_VERB_MAP: Dict[BloomLevel, List[str]] = {
    BloomLevel.CREATE: ["design", "create", "architect", "develop", "construct", "formulate", "propose", "build", "invent"],
    BloomLevel.EVALUATE: ["evaluate", "assess", "critique", "justify", "judge", "appraise", "validate", "defend", "select"],
    BloomLevel.ANALYZE: ["analyze", "analyse", "compare", "contrast", "examine", "investigate", "differentiate", "debug", "break down"],
    BloomLevel.APPLY: ["apply", "implement", "solve", "use", "execute", "demonstrate", "compute", "calculate", "write"],
    BloomLevel.UNDERSTAND: ["explain", "summarize", "describe", "classify", "interpret", "discuss", "paraphrase", "illustrate"],
    BloomLevel.REMEMBER: ["define", "list", "recall", "identify", "name", "state", "recognize", "memorize"],
}

PO_KEYWORDS: Dict[str, List[str]] = {
    "PO1": ["mathematics", "science", "fundamentals", "engineering", "algorithm", "theory", "model", "compute", "relational"],
    "PO2": ["analyze", "analysis", "problem", "complexity", "investigate", "concurrency", "identify", "debug"],
    "PO3": ["design", "develop", "architect", "schema", "solution", "system", "build", "specification"],
    "PO4": ["experiment", "research", "data", "interpret", "validat", "testing"],
    "PO5": ["tool", "modern", "software", "sql", "python", "git", "framework", "cloud", "mlops"],
    "PO6": ["society", "safety", "health", "legal", "cultural"],
    "PO7": ["environment", "sustainab", "green", "energy"],
    "PO8": ["ethic", "plagiarism", "integrity", "professional"],
    "PO9": ["team", "individual", "collaborat", "group"],
    "PO10": ["communicat", "report", "present", "document"],
    "PO11": ["project", "management", "finance", "budget", "schedule"],
    "PO12": ["lifelong", "learning", "self", "emerging"],
}


@dataclass
class DraftedReport:
    """AI-drafted academic report requiring explicit faculty approval."""

    draft_id: str
    title: str
    body_markdown: str
    approval_status: str = "pending_faculty_approval"  # pending_faculty_approval | approved | rejected
    approved_by: Optional[str] = None
    faculty_notes: str = ""

    def approve(self, faculty_id: str, notes: str = "") -> "DraftedReport":
        self.approval_status = "approved"
        self.approved_by = faculty_id
        self.faculty_notes = notes
        return self

    def to_dict(self) -> Dict[str, Any]:
        return {
            "draft_id": self.draft_id,
            "title": self.title,
            "body_markdown": self.body_markdown,
            "approval_status": self.approval_status,
            "approved_by": self.approved_by,
            "faculty_notes": self.faculty_notes,
        }


class AcademicAIAssistant:
    """Offline-capable AI academic assistant with optional external LLM provider hook."""

    def __init__(self, llm_callback: Optional[Callable[[str], str]] = None) -> None:
        self._llm_callback = llm_callback
        self.drafts: Dict[str, DraftedReport] = {}

    def recommend_bloom_level(self, statement: str) -> Dict[str, Any]:
        """Classify an outcome or question statement into Revised Bloom's Taxonomy (K1–K6)."""
        tokens = set(re.findall(r"[a-z]+", statement.lower()))
        # Check highest cognitive levels first to avoid under-classifying compound verbs
        ordered_levels = [
            BloomLevel.CREATE,
            BloomLevel.EVALUATE,
            BloomLevel.ANALYZE,
            BloomLevel.APPLY,
            BloomLevel.UNDERSTAND,
            BloomLevel.REMEMBER,
        ]
        for lvl in ordered_levels:
            matched = [v for v in BLOOM_VERB_MAP[lvl] if v in tokens or v in statement.lower()]
            if matched:
                return {"bloom_level": lvl, "matched_verbs": matched, "confidence": "high"}
        return {"bloom_level": BloomLevel.UNDERSTAND, "matched_verbs": [], "confidence": "default"}

    def suggest_co_po_mappings(
        self,
        course_outcomes: Sequence[CourseOutcome],
        program_outcomes: Sequence[ProgramOutcome],
    ) -> Dict[str, Dict[str, int]]:
        """Suggest 1–3 CO–PO/PSO correlation strengths based on domain keyword overlap."""
        suggestions: Dict[str, Dict[str, int]] = {}
        for co in course_outcomes:
            co_text = co.description.lower()
            co_tokens = set(re.findall(r"[a-z]{3,}", co_text))
            row: Dict[str, int] = {}
            for po in program_outcomes:
                po_tokens = set(re.findall(r"[a-z]{3,}", f"{po.title} {po.description}".lower()))
                kw_hits = sum(1 for kw in PO_KEYWORDS.get(po.po_code, []) if kw in co_text)
                overlap = len(co_tokens & po_tokens)
                score = kw_hits + overlap
                if score >= 3:
                    row[po.po_code] = 3
                elif score == 2:
                    row[po.po_code] = 2
                elif score == 1:
                    row[po.po_code] = 1
            suggestions[co.co_code] = row
        return suggestions

    def summarize_circular(self, circular_text: str, max_bullets: int = 4) -> Dict[str, Any]:
        """Summarize an institutional circular and extract dates, deadlines, and action items."""
        if self._llm_callback:
            llm_summary = self._llm_callback(f"Summarize academic circular:\n{circular_text}")
        else:
            llm_summary = ""

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", circular_text.strip()) if s.strip()]
        dates_found = re.findall(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", circular_text)
        action_keywords = ("submit", "complete", "conduct", "upload", "attend", "notify", "schedule", "verify", "must")
        action_sentences = [s for s in sentences if any(k in s.lower() for k in action_keywords)]

        bullets = sentences[:max_bullets]
        return {
            "summary": llm_summary or " ".join(bullets[:2]),
            "key_points": bullets,
            "extracted_dates": dates_found,
            "extracted_actions": action_sentences,
        }

    def extract_document_metadata(self, document_text: str) -> Dict[str, Any]:
        """Extract course codes, dates, percentages, and key entities from academic text."""
        course_codes = sorted(set(re.findall(r"\b[A-Z]{2,4}\d{3}\b", document_text)))
        dates = sorted(set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", document_text)))
        percentages = re.findall(r"\b\d+(?:\.\d+)?%", document_text)
        co_refs = sorted(set(re.findall(r"\bCO\d+\b", document_text)))
        po_refs = sorted(set(re.findall(r"\b(?:PO|PSO)\d+\b", document_text)))
        return {
            "course_codes": course_codes,
            "dates": dates,
            "percentages": percentages,
            "co_references": co_refs,
            "po_references": po_refs,
            "word_count": len(document_text.split()),
        }

    def generate_draft_lesson_plan(
        self,
        course_code: str,
        syllabus_outline: str,
        hours_per_topic: float = 2.0,
    ) -> List[Dict[str, Any]]:
        """Parse syllabus text lines into structured unit/topic items ready for LessonPlanManager."""
        draft_topics: List[Dict[str, Any]] = []
        current_unit = 1
        current_unit_title = "Unit 1"
        idx = 0
        for raw_line in syllabus_outline.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            unit_match = re.match(r"^(?:Unit|Module)\s*(\d+)\s*[:\-–]?\s*(.*)$", line, re.IGNORECASE)
            if unit_match:
                current_unit = int(unit_match.group(1))
                current_unit_title = unit_match.group(2).strip() or f"Unit {current_unit}"
                continue
            cleaned = line.lstrip("-*0123456789. ")
            if not cleaned:
                continue
            idx += 1
            co_guess = f"CO{min(current_unit, 5)}"
            draft_topics.append(
                {
                    "topic_id": f"{course_code}-T{idx:02d}",
                    "unit_number": current_unit,
                    "unit_title": current_unit_title,
                    "topic_title": cleaned,
                    "hours": hours_per_topic,
                    "course_outcomes": [co_guess],
                    "pedagogy": "Lecture + Demo" if "lab" in cleaned.lower() or "design" in cleaned.lower() else "Lecture",
                }
            )
        return draft_topics

    def identify_assessment_gaps(
        self,
        expected_cos: Sequence[str],
        components: Sequence[Dict[str, Any]],
        question_papers: Optional[Sequence[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Identify unassessed COs, low-weightage COs, and Bloom's higher-order gaps."""
        co_coverage: Dict[str, float] = {co: 0.0 for co in expected_cos}
        for comp in components:
            for co, w in comp.get("co_weights", {}).items():
                if co in co_coverage:
                    co_coverage[co] += float(w) * float(comp.get("weightage", 1.0))

        unassessed_cos = [co for co, val in co_coverage.items() if val <= 0.0]
        higher_order_marks = 0.0
        total_paper_marks = 0.0
        for paper in question_papers or []:
            total_paper_marks += float(paper.get("total_marks", 0.0))
            for btl, m in paper.get("bloom_distribution", {}).items():
                if any(k in btl for k in ("K4", "K5", "K6")):
                    higher_order_marks += float(m)

        higher_order_pct = (
            round((higher_order_marks / total_paper_marks) * 100.0, 2) if total_paper_marks else None
        )
        recommendations: List[str] = []
        if unassessed_cos:
            recommendations.append(f"Add assessment components or questions covering: {', '.join(unassessed_cos)}.")
        if higher_order_pct is not None and higher_order_pct < 30.0:
            recommendations.append(
                f"Increase higher-order Bloom (K4–K6) share (currently {higher_order_pct}%; recommended >= 30%)."
            )
        return {
            "unassessed_cos": unassessed_cos,
            "co_weighted_coverage": {k: round(v, 2) for k, v in co_coverage.items()},
            "higher_order_bloom_pct": higher_order_pct,
            "recommendations": recommendations,
        }

    def draft_academic_report(
        self,
        draft_id: str,
        title: str,
        metrics_snapshot: Dict[str, Any],
    ) -> DraftedReport:
        """Draft a structured academic review report marked pending faculty approval."""
        lines = [
            f"# {title}",
            "",
            "_Status: Drafted by AcademicSync AI Assistant — Pending Faculty Approval_",
            "",
            "## Key Institutional Metrics",
        ]
        for k, v in metrics_snapshot.items():
            lines.append(f"- **{k.replace('_', ' ').title()}:** {v}")
        draft = DraftedReport(
            draft_id=draft_id,
            title=title,
            body_markdown="\n".join(lines) + "\n",
        )
        self.drafts[draft_id] = draft
        return draft
