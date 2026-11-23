from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

from ui.auth_store import AuthStore


PASSWORD = "uma frase longa para teste 123"
OTHER = "outra frase longa para teste 456"


def test_login_admin_and_logout_clear_private_state(tmp_path, monkeypatch):
    db = tmp_path / "users.sqlite3"
    monkeypatch.setenv("STREAMLIT_AUTH_DB", str(db))
    AuthStore(db).bootstrap_admin("admin", PASSWORD)
    calls = []

    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def get(self, url, **kwargs):
            calls.append(url)
            return httpx.Response(200, text="ok")

    monkeypatch.setattr(httpx, "Client", Client)
    at = AppTest.from_file(str(Path("ui/streamlit_app.py"))).run(timeout=15)
    assert not at.exception
    assert not calls
    assert not at.radio
    at.text_input[0].set_value("admin")
    at.text_input[1].set_value(PASSWORD)
    at.button[0].click().run(timeout=15)
    assert not at.exception
    assert at.radio[0].options == ["Conversa", "Uso", "Revisão de IA", "Usuários"]
    assert calls
    at.radio[0].set_value("Usuários").run(timeout=15)
    at.text_input[0].set_value("novo.operador")
    at.text_input[1].set_value(OTHER)
    at.text_input[2].set_value(OTHER)
    at.text_input[3].set_value(PASSWORD)
    next(button for button in at.button if button.label == "Salvar usuário").click().run(timeout=15)
    assert not at.exception
    assert not at.error
    assert AuthStore(db).login("novo.operador", OTHER)
    at.session_state["messages"] = [{"role": "user", "text": "private message"}]
    at.sidebar.button(key="ui_logout").click().run(timeout=15)
    assert not at.exception
    assert not at.radio
    assert "messages" not in at.session_state
    assert "_ui_token" not in at.session_state


def test_operator_cannot_open_admin_page_and_disable_requires_new_login(tmp_path, monkeypatch):
    db = tmp_path / "users.sqlite3"
    monkeypatch.setenv("STREAMLIT_AUTH_DB", str(db))
    auth = AuthStore(db)
    auth.bootstrap_admin("admin", PASSWORD)
    admin = auth.login("admin", PASSWORD)
    auth.save_user(admin, PASSWORD, "vendedor", "operator", True, OTHER)

    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def get(self, *args, **kwargs): return httpx.Response(200, text="ok")

    monkeypatch.setattr(httpx, "Client", Client)
    at = AppTest.from_file("ui/streamlit_app.py").run(timeout=15)
    at.text_input[0].set_value("vendedor")
    at.text_input[1].set_value(OTHER)
    at.button[0].click().run(timeout=15)
    assert not at.exception
    assert at.radio[0].options == ["Conversa"]
    assert at.radio[0].value == "Conversa"
    auth.save_user(admin, PASSWORD, "vendedor", "operator", False)
    at.run(timeout=15)
    assert not at.exception
    assert not at.radio


def test_unavailable_identity_storage_never_opens_interface(tmp_path, monkeypatch):
    parent = tmp_path / "not-a-directory"
    parent.write_text("blocked")
    monkeypatch.setenv("STREAMLIT_AUTH_DB", str(parent / "users.sqlite3"))
    at = AppTest.from_file("ui/streamlit_app.py").run(timeout=15)
    assert not at.exception
    assert not at.radio
    assert "controle de acesso está indisponível" in at.error[0].value
