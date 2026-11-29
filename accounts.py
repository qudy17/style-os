import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from http.cookies import CookieError, SimpleCookie
from pathlib import Path


ROOT = Path(__file__).resolve().parent
COOKIE = "styleos_session"
SESSION_AGE = 30 * 24 * 60 * 60
HASH_ROUNDS = 600_000


class AuthError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def data_root():
    return Path(os.getenv("STYLEOS_DATA_DIR") or ROOT / "data")


@contextmanager
def auth_db():
    connection = sqlite3.connect(data_root() / "accounts.sqlite3")
    try:
        connection.execute("PRAGMA foreign_keys=ON")
        with connection:
            yield connection
    finally:
        connection.close()


def init_accounts():
    data_root().mkdir(parents=True, exist_ok=True)
    with auth_db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS accounts (
                id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, salt BLOB NOT NULL, password_hash BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                digest TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), expires INTEGER NOT NULL
            );
        """)


def credentials(email, password, *, registering=False):
    email = email.strip().casefold() if isinstance(email, str) else ""
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]+\.[^@\s]+", email) or len(email) > 254:
        raise AuthError("Введите корректный адрес электронной почты.")
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        raise AuthError("Введите пароль длиной до 128 символов.")
    if registering and len(password) < 8:
        raise AuthError("Пароль должен содержать хотя бы 8 символов.")
    try:
        email.encode()
        return email, password.encode()
    except UnicodeError:
        raise AuthError("В адресе или пароле есть недопустимые символы.") from None


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password, salt, HASH_ROUNDS)


def token_digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def issue_session(connection, account_id, previous):
    now = int(time.time())
    connection.execute("DELETE FROM sessions WHERE expires<=?", (now,))
    if previous:
        connection.execute("DELETE FROM sessions WHERE digest=?", (token_digest(previous),))
    token = secrets.token_urlsafe(32)
    connection.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token_digest(token), account_id, now + SESSION_AGE))
    return token


def register(email, password, previous, provision):
    email, password = credentials(email, password, registering=True)
    salt = secrets.token_bytes(16)
    digest = password_hash(password, salt)
    account_id = uuid.uuid4().hex
    with auth_db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM accounts WHERE email=?", (email,)).fetchone():
            raise AuthError("Аккаунт с таким адресом уже есть. Войдите в него.", 409)
        first_account = not connection.execute("SELECT 1 FROM accounts LIMIT 1").fetchone()
        provision(account_id, inherit=first_account)
        connection.execute("INSERT INTO accounts VALUES (?, ?, ?, ?)", (account_id, email, salt, digest))
        return issue_session(connection, account_id, previous)


def login(email, password, previous):
    email, password = credentials(email, password)
    with auth_db() as connection:
        row = connection.execute("SELECT id, salt, password_hash FROM accounts WHERE email=?", (email,)).fetchone()
        digest = password_hash(password, row[1] if row else b"\0" * 16)
        if not hmac.compare_digest(digest, row[2] if row else b"\0" * 32) or not row:
            raise AuthError("Неверный адрес электронной почты или пароль.", 401)
        return issue_session(connection, row[0], previous)


def session_token(header):
    try:
        cookie = SimpleCookie(header or "").get(COOKIE)
    except CookieError:
        return None
    if cookie and re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie.value):
        return cookie.value
    return None


def session_cookie(token=None):
    return f"{COOKIE}={token or ''}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_AGE if token else 0}"


def account_for(token):
    if not token:
        return None
    with auth_db() as connection:
        return connection.execute("""
            SELECT accounts.id, accounts.email FROM sessions JOIN accounts ON accounts.id=sessions.account_id
            WHERE sessions.digest=? AND sessions.expires>?
        """, (token_digest(token), int(time.time()))).fetchone()


def logout(token):
    if token:
        with auth_db() as connection:
            connection.execute("DELETE FROM sessions WHERE digest=?", (token_digest(token),))
