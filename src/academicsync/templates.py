"""Configurable report templates for AICTE, NBA, NAAC, VTU, IQAC, and institutional audits."""

from __future__ import annotations

from typing import Any, Dict, List


TEMPLATE_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "AICTE": {
        "title": "AICTE Mandatory Disclosure & Academic Compliance Report",
        "sections": ["institution_profile", "faculty_workload", "student_intake_progression", "research_patents", "placements"],
    },
    "NBA": {
        "title": "NBA Self-Assessment Report (SAR) – Outcome & Faculty Summary",
        "sections": ["co_po_attainment", "nba_readiness", "faculty_sfr_phd", "continuous_improvement", "student_performance"],
    },
    "NAAC": {
        "title": "NAAC Self-Study Report (SSR) – Criterion-Wise Dossier",
        "sections": ["naac_readiness", "teaching_learning", "research_innovation", "student_support_progression", "best_practices"],
    },
    "VTU": {
        "title": "VTU Academic Audit, Attendance & Three-Gate Result Dossier",
        "sections": ["calendar_compliance", "attendance_85_eligibility", "cie_see_three_gate_results", "lesson_plan_delivery"],
    },
    "IQAC": {
        "title": "IQAC Annual Quality Assurance Report (AQAR) Summary",
        "sections": ["compliance_scorecard", "obe_attainment", "fdp_certifications", "mentoring_action_plans", "meetings_mom"],
    },
    "DEPARTMENT_AUDIT": {
        "title": "Departmental Academic Audit Report",
        "sections": ["syllabus_completion", "attendance_shortage", "internal_assessment_stats", "faculty_workload", "coursework_rubrics"],
    },
    "ACADEMIC_AUDIT": {
        "title": "Academic Audit & Quality Verification Report",
        "sections": ["compliance_scorecard", "question_paper_co_coverage", "dms_approvals", "predictive_risks"],
    },
    "INSTITUTIONAL_REVIEW": {
        "title": "Institutional Executive Review & Predictive Analytics Report",
        "sections": ["institution_profile", "predictive_risks", "placement_statistics", "research_summary", "accreditation_readiness"],
    },
}


class ReportTemplateRegistry:
    """Renders structured Markdown/JSON compliance reports formatted for official accreditation bodies."""

    def __init__(self) -> None:
        self.custom_templates: Dict[str, Dict[str, Any]] = {}

    def register_template(self, template_id: str, title: str, sections: List[str]) -> None:
        self.custom_templates[template_id.upper()] = {"title": title, "sections": list(sections)}

    def available_templates(self) -> List[str]:
        return sorted(set(TEMPLATE_SCHEMAS.keys()) | set(self.custom_templates.keys()))

    def render_report(self, template_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        key = template_id.upper()
        schema = self.custom_templates.get(key) or TEMPLATE_SCHEMAS.get(key)
        if schema is None:
            raise KeyError(f"Unknown report template '{template_id}'.")

        lines: List[str] = [f"# {schema['title']}", ""]
        inst = context.get("institution_profile", {})
        if inst:
            lines.append(
                f"**Institution:** {inst.get('name', '')} | **Department:** {inst.get('department', '')} | "
                f"**Academic Year:** {inst.get('academic_year', '')} ({inst.get('semester', '')})"
            )
            lines.append("")

        included_data: Dict[str, Any] = {}
        for sec in schema["sections"]:
            data = context.get(sec, {})
            included_data[sec] = data
            lines.append(f"## {sec.replace('_', ' ').title()}")
            if isinstance(data, dict):
                for k, v in data.items():
                    if not isinstance(v, (list, dict)):
                        lines.append(f"- **{k.replace('_', ' ').title()}:** {v}")
                    else:
                        lines.append(f"- **{k.replace('_', ' ').title()}:** {len(v)} item(s)")
            elif isinstance(data, list):
                lines.append(f"- Total records: {len(data)}")
            else:
                lines.append(f"- {data}")
            lines.append("")

        return {
            "template_id": key,
            "title": schema["title"],
            "sections": schema["sections"],
            "data": included_data,
            "markdown": "\n".join(lines),
        }
