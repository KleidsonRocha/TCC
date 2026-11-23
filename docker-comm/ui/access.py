"""Streamlit login and account administration (all identity state stays server-side)."""
from __future__ import annotations

import os
import sqlite3

import streamlit as st

from ui.auth_store import AuthStore, LOGIN_ERROR, ROLES, User


def store() -> AuthStore:
    return AuthStore(
        os.getenv("STREAMLIT_AUTH_DB", "/data/ui-auth/users.sqlite3"),
        lifetime=int(os.getenv("STREAMLIT_AUTH_SESSION_SECONDS", "28800")),
        idle=int(os.getenv("STREAMLIT_AUTH_IDLE_SECONDS", "1800")),
    )


def require_permission(permission: str | None = None, *, touch: bool = True) -> User:
    # Called before outbound requests as well as before rendering protected pages.
    return store().authorize(st.session_state.get("_ui_token", ""), permission, touch=touch)


def clear_state() -> None:
    for key in list(st.session_state):
        del st.session_state[key]


def login_screen() -> User:
    try:
        return require_permission()
    except PermissionError:
        if st.session_state.get("_ui_token"):
            clear_state()
    st.title("Atendimento Autopeças")
    st.write("Entre com sua conta para acessar o atendimento.")
    with st.form("ui_login", clear_on_submit=True):
        username = st.text_input("Usuário", max_chars=64)
        password = st.text_input("Senha", type="password", max_chars=256)
        submitted = st.form_submit_button("Entrar", type="primary")
    if submitted:
        token = store().login(username, password)
        if token:
            clear_state()
            st.session_state["_ui_token"] = token
            st.rerun()
        st.error(LOGIN_ERROR)
    st.stop()


@st.fragment(run_every="30s")
def session_watch() -> None:
    # Do not extend idle time just because the browser is still open.
    try:
        require_permission(touch=False)
    except PermissionError:
        clear_state()
        st.rerun()
    except (OSError, sqlite3.Error, ValueError):
        clear_state()
        st.rerun()


def account_sidebar(user: User) -> None:
    with st.sidebar:
        st.caption(f"Conectado: {user.username} ({user.role})")
        if st.button("Sair", key="ui_logout", use_container_width=True):
            store().logout(st.session_state.get("_ui_token", ""))
            clear_state()
            st.rerun()


def render_users() -> None:
    require_permission("users")
    auth = store()
    token = st.session_state["_ui_token"]
    st.subheader("Usuários da interface")
    if st.session_state.pop("_ui_user_saved", False):
        st.success("Usuário atualizado. As sessões anteriores dessa conta foram encerradas.")
    st.dataframe(auth.list_users(token), hide_index=True, use_container_width=True)
    st.caption("Operador: conversa. Revisor: conversa e revisão. Administrador: todas as áreas e gestão de usuários.")
    st.write("Para editar uma conta, informe o mesmo usuário. Alterações revogam as sessões da conta editada.")
    with st.form("manage_ui_user", clear_on_submit=True):
        username = st.text_input("Usuário a criar ou alterar", max_chars=64)
        role = st.selectbox("Perfil", list(ROLES), index=0)
        active = st.checkbox("Conta ativa", value=True)
        password = st.text_input("Nova senha (deixe vazia para manter a atual)", type="password", max_chars=256)
        confirmation = st.text_input("Confirme a nova senha", type="password", max_chars=256)
        actor_password = st.text_input("Sua senha de administrador", type="password", max_chars=256)
        save = st.form_submit_button("Salvar usuário", type="primary")
    if save:
        if password != confirmation:
            st.error("As senhas não coincidem.")
        else:
            try:
                auth.save_user(token, actor_password, username, role, active, password)
                st.session_state["_ui_user_saved"] = True
                st.rerun()
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))
    with st.expander("Eventos recentes de acesso e administração"):
        st.dataframe(auth.audit(token), hide_index=True, use_container_width=True)


def service_error() -> None:
    st.error("O controle de acesso está indisponível. Contate o administrador.")
    st.stop()
