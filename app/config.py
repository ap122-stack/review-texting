"""Reads settings from the .env file and environment variables (secrets never live in code)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env() -> None:
    load_dotenv(BASE_DIR / ".env", override=False)


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def db_path() -> Path:
    custom = _get("REVIEW_DB_PATH")
    return Path(custom) if custom else BASE_DIR / "data" / "review_texting.db"


def app_secret() -> str:
    return _get("APP_SECRET_KEY")


def encryption_key() -> str:
    return _get("ENCRYPTION_KEY")


def telnyx_api_key() -> str:
    return _get("TELNYX_API_KEY")


def telnyx_from_number() -> str:
    return _get("TELNYX_FROM_NUMBER")


def sms_provider() -> str:
    return _get("SMS_PROVIDER", "telnyx").lower() or "telnyx"


def aws_region() -> str:
    return _get("AWS_REGION")


def aws_sms_from() -> str:
    return _get("AWS_SMS_FROM")


def aws_access_key_id() -> str:
    return _get("AWS_ACCESS_KEY_ID")


def aws_secret_access_key() -> str:
    return _get("AWS_SECRET_ACCESS_KEY")


def webhook_token() -> str:
    return _get("WEBHOOK_TOKEN")


def https_only() -> bool:
    return _get("HTTPS_ONLY", "0") == "1"


def run_worker() -> bool:
    return _get("RUN_WORKER", "1") == "1"


def app_host() -> str:
    return _get("APP_HOST", "127.0.0.1")


def app_port() -> int:
    return int(_get("APP_PORT", "8000"))


def require_secrets() -> None:
    from cryptography.fernet import Fernet

    if not app_secret() or not encryption_key():
        raise RuntimeError(
            "Secret keys are missing. Run start-windows.bat, or run: python scripts/make_env.py"
        )
    try:
        Fernet(encryption_key().encode())
    except (ValueError, TypeError) as exc:
        raise RuntimeError("ENCRYPTION_KEY in .env is not valid. Run scripts/make_env.py again.") from exc
