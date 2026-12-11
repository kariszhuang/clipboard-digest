"""Shared SQLite helpers: path resolution, connection setup and schema migrations."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]

# Format used for every stored timestamp (UTC, second precision).
# Keep cutoffs in the same format so string comparison in SQL stays correct.
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


def resolve_db_path(db_path: str | None = None) -> Path:
    """Resolve DB_PATH relative to the project root (not the current directory)."""
    raw = db_path or os.getenv("DB_PATH") or "data/clipboard.db"
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    """
    Open a connection with settings suited to two processes sharing one DB:
    WAL journaling lets the monitor write while the summary worker reads,
    and busy_timeout waits briefly instead of failing with 'database is locked'.
    """
    path = Path(db_path) if db_path else resolve_db_path()
    conn = sqlite3.connect(str(path), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA foreign_keys = ON")
    init_db(conn)
    return conn


@contextmanager
def session(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Connection that commits on success, rolls back on error, and always closes."""
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables if missing and add columns introduced by later versions."""
    conn.execute("""
    CREATE TABLE IF NOT EXISTS clipboard (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        content TEXT NOT NULL,
        summary TEXT,
        type TEXT,
        group_id INTEGER
    )
    """)

    # Columns added after the first release (older databases lack them)
    existing = _columns(conn, "clipboard")
    for column, decl in (
        ("type", "TEXT"),
        ("group_id", "INTEGER"),
        ("source_app", "TEXT"),
        ("redactions", "INTEGER NOT NULL DEFAULT 0"),
    ):
        if column not in existing:
            conn.execute(f"ALTER TABLE clipboard ADD COLUMN {column} {decl}")

    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_clipboard_timestamp ON clipboard(timestamp)"
    )

    conn.execute("""
    CREATE TABLE IF NOT EXISTS clipboard_groups (
        from_id INTEGER NOT NULL,
        to_id INTEGER NOT NULL,
        similarity REAL NOT NULL,
        group_id INTEGER NOT NULL,
        PRIMARY KEY (from_id, to_id),
        FOREIGN KEY (from_id) REFERENCES clipboard(id),
        FOREIGN KEY (to_id)   REFERENCES clipboard(id),
        FOREIGN KEY (group_id) REFERENCES clipboard(id)
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS daily_insights (
        report_date TEXT PRIMARY KEY,
        generated_at TEXT NOT NULL,
        window_start TEXT NOT NULL,
        window_end TEXT NOT NULL,
        model TEXT,
        insights_json TEXT,
        stats_json TEXT NOT NULL
    )
    """)
    conn.commit()
