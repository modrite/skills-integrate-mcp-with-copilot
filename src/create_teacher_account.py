import json
import secrets
from getpass import getpass
from pathlib import Path

from admin_auth import hash_password, load_teacher_accounts


def main() -> None:
    accounts_path = Path(__file__).with_name("teacher_accounts.json")
    username = input("Teacher username: ").strip()
    if not username:
        raise SystemExit("Username cannot be empty")
    if ":" in username:
        raise SystemExit("Username cannot contain a colon")

    password = getpass("Teacher password (at least 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match")

    accounts = load_teacher_accounts(accounts_path)
    if username in accounts:
        raise SystemExit(f"Teacher account already exists: {username}")

    salt = secrets.token_bytes(16)
    accounts[username] = (salt, hash_password(password, salt))
    records = [
        {
            "username": account_username,
            "salt": account_salt.hex(),
            "password_hash": password_hash.hex(),
        }
        for account_username, (account_salt, password_hash) in accounts.items()
    ]
    accounts_path.write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8"
    )
    accounts_path.chmod(0o600)
    print(f"Created teacher account {username} in {accounts_path}")


if __name__ == "__main__":
    main()
