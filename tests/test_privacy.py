import pytest

from src.privacy import guard_clip, looks_like_password, redact_secrets


@pytest.mark.parametrize(
    "secret,label",
    [
        ("sk-proj-" + "a" * 40, "openai-key"),
        ("sk-ant-api03-" + "b" * 40, "anthropic-key"),
        ("ghp_" + "c" * 36, "github-token"),
        ("AKIAIOSFODNN7EXAMPLE", "aws-access-key"),
        ("AIza" + "d" * 35, "google-api-key"),
        ("xoxb-1234567890-abcdefghij", "slack-token"),
        ("sk_live_" + "e" * 24, "stripe-key"),
        ("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U", "jwt"),
    ],
)
def test_redacts_known_secret_formats(secret, label):
    text, n = redact_secrets(f"export KEY_VALUE {secret} # note")
    assert secret not in text
    assert f"[REDACTED:{label}]" in text
    assert n >= 1


def test_redacts_private_key_block():
    pem = "-----BEGIN OPENSSH PRIVATE KEY-----\nabc\ndef\n-----END OPENSSH PRIVATE KEY-----"
    text, n = redact_secrets(f"before\n{pem}\nafter")
    assert "abc" not in text and text.startswith("before") and text.endswith("after")
    assert n == 1


def test_redacts_password_assignments_but_keeps_key():
    text, n = redact_secrets('DB_PASSWORD="hunter2!x"\napi_key: abcd1234efgh\nuser = karis')
    assert "hunter2" not in text and "abcd1234efgh" not in text
    assert "DB_PASSWORD=" in text and "api_key:" in text
    assert "user = karis" in text
    assert n == 2


def test_redacts_url_credentials():
    text, _ = redact_secrets("postgres://admin:s3cret@db.example.com:5432/app")
    assert "s3cret" not in text
    assert text.endswith("@db.example.com:5432/app")


def test_card_numbers_need_valid_checksum():
    text, n = redact_secrets("card 4242 4242 4242 4242 order 1234 5678 9012 3456")
    assert "[REDACTED:card]" in text
    assert "1234 5678 9012 3456" in text  # fails Luhn, left alone
    assert n == 1


def test_ordinary_text_is_untouched():
    code = "def token_count(text):\n    return len(text.split())\n"
    assert redact_secrets(code) == (code, 0)


@pytest.mark.parametrize("pw", ["Tr0ub4dor&3x!", "xK9#mP2$vL7q", "hX7!pQ2zR9w", "Summer2024Pass"])
def test_password_like_strings_detected(pw):
    assert looks_like_password(pw)


@pytest.mark.parametrize(
    "text",
    [
        "https://example.com/a?b=1",
        "karis@example.com",
        "my_variable_name",
        "os.path.join",
        "3f2c9a1b7e4d",
        "123e4567-e89b-12d3-a456-426614174000",
        "hello world again",
        "~/Documents/Code",
        "short",
        "2025-06-01T12:00:00",
        "foo.bar(\"2025-01-01\")",
        "${HOME}/Code/tools",
        "getUserById()",
        "List<String>",
        "#Section2Header",
        "ResNet50",
        "Screenshot_20250601_1234.png",
        "Report_Final_v2.docx",
    ],
)
def test_normal_snippets_are_not_passwords(text):
    assert not looks_like_password(text)


def test_guard_skips_concealed_pasteboard_items():
    result = guard_clip("anything", {"public.utf8-plain-text", "org.nspasteboard.ConcealedType"})
    assert result.text is None and "concealed" in result.reason


def test_guard_skips_ignored_apps(monkeypatch):
    monkeypatch.setenv("PRIVACY_IGNORED_APPS", "Secret App, 1Password")
    assert guard_clip("note", source_app="secret app").text is None
    assert guard_clip("note", source_app="Notes").text == "note"


def test_guard_redacts_and_counts():
    result = guard_clip("token=abcdef123456 and more words")
    assert result.text is not None and "abcdef123456" not in result.text
    assert result.redactions == 1


def test_guard_respects_disabled_flags(monkeypatch):
    monkeypatch.setenv("PRIVACY_REDACT_SECRETS", "false")
    monkeypatch.setenv("PRIVACY_SKIP_LIKELY_PASSWORDS", "false")
    assert guard_clip("password=hunter22").text == "password=hunter22"
    assert guard_clip("xK9#mP2$vL7q").text == "xK9#mP2$vL7q"


@pytest.mark.parametrize(
    "code",
    [
        "response = client.create(max_tokens=300)",
        "token_counts = df['tokens'].apply(len)",
        'api_key = os.getenv("OPENAI_API_KEY")',
        "api_key=OPENAI_API_KEY",
        'client = OpenAI(api_key="ollama")',
        "SUMMARY_MAX_TOKENS=300",
        "password: str = None",
        '"Hall" [seconds=1717171717.123456]',
        "id = 4242424242424242.5",
        "PASSWORD=${DB_PASSWORD}",
    ],
)
def test_code_from_real_history_is_not_redacted(code):
    """False positives seen in a real clipboard history must stay intact."""
    assert redact_secrets(code) == (code, 0)


def test_redacts_bearer_tokens():
    text, n = redact_secrets('-H "Authorization: Bearer abcdEFGH1234ijklMNOP5678"')
    assert "abcdEFGH" not in text and "Bearer [REDACTED:token]" in text
    assert n == 1


def test_millisecond_timestamps_are_not_cards():
    text = '{"created_at": 1718236800000, "n": 1}'
    assert redact_secrets(text) == (text, 0)
