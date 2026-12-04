"""Local user accounts with salted PBKDF2 password hashes."""
import hashlib
import json
import secrets

from config import USERS_FILE


def _hash_password(password, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                               bytes.fromhex(salt_hex), 200_000).hex()


def load_users():
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def create_user(username, password):
    users = load_users()
    if username in users:
        raise ValueError("User already exists.")
    salt = secrets.token_hex(16)
    users[username] = {"salt": salt, "hash": _hash_password(password, salt)}
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)


def verify_user(username, password):
    user = load_users().get(username)
    if not user:
        return False
    return secrets.compare_digest(user["hash"], _hash_password(password, user["salt"]))
