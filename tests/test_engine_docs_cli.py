"""Integration tests for AcademicSyncEngine, persistence, documentation bundle, and CLI."""

import json
import tempfile
import unittest
from pathlib import Path

from academicsync import AcademicSyncEngine, create_demo_workspace
from academicsync.cli import main as cli_main


class TestEngineDocsAndCLI(unittest.TestCase):
    def test_demo_workspace_roundtrip_and_docs(self) -> None:
        engine = create_demo_workspace()
        overview = engine.status_overview()
        self.assertEqual(overview["courses"], 2)
        self.assertEqual(overview["students"], 6)
        self.assertGreater(overview["activity_log_entries"], 0)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            ws_file = tmp / "workspace.json"
            engine.save(ws_file)
            loaded = AcademicSyncEngine.load(ws_file)
            self.assertEqual(loaded.status_overview()["courses"], 2)
            self.assertEqual(
                loaded.assessments.course_marksheet("CS301")["statistics"]["student_count"],
                6,
            )

            docs_dir = tmp / "docs"
            bundle = loaded.generate_documentation_bundle(docs_dir)
            generated_names = {Path(p).name for p in bundle["files"]}
            self.assertIn("academic_calendar.md", generated_names)
            self.assertIn("academic_calendar.html", generated_names)
            self.assertIn("academic_calendar.ics", generated_names)
            self.assertIn("faculty_workload_report.md", generated_names)
            self.assertIn("CS301_dossier.md", generated_names)
            self.assertIn("CS301_dossier.html", generated_names)
            self.assertIn("CS301_attendance.csv", generated_names)
            self.assertIn("CS301_assessments.csv", generated_names)
            self.assertIn("activity_log.md", generated_names)

            dossier_md = (docs_dir / "CS301_dossier.md").read_text(encoding="utf-8")
            self.assertIn("Database Management Systems", dossier_md)
            self.assertIn("CO–PO/PSO Articulation Matrix", dossier_md)
            self.assertIn("Internal Assessment Marksheet", dossier_md)

    def test_cli_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            ws_file = str(tmp / "cli_ws.json")
            docs_dir = str(tmp / "cli_docs")

            rc = cli_main(["--workspace", ws_file, "demo", "--docs-dir", docs_dir])
            self.assertEqual(rc, 0)
            self.assertTrue(Path(ws_file).exists())
            self.assertTrue((Path(docs_dir) / "CS301_dossier.html").exists())

            rc2 = cli_main(["--workspace", ws_file, "workload", "summary"])
            self.assertEqual(rc2, 0)

            rc3 = cli_main(["--workspace", ws_file, "outcomes", "attainment", "--course", "CS301"])
            self.assertEqual(rc3, 0)

            rc4 = cli_main(["--workspace", ws_file, "attendance", "summary", "--course", "CS301"])
            self.assertEqual(rc4, 0)

            # Error path returns non-zero cleanly
            rc_err = cli_main(["--workspace", str(tmp / "missing.json"), "status"])
            self.assertEqual(rc_err, 1)


if __name__ == "__main__":
    unittest.main()
