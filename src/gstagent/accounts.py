"""CA accounts for the real product: users, sign-in sessions and each CA's clients, in one SQLite file.

Passwords are hashed with the standard library's scrypt (random salt per user). A session cookie carries a random
token; only its SHA-256 is stored, so a copy of the database can't be used to sign in.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path

SESSION_DAYS = 30
INVITE_HOURS = 48  # a Telegram link works this long, then the CA copies a fresh one
MIN_PASSWORD = 8
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
                                  pw_hash TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                                     expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS clients (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
                                    name TEXT NOT NULL, kind TEXT NOT NULL, created REAL NOT NULL);
-- Telegram: a one-time invite per person to ask; the chat it linked; which message went to which case
CREATE TABLE IF NOT EXISTS invites (token TEXT PRIMARY KEY, client_id INTEGER NOT NULL, person TEXT NOT NULL,
                                    label TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS links (client_id INTEGER NOT NULL, person TEXT NOT NULL, chat_id TEXT NOT NULL,
                                  label TEXT NOT NULL, linked REAL NOT NULL, PRIMARY KEY (client_id, person));
-- a CA's team, by the email the person signs in with: an assistant works every client; an owner sees one, read-only
CREATE TABLE IF NOT EXISTS members (ca_id INTEGER NOT NULL REFERENCES users(id), email TEXT NOT NULL, role TEXT NOT NULL,
                                    client_id INTEGER, added REAL NOT NULL, PRIMARY KEY (ca_id, email));
CREATE TABLE IF NOT EXISTS sent (chat_id TEXT NOT NULL, message_id INTEGER NOT NULL, client_id INTEGER NOT NULL,
                                 case_id TEXT NOT NULL, PRIMARY KEY (chat_id, message_id));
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
            if "created" not in {r[1] for r in self.conn.execute("PRAGMA table_info(invites)")}:  # older databases
                self.conn.execute("ALTER TABLE invites ADD COLUMN created REAL NOT NULL DEFAULT 0")

    def _one(self, sql: str, *args) -> sqlite3.Row | None:
        with self.lock:
            return self.conn.execute(sql, args).fetchone()

    def _write(self, sql: str, *args) -> int:
        with self.lock, self.conn:
            return self.conn.execute(sql, args).lastrowid

    # --- users and sessions ---------------------------------------------------------------------------------
    def check_sign_up(self, email: str, name: str, password: str, code: str = "") -> None:
        """The sign-up rules, before any account is made. `code` must be one of the server's invite codes
        (SIGNUP_CODES, comma-separated) when it has any."""
        codes = [c.strip() for c in os.environ.get("SIGNUP_CODES", "").split(",") if c.strip()]
        invited = self._one("SELECT 1 FROM members WHERE email = ?", email.strip().lower()) is not None
        if codes and not invited and not any(hmac.compare_digest(code.strip(), c) for c in codes):
            raise AccountError("Sign-up needs an invite code. Ask the Vouchsafe team for one.")
        email = email.strip().lower()
        if not EMAIL.match(email):
            raise AccountError("Enter a valid email address.")
        if not name.strip():
            raise AccountError("Enter your name.")
        if len(password) < MIN_PASSWORD:
            raise AccountError(f"Use a password of at least {MIN_PASSWORD} characters.")

    def user_id(self, email: str) -> int | None:
        row = self._one("SELECT id FROM users WHERE email = ?", email.strip().lower())
        return row["id"] if row else None

    def sign_up(self, email: str, name: str, password: str, code: str = "") -> int:
        self.check_sign_up(email, name, password, code)
        email = email.strip().lower()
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

    def add_visitor(self, name: str) -> int:
        """A demo visitor: no email of theirs and no password, so only its session cookie signs it in."""
        return self._write("INSERT INTO users (email, name, pw_hash, created) VALUES (?, ?, ?, ?)",
                           f"visitor-{secrets.token_hex(8)}@demo.invalid", name, "!", time.time())

    def drop_user(self, user_id: int) -> None:
        """A user, their sessions, their clients and those clients' Telegram links, gone. Ids are never reused
        (AUTOINCREMENT), so nothing left over for a dropped client can reach a new one."""
        with self.lock, self.conn:
            ids = [r[0] for r in self.conn.execute("SELECT id FROM clients WHERE user_id = ?", (user_id,))]
            for table in ("invites", "links", "sent"):
                self.conn.executemany(f"DELETE FROM {table} WHERE client_id = ?", [(i,) for i in ids])
            self.conn.execute("DELETE FROM clients WHERE user_id = ?", (user_id,))
            self.conn.execute("DELETE FROM members WHERE ca_id = ?", (user_id,))
            self.conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            self.conn.execute("DELETE FROM users WHERE id = ?", (user_id,))

    def end_session(self, token: str | None) -> None:
        if token:
            self._write("DELETE FROM sessions WHERE token_hash = ?", _token_hash(token))

    # --- clients ---------------------------------------------------------------------------------------------
    def add_client(self, user_id: int, name: str, kind: str) -> int:
        return self._write("INSERT INTO clients (user_id, name, kind, created) VALUES (?, ?, ?, ?)",
                           user_id, name, kind, time.time())

    # A client this user can open: their own (role "ca"), or a CA's who added their email to the team.
    _TEAM = ("SELECT c.id, c.name, c.kind, m.role FROM clients c JOIN members m ON m.ca_id = c.user_id "
             "JOIN users u ON u.email = m.email WHERE u.id = ? AND (m.client_id IS NULL OR m.client_id = c.id)")

    def clients_of(self, user_id: int) -> list[dict]:
        with self.lock:
            rows = self.conn.execute(f"SELECT id, name, kind, 'ca' AS role FROM clients WHERE user_id = ? "
                                     f"UNION {self._TEAM} ORDER BY id", (user_id, user_id)).fetchall()
        return [dict(r) for r in rows]

    def client_by_id(self, client_id: int) -> dict | None:
        """For routing an incoming message (no CA is signed in then). Never expose this through the API."""
        row = self._one("SELECT id, name, kind FROM clients WHERE id = ?", client_id)
        return dict(row) if row else None

    def client_of(self, user_id: int, client_id: int) -> dict | None:
        """The client only if it belongs to this CA; another CA's client looks the same as a missing one."""
        row = (self._one("SELECT id, name, kind, 'ca' AS role FROM clients WHERE id = ? AND user_id = ?", client_id, user_id)
               or self._one(f"{self._TEAM} AND c.id = ?", user_id, client_id))
        return dict(row) if row else None

    # --- the CA's team --------------------------------------------------------------------------------------
    def add_member(self, ca_id: int, email: str, role: str, client_id: int | None = None) -> None:
        """An assistant works every client but cannot approve; an owner sees one client and changes nothing."""
        email = email.strip().lower()
        if not EMAIL.match(email):
            raise AccountError("Enter a valid email address.")
        if role not in ("assistant", "owner"):
            raise AccountError("Pick a role: assistant or owner.")
        me = self._one("SELECT email FROM users WHERE id = ?", ca_id)
        if me and me["email"] == email:
            raise AccountError("That is your own email.")
        if role == "owner" and self._one("SELECT 1 FROM clients WHERE id = ? AND user_id = ?", client_id, ca_id) is None:
            raise AccountError("Pick which of your clients this owner sees.")
        self._write("INSERT OR REPLACE INTO members (ca_id, email, role, client_id, added) VALUES (?, ?, ?, ?, ?)",
                    ca_id, email, role, client_id if role == "owner" else None, time.time())

    def members_of(self, ca_id: int) -> list[dict]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT m.email, m.role, m.client_id, c.name AS client, u.name, u.id IS NOT NULL AS joined "
                "FROM members m LEFT JOIN users u ON u.email = m.email LEFT JOIN clients c ON c.id = m.client_id "
                "WHERE m.ca_id = ? ORDER BY m.added", (ca_id,)).fetchall()
        return [{**dict(r), "joined": bool(r["joined"])} for r in rows]

    def remove_member(self, ca_id: int, email: str) -> None:
        self._write("DELETE FROM members WHERE ca_id = ? AND email = ?", ca_id, email.strip().lower())


    # --- Telegram links ---------------------------------------------------------------------------------------
    def invite(self, client_id: int, person: str, label: str) -> str:
        """The start-link token for this person: the same one until it is used or INVITE_HOURS pass, then a new one,
        so a link forwarded around or found later doesn't work. Telegram allows A-Z a-z 0-9 _ -."""
        fresh = time.time() - INVITE_HOURS * 3600
        row = self._one("SELECT token FROM invites WHERE client_id = ? AND person = ? AND created > ?",
                        client_id, person, fresh)
        if row:
            return row["token"]
        token = secrets.token_urlsafe(16)
        with self.lock, self.conn:
            self.conn.execute("DELETE FROM invites WHERE client_id = ? AND person = ?", (client_id, person))
            self.conn.execute("INSERT INTO invites (token, client_id, person, label, created) VALUES (?, ?, ?, ?, ?)",
                              (token, client_id, person, label, time.time()))
        return token

    def link(self, token: str, chat_id: str) -> dict | None:
        """Use an invite: this chat now speaks for that person. None if the token is unknown, used or too old."""
        with self.lock, self.conn:
            row = self.conn.execute("SELECT client_id, person, label FROM invites WHERE token = ? AND created > ?",
                                    (token, time.time() - INVITE_HOURS * 3600)).fetchone()
            self.conn.execute("DELETE FROM invites WHERE token = ?", (token,))
            if row is None:
                return None
            self.conn.execute("INSERT OR REPLACE INTO links (client_id, person, chat_id, label, linked) "
                              "VALUES (?, ?, ?, ?, ?)", (row["client_id"], row["person"], chat_id, row["label"], time.time()))
        return dict(row)

    def unlink(self, client_id: int, person: str) -> None:
        """This person's chat gets nothing more for this client (a lost phone, the wrong person tapped the link)."""
        self._write("DELETE FROM links WHERE client_id = ? AND person = ?", client_id, person)

    def chat_for(self, client_id: int, person: str) -> str | None:
        row = self._one("SELECT chat_id FROM links WHERE client_id = ? AND person = ?", client_id, person)
        return row["chat_id"] if row else None

    def linked(self, client_id: int) -> dict[str, str]:
        with self.lock:
            rows = self.conn.execute("SELECT person, chat_id FROM links WHERE client_id = ?", (client_id,)).fetchall()
        return {r["person"]: r["chat_id"] for r in rows}

    def roles_of(self, chat_id: str) -> list[dict]:
        """Every (client, person) this chat speaks for: one phone can be a shop's staff and another's supplier."""
        with self.lock:
            rows = self.conn.execute("SELECT client_id, person, label FROM links WHERE chat_id = ?", (chat_id,)).fetchall()
        return [dict(r) for r in rows]

    def remember_sent(self, chat_id: str, message_ids: list[int], client_id: int, case_id: str) -> None:
        with self.lock, self.conn:
            self.conn.executemany("INSERT OR REPLACE INTO sent (chat_id, message_id, client_id, case_id) VALUES (?, ?, ?, ?)",
                                  [(chat_id, m, client_id, case_id) for m in message_ids])

    def case_of_message(self, chat_id: str, message_id: int) -> dict | None:
        row = self._one("SELECT client_id, case_id FROM sent WHERE chat_id = ? AND message_id = ?", chat_id, message_id)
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
