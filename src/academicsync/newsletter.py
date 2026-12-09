"""Department Newsletter Automation generating HTML, Markdown, PDF, and DOCX newsletters."""

from __future__ import annotations

import html
import io
import textwrap
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import InstitutionInfo


def _render_minimal_pdf(title: str, lines: List[str]) -> bytes:
    """Build a valid multi-page PDF 1.4 document with Helvetica typography (zero dependencies)."""
    wrapped_lines: List[str] = [title, "=" * min(len(title), 72), ""]
    for raw in lines:
        if not raw.strip():
            wrapped_lines.append("")
        else:
            wrapped_lines.extend(textwrap.wrap(raw, width=85) or [""])

    lines_per_page = 46
    pages_lines = [
        wrapped_lines[i : i + lines_per_page]
        for i in range(0, max(len(wrapped_lines), 1), lines_per_page)
    ]

    objects: List[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    page_obj_nums: List[int] = []
    next_obj = 4
    page_entries: List[tuple[int, int, bytes]] = []

    for plines in pages_lines:
        stream_parts = ["BT", "/F1 10 Tf", "50 760 Td", "14 TL"]
        for line in plines:
            escaped = (
                line.replace("\\", "\\\\")
                .replace("(", "\\(")
                .replace(")", "\\)")
                .encode("latin-1", "replace")
                .decode("latin-1")
            )
            stream_parts.append(f"({escaped}) Tj T*")
        stream_parts.append("ET")
        stream_bytes = "\n".join(stream_parts).encode("latin-1")
        page_id = next_obj
        content_id = next_obj + 1
        next_obj += 2
        page_obj_nums.append(page_id)
        page_entries.append((page_id, content_id, stream_bytes))

    kids = " ".join(f"{pid} 0 R" for pid in page_obj_nums)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_obj_nums)} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    for page_id, content_id, stream_bytes in page_entries:
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode("ascii")
        )
        objects.append(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets: List[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{idx} 0 obj\n".encode("ascii"))
        out.write(obj)
        out.write(b"\nendobj\n")

    xref_pos = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.write(f"{off:010d} 00000 n \n".encode("ascii"))
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return out.getvalue()


def _render_minimal_docx(title: str, paragraphs: List[str]) -> bytes:
    """Build a valid OpenXML .docx archive using stdlib zipfile (zero dependencies)."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    body_paras = [
        f"<w:p><w:r><w:rPr><w:b/><w:sz w:val='32'/></w:rPr><w:t>{html.escape(title)}</w:t></w:r></w:p>"
    ]
    for p in paragraphs:
        body_paras.append(f"<w:p><w:r><w:t xml:space='preserve'>{html.escape(p)}</w:t></w:r></w:p>")
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(body_paras)}<w:sectPr/></w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()


class NewsletterGenerator:
    """Collects department achievements and renders semester newsletters in HTML, MD, PDF, and DOCX."""

    def __init__(self, institution: InstitutionInfo) -> None:
        self.institution = institution

    def collect_highlights(
        self,
        publications: List[Dict[str, Any]],
        fdps_and_certs: List[Dict[str, Any]],
        placements: List[Dict[str, Any]],
        internships: List[Dict[str, Any]],
        events: List[Dict[str, Any]],
        project_demos: Optional[List[Dict[str, Any]]] = None,
        extra_achievements: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return {
            "institution": self.institution.to_dict(),
            "generated_at": datetime.now().strftime("%Y-%m-%d"),
            "publications": publications,
            "fdps_and_certifications": fdps_and_certs,
            "placements": placements,
            "internships": internships,
            "events": events,
            "project_demos": project_demos or [],
            "achievements": extra_achievements or [],
        }

    def export_bundle(
        self,
        highlights: Dict[str, Any],
        output_dir: str | Path,
        basename: str = "department_newsletter",
        formats: tuple[str, ...] = ("md", "html", "pdf", "docx"),
    ) -> List[str]:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        title = f"{self.institution.department} Newsletter – {self.institution.semester} ({self.institution.academic_year})"
        written: List[str] = []

        md_lines = [
            f"# {title}",
            f"**{self.institution.name}** | Program: {self.institution.program or 'All'}",
            "",
            "## 1. Research & Publications",
        ]
        for pub in highlights.get("publications", []):
            md_lines.append(f"- **{pub['title']}** ({pub['venue']}, {pub['year']}) – {pub.get('indexing', '')}")
        if not highlights.get("publications"):
            md_lines.append("- No publications recorded for this issue.")

        md_lines.extend(["", "## 2. Faculty FDPs & NPTEL Certifications"])
        for fc in highlights.get("fdps_and_certifications", []):
            md_lines.append(f"- {fc.get('faculty_id', '')}: {fc.get('title', '')} ({fc.get('provider', fc.get('organizer', ''))})")
        if not highlights.get("fdps_and_certifications"):
            md_lines.append("- No FDPs or certifications recorded.")

        md_lines.extend(["", "## 3. Placements & Internships"])
        for pl in highlights.get("placements", []):
            md_lines.append(f"- Student `{pl['student_id']}` placed at **{pl.get('company_name', pl['drive_id'])}** ({pl.get('offered_ctc_lpa', 0)} LPA)")
        for it in highlights.get("internships", []):
            md_lines.append(f"- Internship: `{it['student_id']}` at **{it['company_name']}** ({it['domain']}, {it['duration_weeks']} weeks)")
        if not highlights.get("placements") and not highlights.get("internships"):
            md_lines.append("- No placements or internships recorded.")

        md_lines.extend(["", "## 4. Events, Workshops & Project Demonstrations"])
        for ev in highlights.get("events", []):
            md_lines.append(f"- [{ev['event_date']}] **{ev['title']}** ({ev['category']}, {len(ev.get('participants', []))} participants)")
        for pr in highlights.get("project_demos", []):
            md_lines.append(f"- Project: **{pr.get('title', '')}** ({pr.get('course_code', '')})")
        for ach in highlights.get("achievements", []):
            md_lines.append(f"- {ach}")

        if "md" in formats:
            p = out / f"{basename}.md"
            p.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
            written.append(str(p))

        if "html" in formats:
            html_items = "".join(
                f"<li>{html.escape(line.lstrip('- ').replace('**', ''))}</li>"
                if line.startswith("- ")
                else (f"<h2>{html.escape(line.lstrip('# '))}</h2>" if line.startswith("## ") else f"<p>{html.escape(line)}</p>")
                for line in md_lines[2:]
                if line.strip()
            )
            html_doc = (
                f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
                f"<style>body{{font-family:Segoe UI,sans-serif;max-width:900px;margin:2rem auto;padding:1.5rem;line-height:1.6;}}"
                f"h1{{color:#1e3a8a;border-bottom:2px solid #1e3a8a;padding-bottom:0.5rem;}}h2{{color:#0f172a;margin-top:1.5rem;}}</style>"
                f"</head><body><h1>{html.escape(title)}</h1>{html_items}</body></html>"
            )
            p = out / f"{basename}.html"
            p.write_text(html_doc, encoding="utf-8")
            written.append(str(p))

        plain_lines = [line.replace("**", "").replace("`", "") for line in md_lines[1:]]
        if "pdf" in formats:
            p = out / f"{basename}.pdf"
            p.write_bytes(_render_minimal_pdf(title, plain_lines))
            written.append(str(p))

        if "docx" in formats:
            p = out / f"{basename}.docx"
            p.write_bytes(_render_minimal_docx(title, plain_lines))
            written.append(str(p))

        return written
