"""Creates .env with random secret keys the first time. Safe to run again: it never overwrites an existing .env."""
import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    env_path = ROOT / ".env"
    if env_path.exists():
        print(".env already exists. Nothing changed.")
        return 0
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    filled = []
    for line in lines:
        if line.startswith("APP_SECRET_KEY="):
            line = "APP_SECRET_KEY=" + secrets.token_urlsafe(48)
        elif line.startswith("ENCRYPTION_KEY="):
            line = "ENCRYPTION_KEY=" + Fernet.generate_key().decode()
        filled.append(line)
    env_path.write_text("\n".join(filled) + "\n", encoding="utf-8")
    print("Created .env with new random keys. Keep this file private.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
