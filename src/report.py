"""
Daily report: statistics computed locally from the clipboard log, combined
with the LLM insights, saved to the `daily_insights` table and rendered as
a Markdown file under REPORTS_DIR (default: reports/).
"""

import json
import os
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from src.db import PROJECT_ROOT, TIMESTAMP_FORMAT

BAR_WIDTH = 24


def compute_stats(entries: List[Dict[str, Any]], top_n: int = 5) -> Dict[str, Any]:
    """
    Summarize a day of processed clipboard entries (see insights_worker.process_db_entries).
    Everything here is computed locally; no LLM involved.
    """
    timed = sorted((e for e in entries if e.get("dt_local")), key=lambda e: e["dt_local"])
    hours = Counter(e["dt_local"].hour for e in timed)
    apps = Counter(e.get("source_app") or "Unknown" for e in entries)
    types = Counter(e["type"] for e in entries if e.get("type"))
    unique = {(e.get("content") or "").strip() for e in entries}
    chars = [len(e.get("content") or "") for e in entries]

    # Longest run of copies with no gap over 10 minutes: a rough "focus streak"
    best_len, best_start, best_end = 0, None, None
    run_start = None
    run_len = 0
    for i, cur in enumerate(timed):
        if i == 0 or (cur["dt_local"] - timed[i - 1]["dt_local"]).total_seconds() > 600:
            run_start, run_len = cur, 0
        run_len += 1
        if run_len > best_len and run_start is not None:
            best_len, best_start, best_end = run_len, run_start, cur

    return {
        "total_copies": len(entries),
        "unique_copies": len(unique),
        "summarized": sum(1 for e in entries if e.get("summary")),
        "characters_copied": sum(chars),
        "longest_copy_chars": max(chars, default=0),
        "secrets_redacted": sum(int(e.get("redactions") or 0) for e in entries),
        "first_copy": timed[0]["time_str"] if timed else None,
        "last_copy": timed[-1]["time_str"] if timed else None,
        "busiest_hour": f"{hours.most_common(1)[0][0]:02d}:00" if hours else None,
        "copies_by_hour": {f"{h:02d}": hours[h] for h in range(24) if hours[h]},
        "top_apps": apps.most_common(top_n),
        "top_types": types.most_common(top_n),
        "focus_streak": (
            {
                "copies": best_len,
                "start": best_start["time_str"],
                "end": best_end["time_str"],
            }
            if best_start is not None and best_end is not None and best_len > 1
            else None
        ),
    }


def _bar(n: int, peak: int) -> str:
    return "█" * max(1, round(n / peak * BAR_WIDTH)) if peak else ""


def render_markdown(
    report_date: str,
    stats: Dict[str, Any],
    insights: Dict[str, Any] | None,
    window_label: str = "",
) -> str:
    """Render the daily report as Markdown."""
    lines: List[str] = [f"# 📋 Clipboard Digest: {report_date}", ""]
    if window_label:
        lines += [f"_{window_label}_", ""]

    if insights and insights.get("keywords"):
        lines += [" · ".join(str(k) for k in insights["keywords"]), ""]

    # --- Stats ---
    lines += ["## At a glance", "", "| | |", "|---|---|"]
    rows = [
        ("Copies", f"{stats['total_copies']} ({stats['unique_copies']} unique)"),
        ("Summarized", stats["summarized"]),
        ("Characters copied", f"{stats['characters_copied']:,}"),
        ("Active", f"{stats['first_copy']} – {stats['last_copy']}" if stats["first_copy"] else "—"),
        ("Busiest hour", stats["busiest_hour"] or "—"),
    ]
    streak = stats.get("focus_streak")
    if streak:
        rows.append(("Longest streak", f"{streak['copies']} copies, {streak['start']} – {streak['end']}"))
    if stats["secrets_redacted"]:
        rows.append(("Secrets redacted", stats["secrets_redacted"]))
    lines += [f"| {k} | {v} |" for k, v in rows] + [""]

    by_hour = stats["copies_by_hour"]
    if by_hour:
        peak = max(by_hour.values())
        lines += ["### Copies by hour", "", "```"]
        lines += [f"{h}:00 {_bar(n, peak)} {n}" for h, n in by_hour.items()]
        lines += ["```", ""]

    if stats["top_apps"] and any(app != "Unknown" for app, _ in stats["top_apps"]):
        lines += ["### Top apps", ""]
        lines += [f"- **{app}**: {n}" for app, n in stats["top_apps"]] + [""]

    if stats["top_types"]:
        lines += ["### Top content types", ""]
        lines += [f"- {t}: {n}" for t, n in stats["top_types"]] + [""]

    # --- LLM insights ---
    if not insights:
        lines += ["_No AI insights for this report (LLM skipped or unavailable)._", ""]
        return "\n".join(lines)

    tasks = insights.get("tasks") or []
    if tasks:
        lines += ["## Tasks", ""]
        for task in tasks:
            if not isinstance(task, dict):
                continue
            ids = task.get("ids") or []
            count = f" _({len(ids)} clips)_" if isinstance(ids, list) and ids else ""
            lines += [f"### {task.get('name', 'Untitled')}{count}", "", str(task.get("description", "")), ""]

    timeline = insights.get("timeline") or []
    if timeline:
        lines += ["## Timeline", "", "| Time | Activity |", "|---|---|"]
        for block in timeline:
            if isinstance(block, dict):
                desc = str(block.get("description", "")).replace("|", "\\|").replace("\n", " ")
                lines.append(f"| {block.get('period', '')} | {desc} |")
        lines.append("")

    for key, title in (("pattern", "Patterns"), ("recommendation", "For tomorrow")):
        if insights.get(key):
            lines += [f"## {title}", "", str(insights[key]), ""]

    return "\n".join(lines)


def reports_dir() -> Path:
    path = Path(os.getenv("REPORTS_DIR", "reports")).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def save_report(
    conn: sqlite3.Connection,
    report_date: str,
    window_start: str,
    window_end: str,
    stats: Dict[str, Any],
    insights: Dict[str, Any] | None,
    model: str | None,
    markdown: str,
) -> Path:
    """Store the report in `daily_insights` (one row per day) and write the Markdown file."""
    conn.execute(
        """
        INSERT INTO daily_insights
            (report_date, generated_at, window_start, window_end, model, insights_json, stats_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(report_date) DO UPDATE SET
            generated_at = excluded.generated_at,
            window_start = excluded.window_start,
            window_end = excluded.window_end,
            model = excluded.model,
            insights_json = COALESCE(excluded.insights_json, daily_insights.insights_json),
            stats_json = excluded.stats_json
        """,
        (
            report_date,
            datetime.now(timezone.utc).strftime(TIMESTAMP_FORMAT),
            window_start,
            window_end,
            model if insights else None,
            json.dumps(insights, ensure_ascii=False) if insights else None,
            json.dumps(stats, ensure_ascii=False),
        ),
    )
    conn.commit()

    out_dir = reports_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{report_date}.md"
    out_file.write_text(markdown, encoding="utf-8")
    return out_file
