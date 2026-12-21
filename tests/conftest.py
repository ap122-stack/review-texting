"""Test setup: a fresh temporary database and fake keys for every test. No network, no real secrets."""
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("REVIEW_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("APP_SECRET_KEY", "test-only-secret-" + "x" * 40)
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("RUN_WORKER", "0")
    monkeypatch.setenv("TELNYX_API_KEY", "")
    monkeypatch.setenv("TELNYX_FROM_NUMBER", "")
    for name in ("SMS_PROVIDER", "AWS_REGION", "AWS_SMS_FROM", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("WEBHOOK_TOKEN", "test-webhook-token")
    monkeypatch.setenv("HTTPS_ONLY", "0")
    from app import db, main
    db.init_db()
    main._failed_logins.clear()
    yield tmp_path


@pytest.fixture
def sample_csv() -> bytes:
    return (ROOT / "sample-data" / "fake_patients.csv").read_bytes()
