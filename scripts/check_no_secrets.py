"""Scans the project for likely secrets and real-looking patient data. Run before every commit or ZIP.

Usage:  python scripts/check_no_secrets.py
Exit code 0 = clean, 1 = problems found.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", "venv", ".git", "__pycache__", ".pytest_cache", "data", "exports", "backups", "logs"}
TEXT_SUFFIXES = {".py", ".html", ".css", ".js", ".md", ".txt", ".bat", ".example", ".csv", ".ini", ".toml", ".cfg", ".yml", ".yaml", ".json", ""}

SECRET_PATTERNS = [
    (re.compile(r"\bKEY[0-9A-Za-z_\-]{20,}"), "Telnyx-style API key"),
    (re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"), "AWS access key"),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH |)?PRIVATE KEY-----"), "private key block"),
    (re.compile(r"(?i)\b(api[_-]?key|secret|password|passwd|token)\s*[=:]\s*['\"]?[A-Za-z0-9/+_\-]{20,}"), "secret assigned a value"),
]
PHONE_PATTERN = re.compile(r"(?<!\d)(\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4})(?!\d)")
FICTIONAL_PHONE = re.compile(r"^\(?555\)?[\s.\-]?555[\s.\-]?01\d\d$")


def project_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard"],
                             capture_output=True, text=True, check=True).stdout.split()
        return [ROOT / p for p in out]
    except (OSError, subprocess.CalledProcessError):
        files = []
        for path in ROOT.rglob("*"):
            if path.is_file() and not (set(path.relative_to(ROOT).parts) & SKIP_DIRS):
                files.append(path)
        return files


def main() -> int:
    problems: list[str] = []
    for path in project_files():
        rel = path.relative_to(ROOT).as_posix()
        if not path.exists() or set(Path(rel).parts) & SKIP_DIRS:
            continue
        name = path.name
        if name == ".env" or path.suffix in {".db", ".sqlite", ".sqlite3", ".log", ".zip"}:
            problems.append(f"{rel}: must not be in the project (private or generated file)")
            continue
        if path.suffix == ".csv" and not rel.startswith("sample-data/"):
            problems.append(f"{rel}: CSV files belong outside the project. Only sample-data/ may hold CSVs.")
            continue
        if path.suffix not in TEXT_SUFFIXES and name != ".env.example":
            continue
        if name == Path(__file__).name:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(text):
                problems.append(f"{rel}: looks like a {label}")
        if path.suffix == ".csv" or rel.startswith("sample-data/"):
            for match in PHONE_PATTERN.finditer(text):
                if not FICTIONAL_PHONE.match(match.group(1)):
                    problems.append(f"{rel}: phone number {match.group(1)!r} is not a fictional 555-01xx number")
                    break
    if problems:
        print("PROBLEMS FOUND:")
        for item in problems:
            print("  -", item)
        return 1
    print("OK: no secrets, real-looking patient CSVs, or private files found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
