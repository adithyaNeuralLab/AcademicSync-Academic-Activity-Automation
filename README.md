# AcademicSync – Academic Activity Automation

**AcademicSync** (`academicsync`) is a comprehensive, lightweight Python package, CLI, and React + Python/SQLite web platform that automates institutional academic administration, Outcome-Based Education (OBE), compliance monitoring, and accreditation workflows while retaining a **zero-dependency Python core engine**.

## Key Capabilities

- **Academic Calendars & Sync**: Semester windows, holidays, exam dates, instructional day calculation, automated schedule generation, and synchronization with Google Calendar, Outlook (Graph API payloads), and RFC 5545 `.ics` (`RRULE` + `VALARM`).
- **Automated Timetable & Faculty Leave Substitution**: Conflict-free weekly timetable optimization across rooms, labs, sections, and faculty availability; leave requests automatically identify qualified free replacement faculty and update effective daily schedules.
- **Lesson-Plan Tracking & Auto-Generation**: Distributes syllabus topics across available teaching hours while skipping holidays, exams, events, and leave dates; tracks delivery progress, hours variance, and overdue topics.
- **Student Information Management (SIM)**: Profiles, USN/registration lookup, batch & admission tracking, course registrations, semester progression (promote/detain/graduate), and academic history.
- **Student Performance & Predictive Analytics**: Semester SGPA, cumulative CGPA, backlog tracking, multi-semester trends, and predictive risk scoring for attendance shortages, potential backlogs, syllabus delays, and workload imbalances.
- **OBE Course Outcome Mapping & Attainment**: CO–PO/PSO articulation matrices (0–3), Bloom's taxonomy levels (`K1`–`K6`), configurable direct (CIE + SEE) & indirect attainment weightages, remedial-action tracking, and multi-year CO attainment comparison.
- **OBE Question Paper & Examination Management**: Question bank with CO/BTL/difficulty tagging, blueprint-based paper assembly, CO coverage analysis, exam scheduling, evaluation tracking, policy-driven result processing (including VTU Three-Gate rules), and revaluation logs.
- **NBA & NAAC Accreditation Management**: Criteria-wise metrics (`QnM`/`QlM`) for NBA SAR (Criteria 1–10) & NAAC SSR (Criteria 1–7, 1000 marks), SFR & PhD indicators, evidence linking, and readiness scoring.
- **Faculty Portfolio, Research & Mentoring**: Faculty qualifications, FDPs, NPTEL certifications, consultancy, publications (DOI, SCI/Scopus/UGC-CARE, h-index, i10-index), funded projects, patents, mentor-mentee logs, learning difficulties, parent contacts, and follow-ups.
- **Institutional Events, Placements & Coursework**: Workshops, hackathons, industrial visits, automated HTML/Markdown certificates; placement drives, eligibility filtering, interview stages, internships, CTC statistics; assignment/lab/project rubrics with plagiarism flagging.
- **Department Newsletter Automation**: Aggregates publications, FDPs, NPTEL certifications, placements, internships, events, and projects into semester newsletters in **Markdown**, **HTML**, **PDF**, and **DOCX**.
- **Academic Compliance, DMS, Meetings & Notifications**: Automated compliance audits across all modules, version-controlled DMS with SHA-256 digital signatures & expiry alerts, meeting agendas/MoM/action items, and Email / WhatsApp-compatible / Calendar reminders.
- **AI Academic Assistance & Official Report Templates**: Circular summarization, metadata extraction, draft lesson-plan generation, CO–PO & Bloom recommendations, assessment gap checks, and faculty-approved drafts; official templates for **AICTE**, **NBA**, **NAAC**, **VTU**, **IQAC**, **Departmental Audit**, **Academic Audit**, and **Institutional Review**.
- **Multi-Institution Governance, RBAC & Connectors**: Institution/department/programme hierarchy, 8 RBAC roles (`Administrator`, `Principal`, `HOD`, `Faculty`, `Class Coordinator`, `Mentor`, `Examination Coordinator`, `Accreditation Coordinator`), PII masking, encrypted HMAC backups, SQLite persistence, and CSV / `.xlsx` / Google Sheets / ERP / UCI / university result connectors.
- **Modern React + Python/SQLite Web Dashboard**: Real-time event polling, attendance heatmaps, syllabus completion charts, CO–PO matrices, workload distribution, timetable view, collaborative DMS approvals, and interactive AI tools.

## Installation

```bash
pip install -e . --no-build-isolation --no-deps
```

## Quick Start (Python API)

```python
from academicsync import create_demo_workspace

engine = create_demo_workspace()
print(engine.status_overview())

# Compliance audit & NBA/NAAC readiness
print(engine.run_compliance_audit())
print(engine.accreditation.readiness_report("NBA"))

# Generate course dossiers, calendar (.ics), CSVs, and semester newsletter (PDF/DOCX/HTML/MD)
engine.generate_documentation_bundle("./academic_docs")
engine.generate_newsletter_bundle("./academic_docs/newsletter")
```

## Quick Start (CLI & Web Dashboard)

```bash
# Create a demo workspace and export documentation bundle
academicsync demo --docs-dir ./academic_docs

# Launch the React + Python/SQLite dashboard at http://127.0.0.1:8000
academicsync serve --port 8000

# Run compliance, accreditation, and official reports from CLI
academicsync compliance
academicsync accreditation --framework NBA
academicsync report --template VTU
academicsync newsletter -o ./newsletter_out
```

To rebuild the React frontend in `web/`:

```bash
cd web
npm install
npm run build
```

## Open-Source Data Validation

AcademicSync is verified against:
- **UCI Machine Learning Repository – Student Performance Dataset** (`examples/data/student-mat.csv`, 395 students; `examples/data/student-por.csv`, 649 students): validates mark aggregation, CO attainment calculation, and predictive at-risk identification.
- **Published VTU Academic Calendar (2025–26) & 2022 Regulation Rules**: validates instructional-day computation, 85% attendance eligibility checks, and Three-Gate passing evaluation (CIE >= 40%, SEE >= 35%, Aggregate >= 40%).

## Running Tests

```bash
python -m unittest discover -s tests -v
```
