"""Run with python -m ui.manage_users. Passwords are read from the terminal only."""
import argparse
import getpass
import os
import sqlite3
import sys
from pathlib import Path

from ui.auth_store import AuthStore


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="Provisionamento local de contas Streamlit")
    parser.add_argument("command", choices=["bootstrap-admin", "reset-password", "backup"])
    parser.add_argument("--username")
    parser.add_argument("--output")
    args = parser.parse_args()
    db_path = Path(os.getenv("STREAMLIT_AUTH_DB", "/data/ui-auth/users.sqlite3"))
    if args.command == "backup":
        if not args.output or not db_path.is_file():
            parser.error("Informe --output e confira se o banco de usuários já existe.")
        destination = Path(args.output)
        if destination.exists() or destination.resolve() == db_path.resolve():
            parser.error("Use um caminho novo para o backup.")
        with sqlite3.connect(db_path) as source, sqlite3.connect(destination) as target:
            source.backup(target)
        print("Backup consistente concluído. Proteja esse arquivo como credencial.")
        return
    if not args.username:
        parser.error("Informe --username.")
    if not sys.stdin.isatty():
        parser.error("Use um terminal interativo, sem -T, para não expor a senha na entrada.")
    password = getpass.getpass("Nova senha (mínimo 15 caracteres): ")
    if password != getpass.getpass("Confirme a senha: "):
        parser.error("As senhas não coincidem.")
    store = AuthStore(db_path)
    try:
        if args.command == "bootstrap-admin":
            store.bootstrap_admin(args.username, password)
        else:
            store.reset_password_locally(args.username, password)
    except ValueError as exc:
        parser.error(str(exc))
    print("Conta atualizada. Nenhuma senha foi exibida ou gravada em texto puro.")


if __name__ == "__main__":
    main()
