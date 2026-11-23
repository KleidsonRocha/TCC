import hashlib
import pytest

from ui import auth_store
from ui.auth_store import AuthStore, verify_password


PASSWORD = "uma frase longa para teste 123"
OTHER = "outra frase longa para teste 456"


@pytest.fixture
def auth(tmp_path):
    store = AuthStore(tmp_path / "accounts" / "users.sqlite3", lifetime=600, idle=120)
    store.bootstrap_admin("Admin", PASSWORD)
    return store


def admin_token(auth):
    token = auth.login("admin", PASSWORD)
    assert token
    return token


def test_password_and_tokens_are_not_stored_in_plaintext(auth):
    token = admin_token(auth)
    with auth.db() as db:
        row = db.execute("SELECT password FROM users").fetchone()[0]
        saved = db.execute("SELECT token_hash FROM sessions").fetchone()[0]
    assert PASSWORD not in row
    assert verify_password(PASSWORD, row)
    assert not verify_password(OTHER, row)
    assert saved == hashlib.sha256(token.encode()).hexdigest()
    assert token != saved
    with pytest.raises(ValueError):
        auth.bootstrap_admin("outro", PASSWORD)


def test_permissions_and_persistence(auth):
    token = admin_token(auth)
    auth.save_user(token, PASSWORD, "vendedor", "operator", True, OTHER)
    auth.save_user(token, PASSWORD, "revisor", "reviewer", True, OTHER)
    other = AuthStore(auth.path, lifetime=600, idle=120)
    operator = other.login("VENDEDOR", OTHER)
    reviewer = other.login("revisor", OTHER)
    assert other.authorize(operator, "chat").username == "vendedor"
    assert other.authorize(reviewer, "review").role == "reviewer"
    for permission in ["review", "usage", "users"]:
        with pytest.raises(PermissionError):
            other.authorize(operator, permission)
    with pytest.raises(PermissionError):
        other.save_user(operator, OTHER, "hacker", "admin", True, OTHER)
    with pytest.raises(PermissionError):
        other.list_users(operator)
    with pytest.raises(PermissionError):
        other.save_user(token, OTHER, "hacker", "admin", True, OTHER)


def test_disable_reset_and_role_change_revoke_sessions(auth):
    token = admin_token(auth)
    auth.save_user(token, PASSWORD, "revisor", "reviewer", True, OTHER)
    one, two = auth.login("revisor", OTHER), auth.login("revisor", OTHER)
    auth.save_user(token, PASSWORD, "revisor", "reviewer", False)
    assert auth.login("revisor", OTHER) is None
    for session in [one, two]:
        with pytest.raises(PermissionError):
            auth.authorize(session)
    auth.save_user(token, PASSWORD, "revisor", "reviewer", True, PASSWORD)
    old = auth.login("revisor", PASSWORD)
    auth.save_user(token, PASSWORD, "revisor", "operator", True)
    with pytest.raises(PermissionError):
        auth.authorize(old)
    old = auth.login("revisor", PASSWORD)
    auth.reset_password_locally("revisor", OTHER)
    with pytest.raises(PermissionError):
        auth.authorize(old)
    assert auth.login("revisor", PASSWORD) is None
    assert auth.login("revisor", OTHER)


def test_last_admin_cannot_be_disabled_or_demoted(auth):
    token = admin_token(auth)
    for role, active in [("admin", False), ("operator", True)]:
        with pytest.raises(ValueError, match="administrador ativo"):
            auth.save_user(token, PASSWORD, "admin", role, active)
    assert auth.authorize(token, "users")


def test_lockout_survives_new_store_and_expires(auth, monkeypatch):
    now = [10000.0]
    monkeypatch.setattr(auth_store.time, "time", lambda: now[0])
    for _ in range(5):
        assert auth.login("admin", OTHER) is None
    assert AuthStore(auth.path).login("admin", PASSWORD) is None
    now[0] += 901
    assert auth.login("admin", PASSWORD)
    assert auth.login("missing", PASSWORD) is None


