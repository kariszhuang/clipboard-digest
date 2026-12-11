import pytest

from src import summary_worker as sw
from src.db import connect


class ImmediateExecutor:
    """Runs submitted work right away so tests stay synchronous."""

    def __init__(self):
        self.calls = []

    def submit(self, fn, *args):
        self.calls.append(args)
        fn(*args)


@pytest.fixture
def conn():
    c = connect()
    yield c
    c.close()


def add(conn, content, summary=None, type_=None, group_id=None, ts="2099-01-01T00:00:00"):
    cur = conn.execute(
        "INSERT INTO clipboard (timestamp, content, summary, type, group_id) VALUES (?, ?, ?, ?, ?)",
        (ts, content, summary, type_, group_id),
    )
    conn.commit()
    return cur.lastrowid


def row(conn, id_):
    return conn.execute("SELECT summary, type, group_id FROM clipboard WHERE id = ?", (id_,)).fetchone()


LONG = "The quick brown fox jumps over the lazy dog. " * 10


def test_does_not_copy_empty_summary_from_unsummarized_match(conn, monkeypatch):
    """Regression: matching an entry without a summary used to store '' forever."""
    monkeypatch.setattr(sw, "SUMMARY_TRIGGER_LEN", 10_000)  # first entry is never summarized
    add(conn, LONG)
    monkeypatch.setattr(sw, "SUMMARY_TRIGGER_LEN", 10)
    second = add(conn, LONG + "!")

    assert sw.find_similar_entries(conn, LONG + "!", 90, second) is None


def test_reuses_summary_from_similar_entry(conn, monkeypatch):
    monkeypatch.setattr(sw, "SUMMARY_TRIGGER_LEN", 10)
    first = add(conn, LONG, summary="Fox sentence", type_="quote")
    second = add(conn, LONG + " extra")

    executor = ImmediateExecutor()
    assert sw.process_next_entry(conn, executor)
    assert executor.calls == []
    assert row(conn, second) == ("Fox sentence", "quote", first)


def test_failed_entries_are_not_reused(conn):
    add(conn, LONG, summary="FAIL", type_="FAIL")
    assert sw.find_similar_entries(conn, LONG, 90) is None


def test_waiting_child_inherits_or_detaches(conn):
    ok_root = add(conn, "a" * 300, summary="Root summary", type_="notes")
    ok_child = add(conn, "a" * 301, summary=sw.SUMMARIZING, group_id=ok_root)
    bad_root = add(conn, "b" * 300, summary="FAIL", type_="FAIL")
    bad_child = add(conn, "b" * 301, summary=sw.SUMMARIZING, group_id=bad_root)

    assert sw.check_parent_summary(conn) == 2
    assert row(conn, ok_child) == ("Root summary", "notes", ok_root)
    assert row(conn, bad_child) == (None, None, None)


def test_llm_summary_retries_then_succeeds(conn, monkeypatch):
    monkeypatch.setattr(sw, "SUMMARY_TRIGGER_LEN", 10)
    monkeypatch.setattr(sw, "SUMMARY_MAX_TRIES", 3)
    monkeypatch.setattr(sw.time, "sleep", lambda s: None)
    replies = iter([Exception("rate limited"), "", '{"type": "quote", "content": "A fox"}'])

    class FakeCompletions:
        def create(self, **kwargs):
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply

            class Msg:
                content = reply

            class Choice:
                message = Msg()

            class Resp:
                choices = [Choice()]

            return Resp()

    class FakeClient:
        class chat:
            completions = FakeCompletions()

    monkeypatch.setattr(sw, "get_client", lambda: FakeClient())
    clip = add(conn, LONG)
    sw.process_next_entry(conn, ImmediateExecutor())
    assert row(conn, clip)[:2] == ("A fox", "quote")


def test_unparseable_reply_is_marked_fail():
    assert sw.parse_summary("no json here") == ("FAIL", "FAIL")
    assert sw.parse_summary('{"type": "x", "content": "y"}') == ("x", "y")


def test_window_cutoff_uses_stored_utc_format():
    cutoff, limit = sw.get_data_window_constraints()
    assert len(cutoff) == 19 and cutoff[10] == "T" and "+" not in cutoff
    assert limit == 1000
