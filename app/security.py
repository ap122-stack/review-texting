"""Password hashing, encryption of stored phone numbers and names, hashing for opt-outs, CSRF tokens."""
import hashlib
import hmac
import secrets

from cryptography.fernet import Fernet

from . import config

_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), **_SCRYPT)
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _fernet() -> Fernet:
    return Fernet(config.encryption_key().encode())


def encrypt(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def phone_hash(e164: str) -> str:
    """Keyed hash of a phone number. Used for opt-outs, dedupe and cooldown without storing the number."""
    return hmac.new(config.app_secret().encode(), e164.encode(), hashlib.sha256).hexdigest()


def mask_phone(last4: str) -> str:
    return f"***-***-{last4}"


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def new_token() -> str:
    return secrets.token_urlsafe(24)
