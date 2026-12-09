"""Course Outcome (CO), Program Outcome (PO/PSO) mapping, and OBE attainment."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .exceptions import ConflictError, NotFoundError, ValidationError
from .models import AssessmentComponent, AssessmentScore, BloomLevel, CourseOutcome, ProgramOutcome


DEFAULT_LEVEL_THRESHOLDS: Tuple[Tuple[float, int], ...] = (
    (70.0, 3),
    (60.0, 2),
    (50.0, 1),
)


class OutcomeMappingManager:
    """Manages COs, POs/PSOs, CO-PO correlation matrix, and OBE attainment calculations."""

    def __init__(self) -> None:
        self.course_outcomes: Dict[Tuple[str, str], CourseOutcome] = {}
        self.program_outcomes: Dict[str, ProgramOutcome] = {}
        # Mapping: (course_code, co_code) -> {po_code: correlation_level (0..3)}
        self.co_po_matrix: Dict[Tuple[str, str], Dict[str, int]] = {}
        # Optional indirect survey attainment (0..3 scale): (course_code, co_code) -> float
        self.indirect_co_attainment: Dict[Tuple[str, str], float] = {}
        # Historical CO attainment snapshots: course_code -> {academic_year: {co_code: level}}
        self.historical_attainment: Dict[str, Dict[str, Dict[str, float]]] = {}
        # Remedial actions for unmet CO targets: list of dicts
        self.remedial_actions: List[Dict[str, Any]] = []

    def add_course_outcome(
        self,
        course_code: str,
        co_code: str,
        description: str,
        bloom_level: BloomLevel | str = BloomLevel.UNDERSTAND,
        target_percentage: float = 60.0,
    ) -> CourseOutcome:
        key = (course_code, co_code)
        if key in self.course_outcomes:
            raise ConflictError(f"Course outcome '{co_code}' already exists for '{course_code}'.")
        if not (0 < target_percentage <= 100):
            raise ValidationError("target_percentage must be between 0 and 100.")
        bloom = bloom_level if isinstance(bloom_level, BloomLevel) else BloomLevel(bloom_level)
        co = CourseOutcome(
            course_code=course_code,
            co_code=co_code,
            description=description,
            bloom_level=bloom,
            target_percentage=float(target_percentage),
        )
        self.course_outcomes[key] = co
        return co

    def add_program_outcome(
        self,
        po_code: str,
        title: str,
        description: str,
        is_pso: bool = False,
    ) -> ProgramOutcome:
        if po_code in self.program_outcomes:
            raise ConflictError(f"Program outcome '{po_code}' already exists.")
        po = ProgramOutcome(po_code=po_code, title=title, description=description, is_pso=is_pso)
        self.program_outcomes[po_code] = po
        return po

    def set_co_po_mapping(
        self,
        course_code: str,
        co_code: str,
        po_code: str,
        correlation_level: int,
    ) -> None:
        """Set CO-PO/PSO correlation level (0=None, 1=Low, 2=Medium, 3=High)."""
        if (course_code, co_code) not in self.course_outcomes:
            raise NotFoundError(f"Course outcome '{co_code}' not found for '{course_code}'.")
        if po_code not in self.program_outcomes:
            raise NotFoundError(f"Program outcome '{po_code}' not found.")
        if correlation_level not in (0, 1, 2, 3):
            raise ValidationError("correlation_level must be 0, 1, 2, or 3.")
        row = self.co_po_matrix.setdefault((course_code, co_code), {})
        if correlation_level == 0:
            row.pop(po_code, None)
        else:
            row[po_code] = int(correlation_level)

    def set_bulk_co_po_mapping(
        self,
        course_code: str,
        mapping: Dict[str, Dict[str, int]],
    ) -> None:
        """Bulk set CO-PO matrix for a course: {co_code: {po_code: level}}."""
        for co_code, po_map in mapping.items():
            for po_code, level in po_map.items():
                self.set_co_po_mapping(course_code, co_code, po_code, level)

    def set_indirect_attainment(self, course_code: str, co_code: str, attainment_level: float) -> None:
        if (course_code, co_code) not in self.course_outcomes:
            raise NotFoundError(f"Course outcome '{co_code}' not found for '{course_code}'.")
        if not (0.0 <= attainment_level <= 3.0):
            raise ValidationError("Indirect attainment level must be between 0.0 and 3.0.")
        self.indirect_co_attainment[(course_code, co_code)] = float(attainment_level)

    def list_course_outcomes(self, course_code: str) -> List[CourseOutcome]:
        cos = [co for (cc, _), co in self.course_outcomes.items() if cc == course_code]
        cos.sort(key=lambda c: c.co_code)
        return cos

    def get_articulation_matrix(self, course_code: str) -> Dict[str, Any]:
        """Return the CO-PO/PSO articulation matrix and average correlations."""
        cos = self.list_course_outcomes(course_code)
        po_codes = sorted(self.program_outcomes.keys())
        rows: List[Dict[str, Any]] = []
        po_sums: Dict[str, int] = {po: 0 for po in po_codes}
        po_counts: Dict[str, int] = {po: 0 for po in po_codes}

        for co in cos:
            row_map = self.co_po_matrix.get((course_code, co.co_code), {})
            mappings = {po: row_map.get(po, 0) for po in po_codes}
            for po, val in mappings.items():
                if val > 0:
                    po_sums[po] += val
                    po_counts[po] += 1
            rows.append(
                {
                    "co_code": co.co_code,
                    "bloom_level": co.bloom_level.value,
                    "description": co.description,
                    "mappings": mappings,
                }
            )

        averages = {
            po: round(po_sums[po] / po_counts[po], 2) if po_counts[po] else 0.0
            for po in po_codes
        }
        return {
            "course_code": course_code,
            "po_codes": po_codes,
            "rows": rows,
            "average_correlation": averages,
        }

    def calculate_attainment(
        self,
        course_code: str,
        components: List[AssessmentComponent],
        scores: List[AssessmentScore],
        direct_weight: float = 0.8,
        indirect_weight: float = 0.2,
        level_thresholds: Tuple[Tuple[float, int], ...] = DEFAULT_LEVEL_THRESHOLDS,
    ) -> Dict[str, Any]:
        """Calculate direct, blended CO attainment, and PO/PSO attainment for a course."""
        if abs((direct_weight + indirect_weight) - 1.0) > 1e-6:
            raise ValidationError("direct_weight + indirect_weight must equal 1.0.")

        cos = self.list_course_outcomes(course_code)
        if not cos:
            raise NotFoundError(f"No course outcomes defined for '{course_code}'.")

        comp_map = {c.component_id: c for c in components if c.course_code == course_code}
        # Index scores: (component_id, student_id) -> AssessmentScore
        student_ids = sorted({s.student_id for s in scores if s.course_code == course_code})
        score_index: Dict[Tuple[str, str], AssessmentScore] = {
            (s.component_id, s.student_id): s for s in scores if s.course_code == course_code
        }

        co_results: List[Dict[str, Any]] = []
        co_level_map: Dict[str, float] = {}

        for co in cos:
            # Components contributing to this CO
            contributing = [
                c for c in comp_map.values() if c.co_weights.get(co.co_code, 0.0) > 0 and c.max_marks > 0
            ]
            if not contributing or not student_ids:
                direct_pct = 0.0
                direct_level = 0
                evaluated_students = 0
                achieved_students = 0
            else:
                evaluated_students = 0
                achieved_students = 0
                for sid in student_ids:
                    weighted_score = 0.0
                    total_co_weight = 0.0
                    for comp in contributing:
                        sc = score_index.get((comp.component_id, sid))
                        if sc is None:
                            continue
                        w = comp.co_weights[co.co_code]
                        pct = 0.0 if sc.is_absent else (sc.marks_obtained / comp.max_marks) * 100.0
                        weighted_score += pct * w
                        total_co_weight += w
                    if total_co_weight > 0:
                        evaluated_students += 1
                        student_co_pct = weighted_score / total_co_weight
                        if student_co_pct >= co.target_percentage:
                            achieved_students += 1
                direct_pct = round((achieved_students / evaluated_students) * 100.0, 2) if evaluated_students else 0.0
                direct_level = _score_to_level(direct_pct, level_thresholds)

            indirect = self.indirect_co_attainment.get((course_code, co.co_code))
            if indirect is not None:
                final_level = round(direct_level * direct_weight + indirect * indirect_weight, 2)
            else:
                final_level = float(direct_level)

            co_level_map[co.co_code] = final_level
            co_results.append(
                {
                    "co_code": co.co_code,
                    "bloom_level": co.bloom_level.value,
                    "target_percentage": co.target_percentage,
                    "evaluated_students": evaluated_students,
                    "students_above_target": achieved_students,
                    "direct_attainment_pct": direct_pct,
                    "direct_attainment_level": direct_level,
                    "indirect_attainment_level": indirect,
                    "final_attainment_level": final_level,
                }
            )

        # PO / PSO attainment = sum(CO_attainment * correlation) / sum(correlation)
        po_attainment: List[Dict[str, Any]] = []
        for po_code in sorted(self.program_outcomes.keys()):
            weighted_sum = 0.0
            corr_sum = 0
            mapped_cos: List[str] = []
            for co in cos:
                corr = self.co_po_matrix.get((course_code, co.co_code), {}).get(po_code, 0)
                if corr > 0:
                    weighted_sum += co_level_map[co.co_code] * corr
                    corr_sum += corr
                    mapped_cos.append(co.co_code)
            attained = round(weighted_sum / corr_sum, 2) if corr_sum > 0 else 0.0
            po_obj = self.program_outcomes[po_code]
            po_attainment.append(
                {
                    "po_code": po_code,
                    "title": po_obj.title,
                    "is_pso": po_obj.is_pso,
                    "mapped_cos": mapped_cos,
                    "attainment_level": attained,
                }
            )

        avg_co_attainment = round(sum(co_level_map.values()) / len(co_level_map), 2) if co_level_map else 0.0
        return {
            "course_code": course_code,
            "co_attainment": co_results,
            "average_co_attainment": avg_co_attainment,
            "po_attainment": po_attainment,
        }

    def record_yearly_attainment(
        self,
        course_code: str,
        academic_year: str,
        co_levels: Dict[str, float],
    ) -> None:
        """Store CO attainment levels for multi-academic-year trend comparison."""
        self.historical_attainment.setdefault(course_code, {})[academic_year] = {
            k: round(float(v), 2) for k, v in co_levels.items()
        }

    def compare_attainment_across_years(self, course_code: str) -> Dict[str, Any]:
        """Compare CO attainment across recorded academic years."""
        years_map = self.historical_attainment.get(course_code, {})
        ordered_years = sorted(years_map.keys())
        co_codes = sorted({co for y in ordered_years for co in years_map[y].keys()})
        trends: Dict[str, List[Dict[str, Any]]] = {}
        for co in co_codes:
            trends[co] = [
                {"academic_year": yr, "attainment_level": years_map[yr].get(co)}
                for yr in ordered_years
                if co in years_map[yr]
            ]
        return {
            "course_code": course_code,
            "academic_years": ordered_years,
            "yearly_co_levels": years_map,
            "co_trends": trends,
        }

    def add_remedial_action(
        self,
        course_code: str,
        co_code: str,
        action_plan: str,
        target_level: float = 2.0,
        status: str = "planned",
    ) -> Dict[str, Any]:
        entry = {
            "course_code": course_code,
            "co_code": co_code,
            "action_plan": action_plan,
            "target_level": float(target_level),
            "status": status,
        }
        self.remedial_actions.append(entry)
        return entry

    def to_dict(self) -> Dict[str, Any]:
        return {
            "course_outcomes": [co.to_dict() for co in self.course_outcomes.values()],
            "program_outcomes": {k: v.to_dict() for k, v in self.program_outcomes.items()},
            "co_po_matrix": [
                {"course_code": cc, "co_code": co, "mappings": dict(po_map)}
                for (cc, co), po_map in self.co_po_matrix.items()
            ],
            "indirect_co_attainment": [
                {"course_code": cc, "co_code": co, "level": lvl}
                for (cc, co), lvl in self.indirect_co_attainment.items()
            ],
            "historical_attainment": self.historical_attainment,
            "remedial_actions": list(self.remedial_actions),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OutcomeMappingManager":
        mgr = cls()
        for co_data in data.get("course_outcomes", []):
            co = CourseOutcome.from_dict(co_data)
            mgr.course_outcomes[(co.course_code, co.co_code)] = co
        for pid, pdata in data.get("program_outcomes", {}).items():
            mgr.program_outcomes[pid] = ProgramOutcome.from_dict(pdata)
        for row in data.get("co_po_matrix", []):
            mgr.co_po_matrix[(row["course_code"], row["co_code"])] = {
                k: int(v) for k, v in row.get("mappings", {}).items()
            }
        for item in data.get("indirect_co_attainment", []):
            mgr.indirect_co_attainment[(item["course_code"], item["co_code"])] = float(item["level"])
        mgr.historical_attainment = {
            cc: {yr: {co: float(v) for co, v in co_map.items()} for yr, co_map in yr_map.items()}
            for cc, yr_map in data.get("historical_attainment", {}).items()
        }
        mgr.remedial_actions = list(data.get("remedial_actions", []))
        return mgr


def _score_to_level(percentage: float, thresholds: Tuple[Tuple[float, int], ...]) -> int:
    for min_pct, level in sorted(thresholds, key=lambda x: x[0], reverse=True):
        if percentage >= min_pct:
            return level
    return 0
