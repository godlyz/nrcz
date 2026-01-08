from pathlib import Path

from src.utils.audit_log import (
    append_review_feedback_log,
    append_review_feedback_sqlite,
    append_topic_feedback_sqlite,
)


def test_append_review_feedback_log(tmp_path: Path):
    log_path = tmp_path / "review_feedback.jsonl"
    record = {"thread_id": "t1", "feedback": "更短"}
    append_review_feedback_log(record, file_path=log_path)
    content = log_path.read_text(encoding="utf-8")
    assert "更短" in content


def test_append_review_feedback_sqlite(tmp_path: Path):
    db_path = tmp_path / "checkpoints.db"
    record = {
        "thread_id": "t1",
        "timestamp": "2026-01-02T00:00:00",
        "topic": "测试",
        "feedback": "更短",
        "review_result": {"passed": False},
        "revision_count": 1,
    }
    append_review_feedback_sqlite(record, db_path)
    assert db_path.exists()


def test_append_topic_feedback_sqlite(tmp_path: Path):
    db_path = tmp_path / "checkpoints.db"
    record = {
        "thread_id": "t1",
        "timestamp": "2026-01-02T00:00:00",
        "feedback": "更偏科普",
        "candidates": [{"title": "A"}],
    }
    append_topic_feedback_sqlite(record, db_path)
    assert db_path.exists()
