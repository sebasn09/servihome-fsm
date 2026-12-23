"""Local commands for administrator accounts.

    python -m app.cli create-admin
    python -m app.cli reset-password
"""

import argparse
import getpass
import sys
import warnings
from collections.abc import Callable, Sequence

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.services import auth
from app.services.passwords import MAX_LENGTH, MIN_LENGTH, InvalidPasswordError


class InputError(Exception):
    """The information cannot be requested safely, or is not consistent."""


def main(
    arguments: Sequence[str] | None = None, open_session: Callable[[], Session] = SessionLocal
) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Administrator accounts")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create-admin", help="create an administrator")
    commands.add_parser("reset-password", help="change a password and end the open sessions")
    command = parser.parse_args(arguments).command

    try:
        _require_terminal()
        if command == "create-admin":
            name = input("Name: ")
            username = input("Username: ")
            password = _read_new_password()
            with open_session() as session:
                auth.create_administrator(session, name=name, username=username, password=password)
            print("The administrator was created.")
        else:
            username = input("Username: ")
            password = _read_new_password()
            with open_session() as session:
                auth.reset_password(session, username=username, password=password)
            print("The password was changed, and the open sessions were ended.")
    except (InputError, InvalidPasswordError, auth.AccountError) as error:
        return _fail(str(error))
    except SQLAlchemyError:
        # The original error is not shown, because it can include the password hash.
        return _fail("The database is not available or not updated. See the instructions in README.md.")
    except (EOFError, KeyboardInterrupt):
        return _fail("Canceled. Nothing was changed.")
    return 0


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def _require_terminal() -> None:
    """Without a terminal, the password could be visible, or come from a file or another program."""
    if sys.stdin is not sys.__stdin__ or not (sys.stdin and sys.stdin.isatty()):
        raise InputError("Run this command directly in an interactive terminal, such as PowerShell.")


def _read_new_password() -> str:
    print(f"The password needs {MIN_LENGTH} to {MAX_LENGTH} characters. It is not shown.")
    password = _read_hidden("Password: ")
    if _read_hidden("Repeat the password: ") != password:
        raise InputError("The passwords are different. Nothing was changed.")
    return password


def _read_hidden(prompt: str) -> str:
    with warnings.catch_warnings():
        # getpass only warns before reading a visible password. As an error, it stops before reading.
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            password = getpass.getpass(prompt)
        except getpass.GetPassWarning:
            message = "This terminal cannot hide the password. Nothing was changed."
            raise InputError(message) from None
    # Windows returns some characters, such as emojis, in two halves.
    return password.encode("utf-16", "surrogatepass").decode("utf-16", "surrogatepass")


if __name__ == "__main__":
    sys.exit(main())
