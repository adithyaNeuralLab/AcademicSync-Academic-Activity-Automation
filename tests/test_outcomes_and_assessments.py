"""Tests for InternalAssessmentManager and OutcomeMappingManager."""

import unittest

from academicsync import (
    BloomLevel,
    InternalAssessmentManager,
    OutcomeMappingManager,
    ValidationError,
)


class TestOutcomesAndAssessments(unittest.TestCase):
    def test_best_of_group_and_marksheet_statistics(self) -> None:
        am = InternalAssessmentManager()
        am.add_component("CIA1", "CS201", "CIA 1", max_marks=25, weightage=20, co_weights={"CO1": 0.5, "CO2": 0.5})
        am.add_component("Q1", "CS201", "Quiz 1", max_marks=10, weightage=5, co_weights={"CO1": 1.0}, group="quizzes")
        am.add_component("Q2", "CS201", "Quiz 2", max_marks=10, weightage=5, co_weights={"CO2": 1.0}, group="quizzes")
        am.add_component("Q3", "CS201", "Quiz 3", max_marks=10, weightage=5, co_weights={"CO2": 1.0}, group="quizzes")
        am.set_group_best_n("CS201", "quizzes", best_n=2)

        am.bulk_record_scores("CS201", "CIA1", {"S1": 25, "S2": 15, "S3": 5})
        am.bulk_record_scores("CS201", "Q1", {"S1": 10, "S2": 8, "S3": 2})
        am.bulk_record_scores("CS201", "Q2", {"S1": 8, "S2": 6, "S3": 4})
        am.bulk_record_scores("CS201", "Q3", {"S1": 4, "S2": 9, "S3": None})  # S3 absent

        s1 = am.student_summary("CS201", "S1")
        # S1: CIA1=20 + Q1=5 + Q2=4 = 29 / 30 -> 96.67%
        self.assertEqual(s1["max_marks"], 30.0)
        self.assertEqual(s1["total_marks"], 29.0)
        self.assertEqual(s1["grade"], "O")
        self.assertTrue(s1["passed"])

        s2 = am.student_summary("CS201", "S2")
        # S2: CIA1=12 + Q3=4.5 + Q1=4 = 20.5 / 30 -> 68.33%
        self.assertEqual(s2["total_marks"], 20.5)
        self.assertEqual(s2["grade"], "B+")

        s3 = am.student_summary("CS201", "S3")
        self.assertFalse(s3["passed"])
        self.assertEqual(s3["grade"], "F")

        sheet = am.course_marksheet("CS201")
        self.assertEqual(sheet["statistics"]["pass_count"], 2)
        self.assertEqual(sheet["statistics"]["fail_count"], 1)
        self.assertIn("S1,25.0,10.0,8.0,4.0", am.export_csv("CS201"))

    def test_score_validation(self) -> None:
        am = InternalAssessmentManager()
        am.add_component("C1", "CS201", "Test", max_marks=20, weightage=20)
        with self.assertRaises(ValidationError):
            am.record_score("CS201", "C1", "S1", marks_obtained=25)

    def test_co_po_articulation_and_attainment(self) -> None:
        om = OutcomeMappingManager()
        om.add_program_outcome("PO1", "Engineering Knowledge", "Fundamentals")
        om.add_program_outcome("PO2", "Problem Analysis", "Analysis")
        om.add_course_outcome("CS201", "CO1", "Explain fundamentals", BloomLevel.UNDERSTAND, target_percentage=60.0)
        om.add_course_outcome("CS201", "CO2", "Analyze algorithms", BloomLevel.ANALYZE, target_percentage=60.0)
        om.set_bulk_co_po_mapping("CS201", {"CO1": {"PO1": 3, "PO2": 1}, "CO2": {"PO1": 2, "PO2": 3}})
        om.set_indirect_attainment("CS201", "CO1", 2.5)

        am = InternalAssessmentManager()
        am.add_component("T1", "CS201", "Test 1", max_marks=10, weightage=10, co_weights={"CO1": 1.0})
        am.add_component("T2", "CS201", "Test 2", max_marks=10, weightage=10, co_weights={"CO2": 1.0})
        # 4 of 5 pass CO1 (80% -> level 3); 2 of 5 pass CO2 (40% -> level 0)
        am.bulk_record_scores("CS201", "T1", {"S1": 8, "S2": 7, "S3": 6, "S4": 9, "S5": 3})
        am.bulk_record_scores("CS201", "T2", {"S1": 8, "S2": 7, "S3": 4, "S4": 5, "S5": 2})

        att = om.calculate_attainment(
            "CS201",
            components=am.list_components("CS201"),
            scores=am.list_scores("CS201"),
            direct_weight=0.8,
            indirect_weight=0.2,
        )
        co1 = next(c for c in att["co_attainment"] if c["co_code"] == "CO1")
        co2 = next(c for c in att["co_attainment"] if c["co_code"] == "CO2")
        self.assertEqual(co1["direct_attainment_level"], 3)
        self.assertEqual(co1["final_attainment_level"], 2.9)  # 3*0.8 + 2.5*0.2
        self.assertEqual(co2["direct_attainment_level"], 0)
        self.assertEqual(co2["final_attainment_level"], 0.0)

        po1 = next(p for p in att["po_attainment"] if p["po_code"] == "PO1")
        # PO1 = (2.9*3 + 0.0*2) / (3 + 2) = 1.74
        self.assertEqual(po1["attainment_level"], 1.74)


if __name__ == "__main__":
    unittest.main()
