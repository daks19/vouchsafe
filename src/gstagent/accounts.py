"""CA accounts for the real product: users, sign-in sessions and each CA's clients, in one SQLite file.

Passwords are hashed with the standard library's scrypt (random salt per user). A session cookie carries a random
token; only its SHA-256 is stored, so a copy of the database can't be used to sign in.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path

SESSION_DAYS = 30
MIN_PASSWORD = 8
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
                                  pw_hash TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                                     expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS clients (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                                    name TEXT NOT NULL, kind TEXT NOT NULL, created REAL NOT NULL);
"""


class AccountError(ValueError):
    """Something the person can fix (shown to them as is)."""


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    _, salt, digest = stored.split("$")
    got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **_SCRYPT)
    return hmac.compare_digest(got.hex(), digest)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, path: Path | str):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.conn.executescript(SCHEMA)

    def _one(self, sql: str, *args) -> sqlite3.Row | None:
        with self.lock:
            return self.conn.execute(sql, args).fetchone()

    def _write(self, sql: str, *args) -> int:
        with self.lock, self.conn:
            return self.conn.execute(sql, args).lastrowid

    # --- users and sessions ---------------------------------------------------------------------------------
    def sign_up(self, email: str, name: str, password: str) -> int:
        email = email.strip().lower()
        if not EMAIL.match(email):
            raise AccountError("Enter a valid email address.")
        if not name.strip():
            raise AccountError("Enter your name.")
        if len(password) < MIN_PASSWORD:
            raise AccountError(f"Use a password of at least {MIN_PASSWORD} characters.")
        try:
            return self._write("INSERT INTO users (email, name, pw_hash, created) VALUES (?, ?, ?, ?)",
                               email, name.strip(), hash_password(password), time.time())
        except sqlite3.IntegrityError:
            raise AccountError("An account with this email already exists. Sign in instead.") from None

    def sign_in(self, email: str, password: str) -> int:
        row = self._one("SELECT id, pw_hash FROM users WHERE email = ?", email.strip().lower())
        if row is None or not check_password(password, row["pw_hash"]):
            raise AccountError("Wrong email or password.")
        return row["id"]

    def new_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        self._write("INSERT INTO sessions (token_hash, user_id, expires) VALUES (?, ?, ?)",
                    _token_hash(token), user_id, time.time() + SESSION_DAYS * 86400)
        return token

    def user_for(self, token: str | None) -> dict | None:
        if not token:
            return None
        row = self._one("SELECT u.id, u.email, u.name FROM sessions s JOIN users u ON u.id = s.user_id "
                        "WHERE s.token_hash = ? AND s.expires > ?", _token_hash(token), time.time())
        return dict(row) if row else None

    def end_session(self, token: str | None) -> None:
        if token:
            self._write("DELETE FROM sessions WHERE token_hash = ?", _token_hash(token))

    # --- clients ---------------------------------------------------------------------------------------------
    def add_client(self, user_id: int, name: str, kind: str) -> int:
        return self._write("INSERT INTO clients (user_id, name, kind, created) VALUES (?, ?, ?, ?)",
                           user_id, name, kind, time.time())

    def clients_of(self, user_id: int) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT id, name, kind FROM clients WHERE user_id = ? ORDER BY id",
                                     (user_id,)).fetchall()
        return [dict(r) for r in rows]

    def client_of(self, user_id: int, client_id: int) -> dict | None:
        """The client only if it belongs to this CA; another CA's client looks the same as a missing one."""
        row = self._one("SELECT id, name, kind FROM clients WHERE id = ? AND user_id = ?", client_id, user_id)
        return dict(row) if row else None


class Throttle:
    """At most `limit` failed sign-ins per email in `window` seconds (kept in memory; a restart clears it)."""

    def __init__(self, limit: int = 5, window: float = 900):
        self.limit, self.window, self.failed = limit, window, {}

    def check(self, email: str) -> None:
        now = time.time()
        recent = [t for t in self.failed.get(email.strip().lower(), []) if now - t < self.window]
        self.failed[email.strip().lower()] = recent
        if len(recent) >= self.limit:
            raise AccountError("Too many tries. Wait 15 minutes and try again.")

    def failure(self, email: str) -> None:
        self.failed.setdefault(email.strip().lower(), []).append(time.time())
