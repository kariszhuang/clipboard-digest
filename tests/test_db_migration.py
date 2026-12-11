import sqlite3

from src.db import connect, resolve_db_path


def test_old_database_gets_new_columns():
    path = resolve_db_path()
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE clipboard (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, content TEXT NOT NULL, summary TEXT)"
    )
    old.execute("INSERT INTO clipboard (timestamp, content) VALUES ('2025-01-01T00:00:00', 'kept')")
    old.commit()
    old.close()

    conn = connect()
    cols = {r[1] for r in conn.execute("PRAGMA table_info(clipboard)")}
    assert {"type", "group_id", "source_app", "redactions"} <= cols
    assert conn.execute("SELECT content, redactions FROM clipboard").fetchone() == ("kept", 0)
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
