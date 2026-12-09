"""Tests for AttendanceManager and WorkloadManager."""

import unittest

from academicsync import AttendanceManager, AttendanceStatus, WorkloadManager


class TestAttendanceAndWorkload(unittest.TestCase):
    def test_attendance_summary_alerts_and_csv_roundtrip(self) -> None:
        att = AttendanceManager()
        att.record_session("S1", "CS101", "2026-08-03", {"A": "present", "B": "absent", "C": "late"}, hours=2.0)
        att.record_session("S2", "CS101", "2026-08-05", {"A": "present", "B": "absent", "C": "excused"}, hours=2.0)
        att.record_session("S3", "CS101", "2026-08-07", {"A": "absent", "B": "present", "C": "present"}, hours=1.0)

        # Student A: 4/5 hours = 80% -> warning (<85%)
        sum_a = att.student_summary("CS101", "A")
        self.assertEqual(sum_a["attendance_pct"], 80.0)
        self.assertEqual(sum_a["standing"], "warning")

        # Student B: 1/5 hours = 20% -> detained_shortage (<65%)
        sum_b = att.student_summary("CS101", "B")
        self.assertEqual(sum_b["attendance_pct"], 20.0)
        self.assertEqual(sum_b["standing"], "detained_shortage")
        self.assertGreater(sum_b["classes_needed_for_threshold"], 0)

        # Student C: late + excused + present = 100% -> eligible
        sum_c = att.student_summary("CS101", "C")
        self.assertEqual(sum_c["attendance_pct"], 100.0)
        self.assertEqual(sum_c["standing"], "eligible")

        course_sum = att.course_summary("CS101")
        self.assertEqual(course_sum["shortage_count"], 1)
        self.assertEqual(course_sum["total_hours"], 5.0)

        csv_in = "session_id,session_date,student_id,status,topic,hours\nS4,2026-08-10,A,present,Trees,1.0\n"
        imported = att.import_sessions_csv("CS101", csv_in)
        self.assertEqual(len(imported), 1)
        self.assertEqual(att.sessions["S4"].records["A"], AttendanceStatus.PRESENT)

    def test_faculty_workload_and_department_summary(self) -> None:
        wk = WorkloadManager()
        wk.add_faculty("F1", "Dr. A", "Professor", "CSE", max_weekly_hours=12, min_weekly_hours=6)
        wk.add_faculty("F2", "Prof. B", "Assistant Professor", "CSE", max_weekly_hours=18, min_weekly_hours=10)
        wk.add_faculty("F3", "Prof. C", "Assistant Professor", "CSE", max_weekly_hours=18, min_weekly_hours=10)

        wk.assign_teaching("A1", "F1", "CS101", "Fall", lecture_hours=3, tutorial_hours=1, practical_hours=2, lab_batches=2)
        # F1 teaching = 3 + 1 + 2*2 = 8; duty = 6 -> total = 14 (>12 overloaded)
        wk.assign_duty("D1", "F1", "Dean R&D", "Admin", 6.0, "Fall")

        # F2 teaching = 12 (optimal)
        wk.assign_teaching("A2", "F2", "CS102", "Fall", lecture_hours=12)
        # F3 teaching = 4 (underloaded)
        wk.assign_teaching("A3", "F3", "CS103", "Fall", lecture_hours=4)

        f1 = wk.faculty_workload("F1", semester="Fall", weeks_in_semester=15)
        self.assertEqual(f1["teaching_weekly_hours"], 8.0)
        self.assertEqual(f1["total_weekly_hours"], 14.0)
        self.assertEqual(f1["total_semester_hours"], 210.0)
        self.assertEqual(f1["status"], "overloaded")
        self.assertEqual(f1["norm_variance_hours"], 2.0)

        dept = wk.department_summary(semester="Fall", department="CSE")
        self.assertEqual(dept["faculty_count"], 3)
        self.assertEqual(dept["overloaded_count"], 1)
        self.assertEqual(dept["underloaded_count"], 1)
        self.assertEqual(dept["optimal_count"], 1)


if __name__ == "__main__":
    unittest.main()
