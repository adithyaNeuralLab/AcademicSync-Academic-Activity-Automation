"""Command-line interface for AcademicSync."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from .engine import AcademicSyncEngine, create_demo_workspace
from .exceptions import AcademicSyncError
from .models import EventType, InstitutionInfo
from .web_server import AcademicSyncBackend, create_server


DEFAULT_WORKSPACE = "academicsync.json"


def _load_engine(path: str) -> AcademicSyncEngine:
    p = Path(path)
    if not p.exists():
        raise AcademicSyncError(
            f"Workspace file '{p}' not found. Run 'academicsync init' or 'academicsync demo' first."
        )
    return AcademicSyncEngine.load(p)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="academicsync",
        description="AcademicSync – Academic Activity Automation CLI",
    )
    parser.add_argument(
        "--workspace",
        "-w",
        default=DEFAULT_WORKSPACE,
        help=f"Path to AcademicSync workspace JSON (default: {DEFAULT_WORKSPACE})",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Initialize a new empty AcademicSync workspace")
    p_init.add_argument("--institution", required=True, help="Institution name")
    p_init.add_argument("--department", required=True, help="Department name")
    p_init.add_argument("--year", default="2026-27", help="Academic year")
    p_init.add_argument("--semester", default="Fall 2026", help="Semester name")
    p_init.add_argument("--program", default="", help="Program name")

    # demo
    p_demo = sub.add_parser("demo", help="Create a pre-populated demo workspace and optionally generate docs")
    p_demo.add_argument("--docs-dir", default=None, help="Optional directory to write generated documentation bundle")

    # status
    sub.add_parser("status", help="Show workspace overview")

    # calendar
    p_cal = sub.add_parser("calendar", help="Manage academic terms and calendar events")
    cal_sub = p_cal.add_subparsers(dest="cal_cmd", required=True)

    p_term = cal_sub.add_parser("add-term", help="Add an academic term")
    p_term.add_argument("--term-id", required=True)
    p_term.add_argument("--name", required=True)
    p_term.add_argument("--start", required=True, help="YYYY-MM-DD")
    p_term.add_argument("--end", required=True, help="YYYY-MM-DD")

    p_ev = cal_sub.add_parser("add-event", help="Add a calendar event or holiday")
    p_ev.add_argument("--event-id", required=True)
    p_ev.add_argument("--title", required=True)
    p_ev.add_argument("--start", required=True)
    p_ev.add_argument("--end", default=None)
    p_ev.add_argument("--type", default="other", choices=[e.value for e in EventType])
    p_ev.add_argument("--course", default=None)

    p_cal_sum = cal_sub.add_parser("summary", help="Print term calendar summary")
    p_cal_sum.add_argument("--term-id", required=True)

    # lesson-plan
    p_lp = sub.add_parser("lesson-plan", help="Inspect or sync course lesson plans")
    lp_sub = p_lp.add_subparsers(dest="lp_cmd", required=True)
    p_lp_prog = lp_sub.add_parser("progress", help="Show lesson-plan progress for a course")
    p_lp_prog.add_argument("--course", required=True)
    p_lp_sync = lp_sub.add_parser("sync", help="Auto-schedule pending topics onto calendar")
    p_lp_sync.add_argument("--course", required=True)
    p_lp_sync.add_argument("--term-id", required=True)
    p_lp_sync.add_argument("--weekdays", default="0,2,4", help="Comma-separated weekday indices (0=Mon..6=Sun)")

    # outcomes
    p_out = sub.add_parser("outcomes", help="Compute CO-PO attainment")
    out_sub = p_out.add_subparsers(dest="out_cmd", required=True)
    p_out_calc = out_sub.add_parser("attainment", help="Calculate CO and PO/PSO attainment for a course")
    p_out_calc.add_argument("--course", required=True)

    # attendance
    p_att = sub.add_parser("attendance", help="Attendance summaries and CSV export")
    att_sub = p_att.add_subparsers(dest="att_cmd", required=True)
    p_att_sum = att_sub.add_parser("summary", help="Show attendance summary for a course")
    p_att_sum.add_argument("--course", required=True)

    # assessment
    p_asmt = sub.add_parser("assessment", help="Internal assessment marksheet")
    asmt_sub = p_asmt.add_subparsers(dest="asmt_cmd", required=True)
    p_asmt_mk = asmt_sub.add_parser("marksheet", help="Show internal assessment marksheet for a course")
    p_asmt_mk.add_argument("--course", required=True)

    # workload
    p_wk = sub.add_parser("workload", help="Faculty workload reports")
    wk_sub = p_wk.add_subparsers(dest="wk_cmd", required=True)
    p_wk_sum = wk_sub.add_parser("summary", help="Show department faculty workload summary")
    p_wk_sum.add_argument("--semester", default=None)
    p_wk_sum.add_argument("--department", default=None)

    # docs
    p_docs = sub.add_parser("docs", help="Generate academic documentation bundle")
    p_docs.add_argument("--output-dir", "-o", required=True, help="Output directory for generated reports")
    p_docs.add_argument("--term-id", default=None)
    p_docs.add_argument("--formats", default="md,html,csv,ics", help="Comma-separated formats: md,html,csv,ics")

    # compliance
    sub.add_parser("compliance", help="Run academic compliance monitoring audit")

    # accreditation
    p_acc = sub.add_parser("accreditation", help="Show NBA or NAAC readiness report")
    p_acc.add_argument("--framework", default="NBA", choices=["NBA", "NAAC"])

    # report
    p_rep = sub.add_parser("report", help="Generate official AICTE/NBA/NAAC/VTU/IQAC/Audit report")
    p_rep.add_argument("--template", required=True)

    # newsletter
    p_news = sub.add_parser("newsletter", help="Generate semester department newsletter (MD/HTML/PDF/DOCX)")
    p_news.add_argument("--output-dir", "-o", required=True)
    p_news.add_argument("--formats", default="md,html,pdf,docx")

    # serve
    p_srv = sub.add_parser("serve", help="Launch AcademicSync Python REST API & React web dashboard")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8000)
    p_srv.add_argument("--db", default="academicsync.db", help="SQLite database path")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    ws_path = args.workspace

    try:
        if args.command == "init":
            engine = AcademicSyncEngine(
                InstitutionInfo(
                    name=args.institution,
                    department=args.department,
                    academic_year=args.year,
                    semester=args.semester,
                    program=args.program,
                )
            )
            engine.save(ws_path)
            print(json.dumps({"status": "initialized", "workspace": ws_path}, indent=2))
            return 0

        if args.command == "demo":
            engine = create_demo_workspace()
            engine.save(ws_path)
            result = {"status": "demo_created", "workspace": ws_path, "overview": engine.status_overview()}
            if args.docs_dir:
                result["documentation"] = engine.generate_documentation_bundle(args.docs_dir)
                engine.save(ws_path)
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "serve":
            eng = AcademicSyncEngine.load(ws_path) if Path(ws_path).exists() else None
            backend = AcademicSyncBackend(db_path=args.db, engine=eng)
            server = create_server(host=args.host, port=args.port, backend=backend)
            print(f"AcademicSync dashboard & API serving at http://{args.host}:{args.port}")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                server.server_close()
            return 0

        engine = _load_engine(ws_path)

        if args.command == "status":
            print(json.dumps(engine.status_overview(), indent=2))
        elif args.command == "calendar":
            if args.cal_cmd == "add-term":
                term = engine.calendar.add_term(args.term_id, args.name, args.start, args.end)
                engine.save(ws_path)
                print(json.dumps(term.to_dict(), indent=2))
            elif args.cal_cmd == "add-event":
                ev = engine.calendar.add_event(
                    args.event_id, args.title, args.start, args.end, event_type=args.type, course_code=args.course
                )
                engine.save(ws_path)
                print(json.dumps(ev.to_dict(), indent=2))
            elif args.cal_cmd == "summary":
                print(json.dumps(engine.calendar.summary(args.term_id), indent=2))
        elif args.command == "lesson-plan":
            if args.lp_cmd == "progress":
                print(json.dumps(engine.lesson_plans.course_progress(args.course), indent=2))
            elif args.lp_cmd == "sync":
                slots = [int(x.strip()) for x in args.weekdays.split(",") if x.strip()]
                updated = engine.sync_lesson_plan_to_calendar(args.course, args.term_id, slots)
                engine.save(ws_path)
                print(json.dumps({"scheduled_topics": len(updated)}, indent=2))
        elif args.command == "outcomes":
            if args.out_cmd == "attainment":
                res = engine.calculate_course_attainment(args.course)
                engine.save(ws_path)
                print(json.dumps(res, indent=2))
        elif args.command == "attendance":
            if args.att_cmd == "summary":
                print(json.dumps(engine.attendance.course_summary(args.course), indent=2))
        elif args.command == "assessment":
            if args.asmt_cmd == "marksheet":
                print(json.dumps(engine.assessments.course_marksheet(args.course), indent=2))
        elif args.command == "workload":
            if args.wk_cmd == "summary":
                print(
                    json.dumps(
                        engine.workload.department_summary(semester=args.semester, department=args.department),
                        indent=2,
                    )
                )
        elif args.command == "docs":
            fmts = tuple(f.strip() for f in args.formats.split(",") if f.strip())
            res = engine.generate_documentation_bundle(args.output_dir, term_id=args.term_id, formats=fmts)
            engine.save(ws_path)
            print(json.dumps(res, indent=2))
        elif args.command == "compliance":
            print(json.dumps(engine.run_compliance_audit(), indent=2))
        elif args.command == "accreditation":
            print(json.dumps(engine.accreditation.readiness_report(args.framework), indent=2))
        elif args.command == "report":
            print(json.dumps(engine.generate_official_report(args.template), indent=2))
        elif args.command == "newsletter":
            fmts = tuple(f.strip() for f in args.formats.split(",") if f.strip())
            files = engine.generate_newsletter_bundle(args.output_dir, formats=fmts)
            print(json.dumps({"files": files}, indent=2))

        return 0
    except AcademicSyncError as exc:
        print(json.dumps({"error": str(exc)}, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
