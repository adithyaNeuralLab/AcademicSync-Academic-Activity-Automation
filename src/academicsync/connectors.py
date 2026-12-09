"""Calendar sync (Google/Outlook/ICS) and data import/export connectors (CSV/XLSX/Sheets/ERP/UCI)."""

from __future__ import annotations

import csv
import io
import json
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .models import CalendarEvent, parse_date


class ConnectorManager:
    """Integrates AcademicSync with Google Calendar, Outlook, ICS, CSV, Excel XLSX, Sheets, ERP, and UCI data."""

    def export_google_calendar_payload(
        self,
        events: Sequence[CalendarEvent],
        timezone: str = "Asia/Kolkata",
    ) -> List[Dict[str, Any]]:
        """Format events for the Google Calendar REST API events.insert batch."""
        payload: List[Dict[str, Any]] = []
        for ev in events:
            payload.append(
                {
                    "id": ev.event_id.lower().replace("-", ""),
                    "summary": ev.title,
                    "description": ev.description,
                    "start": {"date": ev.start_date.isoformat(), "timeZone": timezone},
                    "end": {"date": (ev.end_date + timedelta(days=1)).isoformat(), "timeZone": timezone},
                    "extendedProperties": {
                        "private": {
                            "academicsync_type": ev.event_type.value,
                            "course_code": ev.course_code or "",
                        }
                    },
                }
            )
        return payload

    def export_outlook_calendar_payload(
        self,
        events: Sequence[CalendarEvent],
        timezone: str = "India Standard Time",
    ) -> List[Dict[str, Any]]:
        """Format events for the Microsoft Graph /me/events API."""
        payload: List[Dict[str, Any]] = []
        for ev in events:
            payload.append(
                {
                    "subject": ev.title,
                    "body": {"contentType": "Text", "content": ev.description},
                    "isAllDay": True,
                    "start": {"dateTime": f"{ev.start_date.isoformat()}T00:00:00", "timeZone": timezone},
                    "end": {
                        "dateTime": f"{(ev.end_date + timedelta(days=1)).isoformat()}T00:00:00",
                        "timeZone": timezone,
                    },
                    "categories": [ev.event_type.value],
                }
            )
        return payload

    def export_timetable_ics(
        self,
        slots: Sequence[Dict[str, Any]],
        term_start: date | str,
        weeks: int = 15,
        calendar_name: str = "AcademicSync Timetable",
    ) -> str:
        """Export weekly timetable slots as recurring RFC 5545 VEVENTs with VALARM."""
        start_d = parse_date(term_start)
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//AcademicSync//Timetable//EN",
            f"X-WR-CALNAME:{calendar_name}",
        ]
        for sl in slots:
            days_ahead = (int(sl["weekday"]) - start_d.weekday()) % 7
            first_day = start_d + timedelta(days=days_ahead)
            st_hhmm = sl["start_time"].replace(":", "") + "00"
            et_hhmm = sl["end_time"].replace(":", "") + "00"
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{sl['slot_id']}@academicsync",
                    f"DTSTART:{first_day.strftime('%Y%m%d')}T{st_hhmm}",
                    f"DTEND:{first_day.strftime('%Y%m%d')}T{et_hhmm}",
                    f"RRULE:FREQ=WEEKLY;COUNT={int(weeks)}",
                    f"SUMMARY:{sl['course_code']} ({sl['session_type'].title()}) - Sec {sl['section']}",
                    f"LOCATION:{sl['room_id']}",
                    f"DESCRIPTION:Faculty {sl['faculty_id']}",
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    f"DESCRIPTION:Class {sl['course_code']} in {sl['room_id']}",
                    "TRIGGER:-PT15M",
                    "END:VALARM",
                    "END:VEVENT",
                ]
            )
        lines.append("END:VCALENDAR")
        return "\r\n".join(lines) + "\r\n"

    def write_xlsx(self, output_path: str | Path, sheet_name: str, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> Path:
        """Write a valid OpenXML .xlsx spreadsheet using Python stdlib zipfile (zero dependencies)."""
        import html

        def col_letter(idx: int) -> str:
            res = ""
            n = idx + 1
            while n > 0:
                n, rem = divmod(n - 1, 26)
                res = chr(65 + rem) + res
            return res

        all_rows = [list(headers), *[list(r) for r in rows]]
        row_xml: List[str] = []
        for r_idx, row in enumerate(all_rows, start=1):
            cells: List[str] = []
            for c_idx, val in enumerate(row):
                ref = f"{col_letter(c_idx)}{r_idx}"
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    cells.append(f'<c r="{ref}"><v>{val}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{html.escape(str(val))}</t></is></c>')
            row_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

        sheet_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(row_xml)}</sheetData></worksheet>'
        )
        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets><sheet name="{html.escape(sheet_name[:31])}" sheetId="1" r:id="rId1"/></sheets></workbook>'
        )
        wb_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>"
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            "</Types>"
        )
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("xl/workbook.xml", workbook_xml)
            zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
            zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
        return target

    def read_xlsx(self, xlsx_path: str | Path) -> List[Dict[str, str]]:
        """Read first worksheet of an .xlsx file into a list of dicts keyed by header row."""
        ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with zipfile.ZipFile(xlsx_path, "r") as zf:
            shared_strings: List[str] = []
            if "xl/sharedStrings.xml" in zf.namelist():
                ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in ss_root.findall("main:si", ns):
                    texts = [t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")]
                    shared_strings.append("".join(texts))

            sheet_xml = zf.read("xl/worksheets/sheet1.xml")
            root = ET.fromstring(sheet_xml)
            parsed_rows: List[List[str]] = []
            for row in root.findall(".//main:sheetData/main:row", ns):
                vals: List[str] = []
                for c in row.findall("main:c", ns):
                    ctype = c.attrib.get("t", "")
                    if ctype == "inlineStr":
                        t_el = c.find("main:is/main:t", ns)
                        vals.append(t_el.text or "" if t_el is not None else "")
                    elif ctype == "s":
                        v_el = c.find("main:v", ns)
                        idx = int(v_el.text) if v_el is not None and v_el.text else 0
                        vals.append(shared_strings[idx] if idx < len(shared_strings) else "")
                    else:
                        v_el = c.find("main:v", ns)
                        vals.append(v_el.text or "" if v_el is not None else "")
                parsed_rows.append(vals)

        if not parsed_rows:
            return []
        headers = parsed_rows[0]
        return [dict(zip(headers, r)) for r in parsed_rows[1:]]

    def parse_google_sheets_values(self, values: List[List[Any]]) -> List[Dict[str, Any]]:
        """Convert Google Sheets API `values` 2D array into row dicts."""
        if not values:
            return []
        headers = [str(h).strip() for h in values[0]]
        return [
            {headers[i]: (row[i] if i < len(row) else None) for i in range(len(headers))}
            for row in values[1:]
        ]

    def parse_erp_records(self, erp_payload: List[Dict[str, Any]], field_map: Dict[str, str]) -> List[Dict[str, Any]]:
        """Map external ERP JSON keys to AcademicSync canonical field names."""
        return [
            {canonical: row.get(external) for canonical, external in field_map.items()}
            for row in erp_payload
        ]

    def parse_uci_student_performance_csv(self, csv_text: str, total_classes: int = 90) -> List[Dict[str, Any]]:
        """Parse UCI Student Performance (; delimited) CSV into normalized AcademicSync student/assessment rows."""
        reader = csv.DictReader(io.StringIO(csv_text.strip()), delimiter=";")
        records: List[Dict[str, Any]] = []
        for idx, row in enumerate(reader, start=1):
            absences = int(row.get("absences", 0))
            attended = max(0, total_classes - absences)
            att_pct = round((attended / total_classes) * 100.0, 2) if total_classes else 0.0
            g1 = float(row.get("G1", 0))
            g2 = float(row.get("G2", 0))
            g3 = float(row.get("G3", 0))
            records.append(
                {
                    "student_id": f"UCI-{row.get('school', 'ST')}-{idx:04d}",
                    "school": row.get("school", ""),
                    "age": int(row.get("age", 18)),
                    "failures": int(row.get("failures", 0)),
                    "absences": absences,
                    "attendance_pct": att_pct,
                    "g1": g1,
                    "g2": g2,
                    "g3": g3,
                    "internal_pct": round(((g1 + g2) / 40.0) * 100.0, 2),
                    "final_pct": round((g3 / 20.0) * 100.0, 2),
                    "passed": g3 >= 10.0,
                }
            )
        return records

    def parse_university_results_csv(self, csv_text: str) -> List[Dict[str, Any]]:
        """Parse standard university result CSV (usn,student_name,course_code,semester,cie,see)."""
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        rows: List[Dict[str, Any]] = []
        for row in reader:
            rows.append(
                {
                    "usn": row["usn"].strip(),
                    "student_name": row.get("student_name", "").strip(),
                    "course_code": row["course_code"].strip(),
                    "semester": row.get("semester", "").strip(),
                    "cie": float(row["cie"]),
                    "see": float(row["see"]),
                }
            )
        return rows
