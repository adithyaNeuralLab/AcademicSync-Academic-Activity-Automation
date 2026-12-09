# AcademicSync – Academic Activity Automation

`AcademicSync` is a zero-dependency Python package and CLI that automates core academic administration and outcome-based education (OBE) workflows:

- **Academic Calendars**: Term setup, working weekdays, holidays, exam windows, automated class schedule generation, and `.ics` / `.csv` exports.
- **Lesson-Plan Tracking**: Unit & topic planning, calendar auto-scheduling, delivery logging, completion & hours variance analytics, and delay detection.
- **Course Outcome Mapping (OBE)**: Course Outcomes (COs), Program Outcomes / Program Specific Outcomes (POs/PSOs), Bloom's taxonomy levels, CO–PO/PSO articulation matrix (0–3 scale), and direct + indirect CO & PO attainment computation.
- **Attendance Summaries**: Session-wise attendance tracking (`present`, `absent`, `late`, `excused`), hour-weighted attendance percentages, shortage/condonation/warning alerts, classes-needed calculation, and CSV import/export.
- **Internal Assessment Records**: Configurable assessment components with CO weights, best-N group rules (e.g., best 2 of 3 quizzes), student scoring, grades, class statistics, and CSV marksheets.
- **Faculty Workload Reports**: Teaching L-T-P + lab batch calculations, non-teaching academic duties, norm compliance (`optimal`, `overloaded`, `underloaded`), and department-wide summaries.
- **Academic Activity Documentation**: Audit-ready Markdown, styled print-ready HTML, CSV, and iCalendar (`.ics`) dossiers plus an institutional activity log.

## Installation

```bash
pip install -e . --no-build-isolation
```

## Quick Start (Python API)

```python
from academicsync import create_demo_workspace

engine = create_demo_workspace()
print(engine.status_overview())

# Generate complete documentation bundle (Markdown, HTML, CSV, ICS)
bundle = engine.generate_documentation_bundle("./academic_docs")
print(bundle["files"])
```

## Quick Start (CLI)

```bash
# Generate a demo workspace and export full documentation
academicsync demo --docs-dir ./academic_docs

# Inspect department faculty workload
academicsync workload summary

# Compute CO/PO attainment for CS301
academicsync outcomes attainment --course CS301

# Check attendance summary and shortage alerts
academicsync attendance summary --course CS301

# View internal assessment marksheet
academicsync assessment marksheet --course CS301
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```
