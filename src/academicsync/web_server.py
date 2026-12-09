"""Zero-dependency Python HTTP + SQLite backend server for the AcademicSync React dashboard."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from .engine import AcademicSyncEngine, create_demo_workspace
from .exceptions import AcademicSyncError
from .storage import SQLiteStore


def _default_static_dir() -> Path:
    pkg_static = Path(__file__).resolve().parent / "static"
    if pkg_static.exists() and (pkg_static / "index.html").exists():
        return pkg_static
    return Path(__file__).resolve().parents[2] / "web" / "dist"


class AcademicSyncBackend:
    """Thread-safe application state and API router backed by SQLiteStore and AcademicSyncEngine."""

    def __init__(
        self,
        db_path: str | Path = "academicsync.db",
        workspace_id: str = "default",
        engine: Optional[AcademicSyncEngine] = None,
        static_dir: Optional[Path] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.workspace_id = workspace_id
        self.store = SQLiteStore(self.db_path)
        self.static_dir = static_dir or _default_static_dir()
        if engine is not None:
            self.engine = engine
            self.persist("Initial workspace")
        else:
            loaded = self.store.load_workspace(workspace_id)
            if loaded is not None:
                self.engine = AcademicSyncEngine.from_dict(loaded)
            else:
                self.engine = create_demo_workspace()
                self.persist("Auto-initialized demo workspace")

    def persist(self, event_title: Optional[str] = None, actor: str = "system") -> None:
        self.store.save_workspace(self.workspace_id, self.engine.to_dict())
        if event_title:
            self.store.push_event(
                self.workspace_id,
                category="workspace",
                title=event_title,
                details=f"Saved workspace '{self.workspace_id}'",
                actor=actor,
            )

    def handle_api(
        self,
        method: str,
        path: str,
        query: Optional[Dict[str, list[str]]] = None,
        body: Optional[Dict[str, Any]] = None,
        actor: str = "faculty",
    ) -> Tuple[int, Dict[str, Any]]:
        """Dispatch an API request and return (status_code, json_payload)."""
        qs = query or {}
        payload = body or {}
        try:
            if method == "GET":
                if path == "/api/health":
                    return 200, {"status": "ok", "workspace_id": self.workspace_id}
                if path == "/api/dashboard":
                    return 200, self.engine.dashboard_snapshot()
                if path == "/api/compliance":
                    return 200, self.engine.run_compliance_audit()
                if path == "/api/events/stream":
                    since = int(qs.get("since", ["0"])[0])
                    return 200, {"events": self.store.fetch_events(self.workspace_id, since_seq=since)}
                if path == "/api/snapshots":
                    return 200, {"snapshots": self.store.list_snapshots(self.workspace_id)}
                if path.startswith("/api/reports/"):
                    tmpl = path.split("/api/reports/", 1)[1].strip("/")
                    return 200, self.engine.generate_official_report(tmpl)
                if path == "/api/courses":
                    return 200, {"courses": [c.to_dict() for c in self.engine.courses.values()]}
                if path == "/api/students":
                    return 200, self.engine.sim.batch_summary()
                if path == "/api/timetable":
                    return 200, self.engine.timetable.to_dict()
                if path == "/api/dms":
                    return 200, {"documents": [d.to_dict() for d in self.engine.dms.documents.values()]}
                if path == "/api/notifications":
                    return 200, self.engine.notifications.to_dict()
                return 404, {"error": f"Unknown endpoint '{path}'"}

            if method == "POST":
                if path == "/api/dms/approve":
                    doc_id = payload["doc_id"]
                    approve = bool(payload.get("approve", True))
                    doc = self.engine.dms.approve_and_sign(doc_id, approver_id=actor, approve=approve)
                    self.engine.log_activity(
                        "documentation",
                        f"DMS document {doc.approval_status}",
                        f"{doc_id} reviewed by {actor}",
                        actor=actor,
                    )
                    self.persist(f"Document {doc_id} {doc.approval_status}", actor=actor)
                    return 200, doc.to_dict()
                if path == "/api/compliance/notify":
                    report = self.engine.run_compliance_audit(dispatch_notifications=True)
                    self.persist("Compliance notifications dispatched", actor=actor)
                    return 200, {"dispatched": len(self.engine.notifications.outbox), "compliance": report}
                if path == "/api/ai/analyze":
                    text = payload.get("text", "")
                    mode = payload.get("mode", "circular")
                    if mode == "bloom":
                        return 200, self.engine.ai.recommend_bloom_level(text)
                    if mode == "lesson_plan":
                        cc = payload.get("course_code", "CS301")
                        return 200, {"topics": self.engine.ai.generate_draft_lesson_plan(cc, text)}
                    return 200, self.engine.ai.summarize_circular(text)
                if path == "/api/snapshots":
                    label = payload.get("label", "Manual snapshot")
                    self.store.save_workspace(self.workspace_id, self.engine.to_dict(), snapshot_label=label)
                    return 200, {"status": "snapshot_saved", "label": label}
                if path == "/api/policy/activate":
                    pol = self.engine.policies.set_active_policy(payload["policy_id"])
                    self.persist(f"Policy switched to {pol.policy_id}", actor=actor)
                    return 200, pol.to_dict()
                return 404, {"error": f"Unknown endpoint '{path}'"}

            return 405, {"error": f"Unsupported method '{method}'"}
        except (AcademicSyncError, KeyError, ValueError) as exc:
            return HTTPStatus.BAD_REQUEST, {"error": str(exc)}


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    backend: Optional[AcademicSyncBackend] = None,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer serving the AcademicSync REST API and React SPA."""
    app = backend or AcademicSyncBackend()

    class RequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, payload: Any, status: int = 200) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-User-Id")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            return json.loads(raw) if raw.strip() else {}

        def do_OPTIONS(self) -> None:
            self._send_json({"ok": True}, status=200)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/"):
                status, data = app.handle_api("GET", parsed.path, query=parse_qs(parsed.query))
                self._send_json(data, status=status)
            else:
                self._serve_static(parsed.path)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            body = self._read_json()
            actor = self.headers.get("X-User-Id") or body.get("actor", "faculty")
            status, data = app.handle_api("POST", parsed.path, body=body, actor=actor)
            self._send_json(data, status=status)

        def _serve_static(self, req_path: str) -> None:
            static_root = app.static_dir
            if not static_root.exists():
                self._send_json(
                    {
                        "message": "AcademicSync API is running. Build the React frontend in web/ to serve the UI.",
                        "api_endpoints": ["/api/health", "/api/dashboard", "/api/compliance", "/api/reports/NBA"],
                    }
                )
                return
            rel = req_path.lstrip("/") or "index.html"
            candidate = (static_root / rel).resolve()
            if not str(candidate).startswith(str(static_root.resolve())) or not candidate.is_file():
                candidate = static_root / "index.html"
            if not candidate.is_file():
                self._send_json({"error": "Static frontend index.html not found"}, status=404)
                return
            ctype, _ = mimetypes.guess_type(str(candidate))
            data = candidate.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer((host, port), RequestHandler)
