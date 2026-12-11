from src.utils.text_processing import extract_json, extract_json_block, truncate_middle


def test_truncate_middle_short_text_unchanged():
    assert truncate_middle("hello", max_len=100) == "hello"


def test_truncate_middle_cuts_on_line_boundaries():
    text = "\n".join(f"line {i:04d}" for i in range(1000))
    out = truncate_middle(text, max_len=500)
    assert "<clipboard too long; truncated>" in out
    assert out.startswith("line 0000\n")
    assert out.endswith("line 0999")
    head, tail = out.split("\n<clipboard too long; truncated>\n")
    assert all(line.startswith("line ") for line in head.splitlines())
    assert all(line.startswith("line ") for line in tail.splitlines())


def test_extract_json_from_fenced_block():
    raw = 'Sure!\n```json\n{"type": "recipe", "content": "Pancakes"}\n```'
    assert extract_json(raw, "type") == "recipe"
    assert extract_json(raw, "content") == "Pancakes"


def test_extract_json_handles_truncated_output():
    raw = '{"type": "error trace", "content": "Traceback in main.py line 4'
    assert extract_json(raw, "type") == "error trace"
    assert extract_json(raw, "content").startswith("Traceback in main.py")


def test_extract_json_block_balances_braces_with_strings():
    raw = '{"a": "has } brace", "b": {"c": 1}} trailing'
    assert extract_json_block(raw) == '{"a": "has } brace", "b": {"c": 1}}'


def test_extract_json_missing_tag_returns_empty():
    assert extract_json('{"type": "x"}', "content") == ""
