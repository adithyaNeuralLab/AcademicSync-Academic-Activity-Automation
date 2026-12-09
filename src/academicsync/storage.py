"""SQLite persistence layer for AcademicSync workspaces, snapshots, and real-time events."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


class SQLiteStore:
    """Zero-dependency SQLite database store for AcademicSync workspaces and event streams."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workspaces (
                    workspace_id TEXT PRIMARY KEY,
                    institution_name TEXT NOT NULL,
                    semester TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workspace_snapshots (
                    snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workspace_id TEXT NOT NULL,
                    label TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS realtime_events (
                    event_seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    workspace_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    details TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def save_workspace(
        self,
        workspace_id: str,
        payload: Dict[str, Any],
        snapshot_label: Optional[str] = None,
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        inst = payload.get("institution", {})
        inst_name = inst.get("name", "Academic Institution")
        semester = inst.get("semester", "Current")
        encoded = json.dumps(payload)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workspaces (workspace_id, institution_name, semester, updated_at, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(workspace_id) DO UPDATE SET
                    institution_name = excluded.institution_name,
                    semester = excluded.semester,
                    updated_at = excluded.updated_at,
                    payload_json = excluded.payload_json
                """,
                (workspace_id, inst_name, semester, now, encoded),
            )
            if snapshot_label:
                conn.execute(
                    """
                    INSERT INTO workspace_snapshots (workspace_id, label, created_at, payload_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    (workspace_id, snapshot_label, now, encoded),
                )

    def load_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM workspaces WHERE workspace_id = ?",
                (workspace_id,),
            ).fetchone()
            if row is None:
                return None
            return json.loads(row["payload_json"])

    def list_workspaces(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT workspace_id, institution_name, semester, updated_at FROM workspaces ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def list_snapshots(self, workspace_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT snapshot_id, workspace_id, label, created_at FROM workspace_snapshots WHERE workspace_id = ? ORDER BY snapshot_id DESC",
                (workspace_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def load_snapshot(self, snapshot_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM workspace_snapshots WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def push_event(
        self,
        workspace_id: str,
        category: str,
        title: str,
        details: str,
        actor: str = "system",
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO realtime_events (workspace_id, category, title, details, actor, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (workspace_id, category, title, details, actor, now),
            )
            return int(cur.lastrowid)

    def fetch_events(self, workspace_id: str, since_seq: int = 0, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT event_seq, workspace_id, category, title, details, actor, created_at
                FROM realtime_events
                WHERE workspace_id = ? AND event_seq > ?
                ORDER BY event_seq ASC
                LIMIT ?
                """,
                (workspace_id, since_seq, limit),
            ).fetchall()
            return [dict(r) for r in rows]
