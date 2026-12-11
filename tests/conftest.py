import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Point every test at a throwaway DB/report dir with default privacy settings."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path / "reports"))
    for name in (
        "PRIVACY_SKIP_CONCEALED",
        "PRIVACY_SKIP_LIKELY_PASSWORDS",
        "PRIVACY_REDACT_SECRETS",
        "PRIVACY_IGNORED_APPS",
    ):
        monkeypatch.delenv(name, raising=False)
    yield
