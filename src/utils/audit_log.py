from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Optional


def _default_log_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "review_feedback.jsonl"


def append_review_feedback_log(record: Dict[str, Any], file_path: Optional[Path] = None) -> Path:
    """
    追加审核反馈日志（JSONL）。
    """
    target = file_path or _default_log_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False)
    with target.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    return target


def append_review_feedback_sqlite(record: Dict[str, Any], db_path: Path) -> None:
    """
    追加审核反馈到 SQLite（与 Checkpointer 同库）。
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS review_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT,
                timestamp TEXT,
                topic TEXT,
                feedback TEXT,
                review_result TEXT,
                revision_count INTEGER
            )
            """
        )
        conn.execute(
            """
            INSERT INTO review_feedback
            (thread_id, timestamp, topic, feedback, review_result, revision_count)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                record.get("thread_id", ""),
                record.get("timestamp", ""),
                record.get("topic", ""),
                record.get("feedback", ""),
                json.dumps(record.get("review_result", {}), ensure_ascii=False),
                record.get("revision_count", 0),
            ),
        )
        conn.commit()


def append_topic_feedback_sqlite(record: Dict[str, Any], db_path: Path) -> None:
    """
    追加选题反馈到 SQLite（与 Checkpointer 同库）。
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS topic_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT,
                timestamp TEXT,
                feedback TEXT,
                candidates TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO topic_feedback
            (thread_id, timestamp, feedback, candidates)
            VALUES (?, ?, ?, ?)
            """,
            (
                record.get("thread_id", ""),
                record.get("timestamp", ""),
                record.get("feedback", ""),
                json.dumps(record.get("candidates", []), ensure_ascii=False),
            ),
        )
        conn.commit()
