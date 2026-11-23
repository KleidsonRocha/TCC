"""Local UI identities. API service keys never authenticate a browser user."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


ROLES = {"operator": {"chat"}, "reviewer": {"chat", "review"},
         "admin": {"chat", "review", "usage", "users"}}
ITERATIONS = 600_000
LOGIN_ERROR = "Usuário ou senha inválidos, ou acesso temporariamente bloqueado."


@dataclass(frozen=True)
class User:
    username: str
    role: str


def normalize_username(value: str) -> str:
    value = value.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", value):
        raise ValueError("Usuário: use 3 a 64 letras sem acento, números, ponto, hífen ou sublinhado.")
    return value


def password_hash(password: str) -> str:
    if not 15 <= len(password) <= 256:
        raise ValueError("A senha deve ter de 15 a 256 caracteres. Uma frase longa é permitida.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    if len(password) > 256:
        return False
    try:
        method, count, salt, expected = encoded.split("$")
        if method != "pbkdf2_sha256" or int(count) != ITERATIONS:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(count))
        return hmac.compare_digest(actual.hex(), expected)
    except (ValueError, TypeError):
        return False


# Same work for an unknown username; no shared plaintext password is installed.
DUMMY_HASH = f"pbkdf2_sha256${ITERATIONS}${'00' * 16}${'00' * 32}"


class AuthStore:
    def __init__(self, path: str | Path, *, lifetime: int = 28800, idle: int = 1800):
        self.path = Path(path)
        self.lifetime = max(60, min(lifetime, 86400))
        self.idle = max(60, min(idle, self.lifetime))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY, password TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin','reviewer','operator')),
                    active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY, username TEXT NOT NULL,
                    created REAL NOT NULL, touched REAL NOT NULL, expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS failures (username TEXT PRIMARY KEY,
                    count INTEGER NOT NULL, until REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY,
                    time REAL NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
                    target TEXT NOT NULL);
            """)
        if os.name != "nt":
            self.path.chmod(0o600)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _event(db, actor: str, action: str, target: str = "") -> None:
        db.execute("INSERT INTO events(time,actor,action,target) VALUES(?,?,?,?)",
                   (time.time(), actor, action, target))
        db.execute("DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT 2000)")

    def bootstrap_admin(self, username: str, password: str) -> None:
        username, encoded = normalize_username(username), password_hash(password)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
                raise ValueError("O primeiro administrador já foi criado. Use a interface ou reset-password.")
            db.execute("INSERT INTO users VALUES(?,?,?,1,?)", (username, encoded, "admin", time.time()))
            self._event(db, "local-cli", "bootstrap", username)

    def login(self, username: str, password: str) -> str | None:
        # Do not distinguish absent, disabled or locked accounts in the response.
        username = username.strip().lower()[:64]
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM failures WHERE until <= ?", (now,))
            global_failures = db.execute(
                "SELECT COUNT(*) FROM events WHERE action='login_failed' AND time>?", (now - 300,)
            ).fetchone()[0]
            failed = db.execute("SELECT count FROM failures WHERE username=?", (username,)).fetchone()
            if global_failures >= 120 or (failed and failed[0] >= 5):
                return None
            row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            valid = verify_password(password, row["password"] if row else DUMMY_HASH)
            if not row or not row["active"] or not valid:
                db.execute("INSERT INTO failures VALUES(?,1,?) ON CONFLICT(username) DO UPDATE SET count=count+1",
                           (username, now + 900))
                self._event(db, username, "login_failed")
                return None
            db.execute("DELETE FROM failures WHERE username=?", (username,))
            db.execute("DELETE FROM sessions WHERE expires<=? OR touched<=?", (now, now - self.idle))
            token = secrets.token_urlsafe(32)
            db.execute("INSERT INTO sessions VALUES(?,?,?,?,?)",
                       (self._digest(token), username, now, now, now + self.lifetime))
            self._event(db, username, "login")
            return token

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def _user(self, db, token: str, *, touch: bool = False) -> User:
        now = time.time()
        row = db.execute("""SELECT u.username,u.role,u.active,s.expires,s.touched
            FROM sessions s JOIN users u ON u.username=s.username WHERE token_hash=?""",
                         (self._digest(token),)).fetchone()
        if not row or not row["active"] or row["expires"] <= now or row["touched"] <= now - self.idle:
            raise PermissionError("Sessão encerrada. Entre novamente.")
        if touch:
            db.execute("UPDATE sessions SET touched=? WHERE token_hash=?", (now, self._digest(token)))
        return User(row["username"], row["role"])

    def authorize(self, token: str, permission: str | None = None, *, touch: bool = True) -> User:
        with self.db() as db:
            user = self._user(db, token, touch=touch)
            if permission and permission not in ROLES[user.role]:
                raise PermissionError("Seu perfil não permite esta operação.")
            return user

    def logout(self, token: str) -> None:
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (self._digest(token),))

    def save_user(self, token: str, actor_password: str, username: str, role: str,
                  active: bool, password: str = "") -> None:
        username = normalize_username(username)
        if role not in ROLES:
            raise ValueError("Perfil inválido.")
        encoded = password_hash(password) if password else None
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            actor = self._user(db, token)
            row = db.execute("SELECT password FROM users WHERE username=?", (actor.username,)).fetchone()
            if actor.role != "admin" or not verify_password(actor_password, row[0]):
                raise PermissionError("Confirme a senha do administrador autenticado.")
            previous = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            if previous and previous["role"] == "admin" and previous["active"] and (role != "admin" or not active):
                if db.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1").fetchone()[0] <= 1:
                    raise ValueError("Mantenha pelo menos um administrador ativo.")
            if previous:
                db.execute("UPDATE users SET role=?,active=?,password=? WHERE username=?",
                           (role, int(active), encoded or previous["password"], username))
                db.execute("DELETE FROM sessions WHERE username=?", (username,))
            else:
                if not encoded:
                    raise ValueError("Informe uma senha para criar o usuário.")
                db.execute("INSERT INTO users VALUES(?,?,?,?,?)", (username, encoded, role, int(active), time.time()))
            db.execute("DELETE FROM failures WHERE username=?", (username,))
            self._event(db, actor.username, "user_updated" if previous else "user_created", username)

    def reset_password_locally(self, username: str, password: str) -> None:
        username, encoded = normalize_username(username), password_hash(password)
        with self.db() as db:
            if not db.execute("UPDATE users SET password=? WHERE username=?", (encoded, username)).rowcount:
                raise ValueError("Usuário não encontrado.")
            db.execute("DELETE FROM sessions WHERE username=?", (username,))
            db.execute("DELETE FROM failures WHERE username=?", (username,))
            self._event(db, "local-cli", "password_reset", username)

    def list_users(self, token: str) -> list[dict]:
        with self.db() as db:
            if self._user(db, token).role != "admin":
                raise PermissionError("Acesso restrito ao administrador.")
            return [dict(r) for r in db.execute("SELECT username,role,active,created FROM users ORDER BY username")]

    def audit(self, token: str) -> list[dict]:
        self.authorize(token, "users")
        with self.db() as db:
            return [dict(r) for r in db.execute("SELECT time,actor,action,target FROM events ORDER BY id DESC LIMIT 100")]
