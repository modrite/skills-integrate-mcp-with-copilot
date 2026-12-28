import json
import hashlib
from pathlib import Path

PASSWORD_ITERATIONS = 600_000


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )


def load_teacher_accounts(path: Path) -> dict[str, tuple[bytes, bytes]]:
    if not path.exists():
        return {}

    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Teacher accounts file must contain a JSON list")

    accounts = {}
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Each teacher account must be a JSON object")
        username = record.get("username")
        salt_hex = record.get("salt")
        password_hash_hex = record.get("password_hash")
        if not all(isinstance(value, str) and value for value in (
            username, salt_hex, password_hash_hex
        )):
            raise ValueError(
                "Each teacher account needs a username, salt, and password_hash"
            )
        if ":" in username:
            raise ValueError("Teacher usernames cannot contain a colon")
        if username in accounts:
            raise ValueError(f"Duplicate teacher account: {username}")

        salt = bytes.fromhex(salt_hex)
        password_hash = bytes.fromhex(password_hash_hex)
        if len(salt) != 16 or len(password_hash) != 32:
            raise ValueError(f"Invalid password hash for teacher account: {username}")
        accounts[username] = (salt, password_hash)

    return accounts
