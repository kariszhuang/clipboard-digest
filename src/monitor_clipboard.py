import time
import os
import hashlib
import sqlite3
import pyperclip
from dotenv import load_dotenv
from datetime import datetime, timezone
from src import macos
from src.db import session, TIMESTAMP_FORMAT
from src.log_clipboard import log_to_db
from src.privacy import guard_clip
from config.env_validate import validate_env


def get_hash(s: str) -> str:
    """Generate a hash for the given text"""
    return hashlib.sha256(s.encode()).hexdigest()


def get_last_clip_hash() -> str:
    """Get the hash of the most recent clipboard entry"""
    try:
        with session() as conn:
            row = conn.execute(
                "SELECT content FROM clipboard ORDER BY timestamp DESC, id DESC LIMIT 1"
            ).fetchone()
            return get_hash(row[0].strip()) if row else ""
    except sqlite3.OperationalError as e:
        raise RuntimeError(f"Error accessing clipboard database: {e}")


def check_clipboard(last_hash: str) -> str:
    """
    Check for new clipboard content and log if changed.
    Returns new hash if clipboard changed, otherwise returns the old hash.
    """
    clip: str = pyperclip.paste()
    if not clip.strip():
        return last_hash

    clip_hash = get_hash(clip.strip())
    if clip_hash == last_hash:
        return last_hash

    source_app = macos.frontmost_app()
    result = guard_clip(clip, macos.pasteboard_types(), source_app)

    if result.text is None:
        # Remember the hash so the same secret is not re-examined every poll
        print(f"🔒 Skipped a clip ({result.reason})")
        return clip_hash

    preview = result.text[:80].replace("\n", " ")
    suffix = "..." if len(result.text) > 80 else ""
    note = f" [{result.redactions} secret(s) redacted]" if result.redactions else ""
    print(f"Copied{f' from {source_app}' if source_app else ''}: {preview}{suffix}{note}")

    # UTC timestamp in ISO format (to second). e.g. 2025-05-08T20:11:29
    ts: str = datetime.now(timezone.utc).strftime(TIMESTAMP_FORMAT)
    log_to_db(
        text=result.text,
        timestamp=ts,
        source_app=source_app,
        redactions=result.redactions,
    )
    return clip_hash


def start_monitoring(refresh_interval: float) -> None:
    """Start the clipboard monitoring loop"""
    last_hash = get_last_clip_hash()
    last_change = macos.pasteboard_change_count()
    if not macos.AVAILABLE:
        print(
            "ℹ️  PyObjC not found: source-app tracking and password-manager "
            "detection are off (pip install pyobjc-framework-Cocoa)."
        )

    try:
        while True:
            # On macOS, the pasteboard change counter tells us cheaply whether
            # anything was copied, so we only read the clipboard when needed.
            change = macos.pasteboard_change_count()
            if change is None or change != last_change:
                last_change = change
                last_hash = check_clipboard(last_hash)
            time.sleep(refresh_interval)
    except KeyboardInterrupt:
        print("\nStopped clipboard monitoring. Thanks for using ClipboardDigest!")


def main() -> None:
    """Main entry point for the clipboard monitor"""
    validate_env()
    load_dotenv()
    refresh_interval = float(os.getenv("REFRESH_INTERVAL", "1"))
    start_monitoring(refresh_interval)


if __name__ == "__main__":
    main()
