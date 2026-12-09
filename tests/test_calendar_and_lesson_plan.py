"""Tests for AcademicCalendarManager and LessonPlanManager."""

import unittest

from academicsync import (
    AcademicCalendarManager,
    ConflictError,
    EventType,
    LessonPlanManager,
    LessonStatus,
    ValidationError,
)


class TestCalendarAndLessonPlan(unittest.TestCase):
    def setUp(self) -> None:
        self.cal = AcademicCalendarManager()
        # Mon 2026-08-03 to Fri 2026-08-14 (10 weekdays)
        self.cal.add_term("T1", "Term 1", "2026-08-03", "2026-08-14", working_weekdays=[0, 1, 2, 3, 4])
        # Wed 2026-08-05 holiday, Mon 2026-08-10..Tue 2026-08-11 exam
        self.cal.add_holiday("H1", "Midweek Holiday", "2026-08-05")
        self.cal.add_event("E1", "Midterm", "2026-08-10", "2026-08-11", event_type=EventType.EXAM)

    def test_working_days_and_schedule_generation(self) -> None:
        days = self.cal.get_working_days("T1", include_exams_as_blocked=True)
        iso_days = [d.isoformat() for d in days]
        self.assertEqual(len(iso_days), 7)
        self.assertNotIn("2026-08-05", iso_days)
        self.assertNotIn("2026-08-10", iso_days)
        self.assertNotIn("2026-08-11", iso_days)

        sched = self.cal.generate_class_schedule("T1", weekday_slots={0: 1.5, 2: 1.5, 4: 1.0})
        sched_dates = [s["date"].isoformat() for s in sched]
        self.assertEqual(
            sched_dates,
            ["2026-08-03", "2026-08-07", "2026-08-12", "2026-08-14"],
        )
        self.assertEqual(sched[0]["hours"], 1.5)
        self.assertEqual(sched[1]["hours"], 1.0)

    def test_ics_and_csv_export(self) -> None:
        ics = self.cal.export_ics()
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("SUMMARY:Midweek Holiday", ics)
        self.assertIn("END:VCALENDAR", ics)

        csv_out = self.cal.export_csv()
        self.assertIn("H1,Midweek Holiday,2026-08-05,2026-08-05,holiday", csv_out)

    def test_validation_and_conflicts(self) -> None:
        with self.assertRaises(ConflictError):
            self.cal.add_term("T1", "Duplicate", "2026-08-03", "2026-08-14")
        with self.assertRaises(ValidationError):
            self.cal.add_term("T2", "Bad Dates", "2026-08-20", "2026-08-10")

    def test_lesson_plan_sync_delivery_and_delays(self) -> None:
        lp = LessonPlanManager()
        lp.add_topic("TP1", "CS101", 1, "Unit 1", "Intro", "2026-08-03", 1.5, ["CO1"])
        lp.add_topic("TP2", "CS101", 1, "Unit 1", "Stacks", "2026-08-04", 1.5, ["CO1"])
        lp.add_topic("TP3", "CS101", 2, "Unit 2", "Queues", "2026-08-05", 1.0, ["CO2"])

        lp.auto_schedule_topics("CS101", self.cal, "T1", weekday_slots=[0, 2, 4])
        self.assertEqual(lp.get_topic("TP1").planned_date.isoformat(), "2026-08-03")
        self.assertEqual(lp.get_topic("TP2").planned_date.isoformat(), "2026-08-07")
        self.assertEqual(lp.get_topic("TP3").planned_date.isoformat(), "2026-08-12")

        # Deliver TP1 on time, TP2 late
        lp.record_delivery("TP1", "2026-08-03", actual_hours=1.5)
        lp.record_delivery("TP2", "2026-08-08", actual_hours=2.0)

        progress = lp.course_progress("CS101", as_of="2026-08-14")
        self.assertEqual(progress["completed_topics"], 2)
        self.assertEqual(progress["pending_topics"], 1)
        self.assertEqual(progress["completion_percentage"], 66.67)
        self.assertEqual(progress["hours_variance"], -0.5)
        # TP2 delivered late + TP3 overdue as of 2026-08-14
        self.assertEqual(progress["delayed_count"], 2)

        delays = lp.detect_delays("CS101", as_of="2026-08-14", mark_delayed=True)
        self.assertEqual(len(delays), 2)
        self.assertEqual(lp.get_topic("TP3").status, LessonStatus.DELAYED)


if __name__ == "__main__":
    unittest.main()