def test_idle_absolute_expiry_and_logout(auth, monkeypatch):
    now = [10000.0]
    monkeypatch.setattr(auth_store.time, "time", lambda: now[0])
    token = admin_token(auth)
    now[0] += 110
    auth.authorize(token, touch=False)
    now[0] += 11
    with pytest.raises(PermissionError):
        auth.authorize(token)
    token = admin_token(auth)
    for _ in range(7):
        now[0] += 90
        if now[0] < 10721:
            auth.authorize(token)
    with pytest.raises(PermissionError):
        auth.authorize(token)
    token = admin_token(auth)
    auth.logout(token)
    with pytest.raises(PermissionError):
        auth.authorize(token)


def test_invalid_accounts_and_password_policy(auth):
    token = admin_token(auth)
    for username, password, role in [("x';--", OTHER, "operator"), ("abc", "short", "admin"), ("abc", OTHER, "root")]:
        with pytest.raises(ValueError):
            auth.save_user(token, PASSWORD, username, role, True, password)
    assert len(auth.list_users(token)) == 1
    assert all("password" not in row for row in auth.audit(token))


def test_requests_reject_unauthenticated_users_before_http(monkeypatch):
    from ui import streamlit_app

    def deny(*args, **kwargs):
        raise PermissionError("denied")

    def no_http(*args, **kwargs):
        pytest.fail("Unauthenticated request reached HTTP client")

    monkeypatch.setattr(streamlit_app.access, "require_permission", deny)
    monkeypatch.setattr(streamlit_app.httpx, "Client", no_http)
    for request in [lambda: streamlit_app._send_message(text="oi"),
                    lambda: streamlit_app._review_request("GET", "/review/conversations"),
                    streamlit_app._check_comm_health]:
        with pytest.raises(PermissionError):
            request()


def test_review_pins_actor_and_server_destination(monkeypatch):
    from types import SimpleNamespace
    import httpx
    from ui import streamlit_app

    captured = {}

    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def request(self, method, url, **kwargs):
            captured.update(url=url, **kwargs)
            return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(streamlit_app.access, "require_permission", lambda *a: auth_store.User("revisor", "reviewer"))
    monkeypatch.setattr(streamlit_app.st, "session_state", SimpleNamespace(review_api_url="http://attacker"))
    monkeypatch.setenv("REVIEW_API_URL", "http://docker-agent:8001")
    monkeypatch.setattr(streamlit_app.httpx, "Client", Client)
    payload = {"reviewed_by": "outra-pessoa"}
    streamlit_app._review_request("POST", "/review/example", payload=payload)
    assert captured["url"] == "http://docker-agent:8001/review/example"
    assert captured["json"]["reviewed_by"] == "revisor"
    assert payload["reviewed_by"] == "outra-pessoa"


def test_backup_cli_creates_consistent_copy_without_password_input(auth, tmp_path, monkeypatch):
    import sqlite3
    from ui import manage_users

    target = tmp_path / "private-backup.sqlite3"
    monkeypatch.setenv("STREAMLIT_AUTH_DB", str(auth.path))
    monkeypatch.setattr("sys.argv", ["manage_users", "backup", "--output", str(target)])
    monkeypatch.setattr(manage_users.getpass, "getpass", lambda *a: pytest.fail("Backup must not ask for passwords"))
    manage_users.main()
    with sqlite3.connect(target) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    with pytest.raises(SystemExit):
        manage_users.main()


def test_password_cli_refuses_non_interactive_input(monkeypatch):
    from types import SimpleNamespace
    from ui import manage_users

    monkeypatch.setattr("sys.argv", ["manage_users", "reset-password", "--username", "admin"])
    monkeypatch.setattr(manage_users.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    monkeypatch.setattr(manage_users.getpass, "getpass", lambda *a: pytest.fail("Must refuse before reading password"))
    with pytest.raises(SystemExit):
        manage_users.main()
