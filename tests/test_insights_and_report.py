import json
from datetime import date, datetime, timezone

import pytz

from src import insights_worker as iw
from src.db import connect
from src.report import compute_stats, render_markdown, save_report

TZ = pytz.timezone("America/Chicago")


def make_entries():
    raw = [
        (1, "2025-06-01T14:00:00", "import os", "Python imports", "Python code", "Code", 0),
        (2, "2025-06-01T14:03:00", "import sys", "Python imports", "Python code", "Code", 0),
        (3, "2025-06-01T14:05:00", "flights to Tokyo", None, None, "Safari", 0),
        (4, "2025-06-01T18:30:00", "token=[REDACTED:secret]", None, None, "Terminal", 1),
        (5, "2025-06-01T18:30:30", "import os", "Python imports", "Python code", "Code", 0),
    ]
    return iw.process_db_entries(raw, TZ)


def test_compute_stats():
    stats = compute_stats(make_entries())
    assert stats["total_copies"] == 5
    assert stats["unique_copies"] == 4
    assert stats["summarized"] == 3
    assert stats["secrets_redacted"] == 1
    assert stats["first_copy"] == "09:00" and stats["last_copy"] == "13:30"
    assert stats["busiest_hour"] == "09:00"
    assert stats["top_apps"][0] == ("Code", 3)
    assert stats["top_types"] == [("Python code", 3)]
    assert stats["focus_streak"] == {"copies": 3, "start": "09:00", "end": "09:05"}


def test_render_markdown_with_and_without_insights():
    stats = compute_stats(make_entries())
    plain = render_markdown("2025-06-01", stats, None)
    assert "# 📋 Clipboard Digest: 2025-06-01" in plain
    assert "| Copies | 5 (4 unique) |" in plain
    assert "Secrets redacted" in plain
    assert "No AI insights" in plain

    insights = {
        "keywords": ["🐍 Python"],
        "tasks": [{"name": "Setup", "description": "Imports", "ids": [1, 2, 5]}],
        "timeline": [{"period": "09:00 - 09:05", "description": "a | b"}],
        "pattern": "Focused morning.",
        "recommendation": "Batch research.",
    }
    md = render_markdown("2025-06-01", stats, insights)
    assert "### Setup _(3 clips)_" in md
    assert "a \\| b" in md
    assert "## For tomorrow" in md


def test_save_report_upserts_and_writes_file(tmp_path):
    conn = connect()
    stats = compute_stats(make_entries())
    out = save_report(conn, "2025-06-01", "a", "b", stats, {"pattern": "x"}, "m", "# one")
    save_report(conn, "2025-06-01", "a", "b", stats, None, "m", "# two")
    rows = conn.execute("SELECT insights_json, stats_json FROM daily_insights").fetchall()
    assert len(rows) == 1
    assert json.loads(rows[0][0]) == {"pattern": "x"}  # stats-only rerun keeps earlier insights
    assert out.read_text() == "# two"


def test_parse_id_expressions_and_conversion():
    assert iw.parse_id_expressions("1, 5 - 7, 12") == [1, "5-7", 12]
    assert iw.parse_id_expressions([2, "3-4"]) == [2, "3-4"]
    insights = {"tasks": [{"ids": "1, 2-3"}]}
    iw.convert_task_ids(insights, {1: [10], 2: [20, 21], 3: [30]})
    assert insights["tasks"][0]["ids"] == [10, 20, 21, 30]


def test_resolve_window_for_a_local_day():
    start, end, label = iw.resolve_window(TZ, date(2025, 6, 1), 24)
    assert label == "2025-06-01"
    assert start == datetime(2025, 6, 1, 5, tzinfo=timezone.utc)
    assert end == datetime(2025, 6, 2, 5, tzinfo=timezone.utc)


def test_fetch_window_matches_stored_format():
    conn = connect()
    for ts in ("2025-06-01T04:59:59", "2025-06-01T05:00:00", "2025-06-02T04:59:59", "2025-06-02T05:00:00"):
        conn.execute("INSERT INTO clipboard (timestamp, content) VALUES (?, 'x')", (ts,))
    conn.commit()
    start, end, _ = iw.resolve_window(TZ, date(2025, 6, 1), 24)
    rows = iw.fetch_entries_from_db(conn, start, end)
    assert [r[1] for r in rows] == ["2025-06-01T05:00:00", "2025-06-02T04:59:59"]


def test_schema_example_is_rendered_in_prompt():
    prompt = iw.format_llm_prompt("2025-06-01 00:00", "UTC", {}, [], iw.INSIGHTS_LLM_SCHEMA_DEFINITION)
    assert "// Example:" in prompt and "OAuth2" in prompt


def test_main_no_llm_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setattr(iw, "validate_env", lambda: None)
    monkeypatch.setattr(iw, "LOCAL_TIMEZONE_STR", "America/Chicago")
    conn = connect()
    conn.execute(
        "INSERT INTO clipboard (timestamp, content, source_app) VALUES ('2025-06-01T15:00:00', 'hello', 'Notes')"
    )
    conn.commit()
    iw.main(["--date", "2025-06-01", "--no-llm"])
    report = (tmp_path / "reports" / "2025-06-01.md").read_text()
    assert "| Copies | 1 (1 unique) |" in report
