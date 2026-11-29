from __future__ import annotations
import json
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB = Path("data/telegram_paper.sqlite3")

def connect(db_path: str | Path = DEFAULT_DB) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("""
        CREATE TABLE IF NOT EXISTS signal_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_chat_id TEXT, source_message_id TEXT,
            source_kind TEXT NOT NULL, received_at TEXT NOT NULL,
            raw_text TEXT NOT NULL, parse_status TEXT NOT NULL,
            parsed_json TEXT, decision_json TEXT, status TEXT NOT NULL,
            UNIQUE(source_chat_id, source_message_id)
        )
    """)
    connection.commit()
    return connection

def save_signal(raw_text: str, source_kind: str, received_at: str, *,
                source_chat_id: str | None = None, source_message_id: str | None = None,
                parsed: dict[str, Any] | None = None, parse_error: str | None = None,
                db_path: str | Path = DEFAULT_DB) -> bool:
    """Persist intake; False means the Telegram message was already recorded."""
    with connect(db_path) as connection:
        cursor = connection.execute("""
            INSERT OR IGNORE INTO signal_events
            (source_chat_id, source_message_id, source_kind, received_at, raw_text,
             parse_status, parsed_json, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (source_chat_id, source_message_id, source_kind, received_at, raw_text,
              "ERROR" if parse_error else "PARSED", json.dumps(parsed) if parsed else None,
              "REJECTED" if parse_error else "RECEIVED"))
        return cursor.rowcount == 1

def save_decision(event_id: int, decision: dict[str, Any],
                  db_path: str | Path = DEFAULT_DB) -> None:
    with connect(db_path) as connection:
        connection.execute("UPDATE signal_events SET decision_json=?, status=? WHERE id=?",
                           (json.dumps(decision), decision["status"], event_id))

def list_events(limit: int = 100, db_path: str | Path = DEFAULT_DB) -> list[dict[str, Any]]:
    with connect(db_path) as connection:
        rows = connection.execute("SELECT * FROM signal_events ORDER BY id DESC LIMIT ?",
                                  (int(limit),)).fetchall()
    return [dict(row) for row in rows]
