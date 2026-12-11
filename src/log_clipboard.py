import sys
from datetime import datetime, timezone
from dotenv import load_dotenv
from src.db import session, TIMESTAMP_FORMAT


def log_to_db(
    text: str,
    timestamp: str,
    source_app: str | None = None,
    redactions: int = 0,
) -> int:
    """
    Insert a clipboard entry into the DB with a given UTC timestamp.
    Returns the new row id.
    """
    with session() as conn:
        cursor = conn.execute(
            "INSERT INTO clipboard (timestamp, content, source_app, redactions) VALUES (?, ?, ?, ?)",
            (timestamp, text, source_app, redactions),
        )
        return int(cursor.lastrowid or 0)


if __name__ == "__main__":
    # Allow standalone usage: python -m src.log_clipboard "text" [timestamp]
    load_dotenv()
    ts: str = (
        sys.argv[2]
        if len(sys.argv) > 2
        else datetime.now(timezone.utc).strftime(TIMESTAMP_FORMAT)
    )
    log_to_db(text=sys.argv[1], timestamp=ts)
