"""Tests for the administrator commands. They use random passwords and an isolated database."""

import getpass
import secrets
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command as migrations
from alembic.config import Config
from sqlalchemy import Engine, event, select, text
from sqlalchemy.orm import Session

from app import cli
from app.core.security import verify_password
from app.models import AccountEvent, User, UserCredential, UserSession
from app.services import auth

Run = Callable[..., int]
pytestmark = pytest.mark.usefixtures("fast_hashing")


@pytest.fixture
def run(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Run:
    """Run a command with the isolated database, as if the texts were typed in a terminal."""

    def run_command(command: str, *visible: str, hidden: tuple[str, ...]) -> int:
        typed, secret = iter(visible), iter(hidden)
        monkeypatch.setattr(cli, "_require_terminal", lambda: None)
        monkeypatch.setattr("builtins.input", lambda _: next(typed))
        monkeypatch.setattr(getpass, "getpass", lambda _: next(secret))
        return cli.main([command], lambda: Session(engine))

    return run_command


def new_password() -> str:
    return secrets.token_urlsafe(20)


def add_sessions(engine: Engine, user_id: int, *tokens: str) -> None:
    now = datetime.now(UTC)
    with Session(engine) as session, session.begin():
        for token in tokens:
            values = {"last_activity_at": now, "expires_at": now + timedelta(hours=12)}
            session.add(UserSession(user_id=user_id, token_hash=token, **values))


def saved_credential(engine: Engine, username: str) -> tuple[int, str]:
    with Session(engine) as session:
        credential = session.scalars(
            select(UserCredential).where(UserCredential.username == username)
        ).one()
        return credential.user_id, credential.password_hash


def test_administrator_is_created(
    run: Run, engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-016-01: the command creates an active administrator, and never shows the password."""
    password = new_password()

    assert run("create-admin", " Ana Ficticia ", " Ana.Ficticia ", hidden=(password,) * 2) == 0

    with Session(engine) as session:
        credential = session.scalars(select(UserCredential)).one()
        user = credential.user
        assert (user.name, user.role, user.is_active) == ("Ana Ficticia", "administrator", True)
        assert credential.username == "ana.ficticia"
        assert verify_password(password, credential.password_hash)
        for table in ("users", "user_credentials"):
            assert password not in str(session.execute(text(f"SELECT * FROM {table}")).all())
    output = capsys.readouterr()
    assert password not in output.out + output.err


@pytest.mark.parametrize("username", ["ana.ficticia", "ANA.Ficticia"])
def test_repeated_username_is_rejected(
    run: Run, engine: Engine, capsys: pytest.CaptureFixture[str], username: str
) -> None:
    """TC-016-02: a username is unique, without a difference between uppercase and lowercase."""
    run("create-admin", "Ana Ficticia", "ana.ficticia", hidden=(new_password(),) * 2)
    before = saved_credential(engine, "ana.ficticia")

    assert run("create-admin", "Luis Inventado", username, hidden=(new_password(),) * 2) == 1

    output = capsys.readouterr()
    assert "already in use" in output.err
    assert "scrypt" not in output.out + output.err
    assert saved_credential(engine, "ana.ficticia") == before
    with Session(engine) as session:
        assert session.scalars(select(User.name)).all() == ["Ana Ficticia"]


@pytest.mark.parametrize(
    ("name", "username", "message"),
    [
        pytest.param("Ana Ficticia", "an", "between 3 and 50", id="short"),
        pytest.param("Ana Ficticia", "a" * 51, "between 3 and 50", id="long"),
        pytest.param("Ana Ficticia", "ana ficticia", "between 3 and 50", id="space"),
        pytest.param("Ana Ficticia", "aña.ficticia", "between 3 and 50", id="accent"),
        # The Kelvin sign becomes a normal "k" in lowercase.
        pytest.param("Ana Ficticia", "ana.\u212aelvin", "between 3 and 50", id="other-alphabet"),
        pytest.param("  ", "ana.ficticia", "name is required", id="name"),
    ],
)
def test_invalid_account_is_rejected(
    run: Run,
    engine: Engine,
    capsys: pytest.CaptureFixture[str],
    name: str,
    username: str,
    message: str,
) -> None:
    """TC-016-03: the application rejects names and usernames that are not valid."""
    assert run("create-admin", name, username, hidden=(new_password(),) * 2) == 1

    assert message in capsys.readouterr().err
    with Session(engine) as session:
        assert session.scalars(select(User)).all() == []


@pytest.mark.parametrize(
    ("passwords", "message"),
    [
        pytest.param(("frase corta",) * 2, "between 15 and 128", id="short"),
        pytest.param(("frase ficticia uno", "frase ficticia dos"), "are different", id="different"),
    ],
)
def test_invalid_password_saves_nothing(
    run: Run,
    engine: Engine,
    capsys: pytest.CaptureFixture[str],
    passwords: tuple[str, str],
    message: str,
) -> None:
    """TC-016-04: a password that is not valid, or was typed incorrectly, creates nothing."""
    assert run("create-admin", "Ana Ficticia", "ana.ficticia", hidden=passwords) == 1

    output = capsys.readouterr()
    assert message in output.err
    assert not any(password in output.out + output.err for password in passwords)
    with Session(engine) as session:
        assert session.scalars(select(User)).all() == []


def test_password_reset_ends_only_the_sessions_of_that_user(run: Run, engine: Engine) -> None:
    """TC-016-05: a reset replaces the password, and ends the sessions of that user only."""
    old, new = new_password(), new_password()
    run("create-admin", "Ana Ficticia", "ana.ficticia", hidden=(old, old))
    run("create-admin", "Luis Inventado", "luis.inventado", hidden=(old, old))
    ana, luis = (saved_credential(engine, name)[0] for name in ("ana.ficticia", "luis.inventado"))
    add_sessions(engine, ana, "ana-1", "ana-2")
    add_sessions(engine, luis, "luis-1")

    assert run("reset-password", "Ana.Ficticia", hidden=(new, new)) == 0

    password_hash = saved_credential(engine, "ana.ficticia")[1]
    assert verify_password(new, password_hash)
    assert not verify_password(old, password_hash)
    assert verify_password(old, saved_credential(engine, "luis.inventado")[1])
    with Session(engine) as session:
        assert session.scalars(select(UserSession.token_hash)).all() == ["luis-1"]


@pytest.mark.parametrize("statement", ["UPDATE user_credentials", "DELETE FROM user_sessions"])
def test_failed_reset_changes_nothing(
    run: Run, engine: Engine, capsys: pytest.CaptureFixture[str], statement: str
) -> None:
    """TC-016-06: the password and the sessions change together, or not at all."""
    old, new = new_password(), new_password()
    run("create-admin", "Ana Ficticia", "ana.ficticia", hidden=(old, old))
    before = saved_credential(engine, "ana.ficticia")
    add_sessions(engine, before[0], "ana-1")

    def fail(_connection, cursor, sql, *_) -> None:
        if sql.startswith(statement):
            # The change is made first, so the test also checks that it is undone.
            cursor.execute("DELETE FROM user_sessions")
            cursor.execute("INSERT INTO missing_table VALUES (1)")

    event.listen(engine, "before_cursor_execute", fail)
    try:
        assert run("reset-password", "ana.ficticia", hidden=(new, new)) == 1
    finally:
        event.remove(engine, "before_cursor_execute", fail)

    output = capsys.readouterr()
    assert "database is not available" in output.err
    assert "scrypt" not in output.out + output.err
    assert saved_credential(engine, "ana.ficticia") == before
    with Session(engine) as session:
        assert session.scalars(select(UserSession.token_hash)).all() == ["ana-1"]


@pytest.mark.parametrize("role", [None, "field_technician"])
def test_reset_needs_an_administrator(
    run: Run, engine: Engine, capsys: pytest.CaptureFixture[str], role: str | None
) -> None:
    """TC-016-07: a user who does not exist, or is not an administrator, cannot be changed."""
    if role:
        with Session(engine) as session, session.begin():
            user = User(name="Luis Inventado", role=role, is_active=True)
            session.add(UserCredential(user=user, username="luis.inventado", password_hash="test"))

    assert run("reset-password", "luis.inventado", hidden=(new_password(),) * 2) == 1

    assert "no administrator with that username" in capsys.readouterr().err
    if role:
        assert saved_credential(engine, "luis.inventado")[1] == "test"


def test_missing_tables_are_explained(
    empty_engine: Engine, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-016-08: a database that is not updated is explained, without showing the password hash."""
    password = new_password()
    typed = iter(["Ana Ficticia", "ana.ficticia"])
    monkeypatch.setattr(cli, "_require_terminal", lambda: None)
    monkeypatch.setattr("builtins.input", lambda _: next(typed))
    monkeypatch.setattr(getpass, "getpass", lambda _: password)

    assert cli.main(["create-admin"], lambda: Session(empty_engine)) == 1

    output = capsys.readouterr()
    assert "not updated" in output.err
    assert password not in output.out + output.err
    assert "scrypt" not in output.out + output.err


def test_commands_need_a_terminal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-016-09: nothing is requested when the input comes from a file or another program."""

    def unexpected(*_: object) -> str:
        raise AssertionError("Nothing should be requested")

    class Redirected:
        def isatty(self) -> bool:
            return False

    class Replaced:
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr("builtins.input", unexpected)
    monkeypatch.setattr(getpass, "getpass", unexpected)
    for command in ("create-admin", "reset-password"):
        redirected = Redirected()
        for stdin, original in ((redirected, redirected), (None, None), (Replaced(), Replaced())):
            monkeypatch.setattr(sys, "stdin", stdin)
            monkeypatch.setattr(sys, "__stdin__", original)
            assert cli.main([command], unexpected) == 1
            assert "interactive terminal" in capsys.readouterr().err


def test_password_is_never_visible(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-016-10: if the terminal cannot hide the password, the command stops before reading it."""

    class Visible:
        def readline(self, *_: object) -> str:
            raise AssertionError("The password should not be read")

        read = readline

    monkeypatch.setattr(cli, "_require_terminal", lambda: None)
    monkeypatch.setattr("builtins.input", lambda _: "ana.ficticia")
    # getpass uses its visible alternative when the input is not the original terminal.
    monkeypatch.setattr(getpass, "getpass", getpass.fallback_getpass)
    monkeypatch.setattr(sys, "stdin", Visible())

    def unexpected() -> Session:
        raise AssertionError("The database should not be used")

    assert cli.main(["reset-password"], unexpected) == 1
    assert "cannot hide the password" in capsys.readouterr().err


def test_password_is_not_an_argument(capsys: pytest.CaptureFixture[str]) -> None:
    """TC-016-11: other arguments are rejected, so a password cannot stay in the command history."""
    with pytest.raises(SystemExit) as error:
        cli.main(["create-admin", "--password", "x"])

    assert error.value.code == 2


def test_characters_in_two_halves_are_joined(monkeypatch: pytest.MonkeyPatch) -> None:
    """TC-016-12: Windows returns an emoji in two halves, and a browser sends only one character."""
    monkeypatch.setattr(getpass, "getpass", lambda _: "clave \ud83d\udd27")

    assert cli._read_hidden("") == "clave 🔧"


def test_canceled_command_changes_nothing(
    run: Run, engine: Engine, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-016-13: canceling with Ctrl+C ends the command without changes."""

    def cancel(_: str) -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_require_terminal", lambda: None)
    monkeypatch.setattr("builtins.input", cancel)

    assert cli.main(["create-admin"], lambda: Session(engine)) == 1
    assert "Canceled" in capsys.readouterr().err


def test_operator_is_created(run: Run, engine: Engine, capsys: pytest.CaptureFixture[str]) -> None:
    """TC-016-44: the command creates an active operator, who is never an administrator."""
    password = new_password()

    assert run("create-operator", "Olga Ficticia", "Olga.Ficticia", hidden=(password,) * 2) == 0

    with Session(engine) as session:
        credential = session.scalars(select(UserCredential)).one()
        user = credential.user
        assert (user.name, user.role, user.is_active) == (
            "Olga Ficticia",
            "administrative_operator",
            True,
        )
        assert credential.username == "olga.ficticia"
        assert verify_password(password, credential.password_hash)
    output = capsys.readouterr()
    assert "The administrative operator was created." in output.out
    assert password not in output.out + output.err


@pytest.mark.parametrize(
    ("username", "password", "message"),
    [
        pytest.param("ANA.ficticia", "frase inventada larga", "already in use", id="repeated"),
        pytest.param("ol", "frase inventada larga", "between 3 and 50", id="username"),
        pytest.param("olga.ficticia", "frase corta", "between 15 and 128", id="password"),
    ],
)
def test_invalid_operator_is_rejected(
    run: Run,
    engine: Engine,
    capsys: pytest.CaptureFixture[str],
    username: str,
    password: str,
    message: str,
) -> None:
    """TC-016-45: operators have the same rules as administrators, and share the usernames."""
    run("create-admin", "Ana Ficticia", "ana.ficticia", hidden=(new_password(),) * 2)

    assert run("create-operator", "Olga Ficticia", username, hidden=(password,) * 2) == 1

    assert message in capsys.readouterr().err
    with Session(engine) as session:
        assert session.scalars(select(User.role)).all() == ["administrator"]


@pytest.mark.parametrize("is_active", [True, False])
def test_operator_password_reset(
    run: Run, engine: Engine, capsys: pytest.CaptureFixture[str], is_active: bool
) -> None:
    """TC-016-46: a reset ends the sessions, but does not change the state or role of the account."""
    old, new = new_password(), new_password()
    run("create-operator", "Olga Ficticia", "olga.ficticia", hidden=(old, old))
    user_id = saved_credential(engine, "olga.ficticia")[0]
    add_sessions(engine, user_id, "olga-1")
    with Session(engine) as session, session.begin():
        session.get_one(User, user_id).is_active = is_active

    assert run("reset-password", "olga.ficticia", hidden=(new, new)) == 0

    assert verify_password(new, saved_credential(engine, "olga.ficticia")[1])
    assert "This does not deactivate the account." in capsys.readouterr().out
    with Session(engine) as session:
        assert session.scalars(select(UserSession)).all() == []
        user = session.get_one(User, user_id)
        assert (user.is_active, user.role) == (is_active, "administrative_operator")


def test_role_change_during_a_reset_changes_nothing(
    run: Run, engine: Engine, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-016-47: the role is checked again when the new password is saved."""
    old, new = new_password(), new_password()
    run("create-operator", "Olga Ficticia", "olga.ficticia", hidden=(old, old))
    before = saved_credential(engine, "olga.ficticia")
    hash_password = auth.hash_password

    def change_while_hashing(password: str) -> str:
        with Session(engine) as session, session.begin():
            session.get_one(User, before[0]).role = "field_technician"
        return hash_password(password)

    monkeypatch.setattr(auth, "hash_password", change_while_hashing)

    assert run("reset-password", "olga.ficticia", hidden=(new, new)) == 1

    assert "no administrative operator" in capsys.readouterr().err
    assert saved_credential(engine, "olga.ficticia") == before


def test_technician_accounts_cannot_be_created(capsys: pytest.CaptureFixture[str]) -> None:
    """TC-016-48: there is no command, and no argument, to create an account with another role."""
    for arguments in (["create-technician"], ["create-operator", "--role", "administrator"]):
        with pytest.raises(SystemExit) as error:
            cli.main(arguments)
        assert error.value.code == 2


def count_records(engine: Engine, *tables: str) -> list[int]:
    with Session(engine) as session:
        return [session.scalar(text(f"SELECT count(*) FROM {table}")) for table in tables]


@pytest.mark.parametrize("command", ["create-admin", "create-operator"])
def test_creation_is_recorded_once(run: Run, engine: Engine, command: str) -> None:
    """TC-016-60: each command adds one audit record without an actor, and a rejected one adds none."""
    password = new_password()
    start = datetime.now(UTC)

    assert run(command, "Ana Ficticia", "ana.ficticia", hidden=(password,) * 2) == 0

    user_id, password_hash = saved_credential(engine, "ana.ficticia")
    with Session(engine) as session:
        record = session.scalars(select(AccountEvent)).one()
        assert (record.actor_id, record.account_id, record.action) == (None, user_id, "created")
        assert start <= record.created_at <= datetime.now(UTC)
        saved = str(session.execute(text("SELECT * FROM account_events")).all())
    for value in (password, password_hash, "ana.ficticia"):
        assert value not in saved

    assert run(command, "Otra Ficticia", "ana.ficticia", hidden=(new_password(),) * 2) == 1
    assert run(command, "Otra Ficticia", "otra.ficticia", hidden=("short", "short")) == 1
    assert count_records(engine, "users", "user_credentials", "account_events") == [1, 1, 1]


@pytest.mark.parametrize("command", ["create-admin", "create-operator"])
@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO missing_table VALUES (1)",
        # An integrity error, as the one of a repeated username.
        "INSERT INTO account_events (account_id, action, created_at) VALUES (999, 'created', 0)",
    ],
    ids=["operational", "integrity"],
)
def test_failed_audit_undoes_the_creation(
    run: Run, engine: Engine, capsys: pytest.CaptureFixture[str], command: str, statement: str
) -> None:
    """TC-016-61: without the audit record nothing is saved, and the username is not blamed."""
    password = new_password()

    def fail(_connection, cursor, sql, *_) -> None:
        if sql.startswith("INSERT INTO account_events"):
            cursor.execute(statement)

    event.listen(engine, "before_cursor_execute", fail)
    try:
        assert run(command, "Ana Ficticia", "ana.ficticia", hidden=(password,) * 2) == 1
    finally:
        event.remove(engine, "before_cursor_execute", fail)

    output = capsys.readouterr()
    assert "database is not available" in output.err
    assert "already in use" not in output.err
    assert password not in output.out + output.err and "scrypt" not in output.out + output.err
    assert count_records(engine, "users", "user_credentials", "account_events") == [0, 0, 0]
    assert run(command, "Ana Ficticia", "ana.ficticia", hidden=(password,) * 2) == 0


@pytest.mark.parametrize("command", ["create-admin", "create-operator"])
def test_creation_before_the_migration(
    run: Run,
    engine: Engine,
    alembic_config: Config,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """TC-016-62: without the audit table nothing is saved, and the message explains the reason."""
    migrations.downgrade(alembic_config, "6e27a0789fee")
    capsys.readouterr()

    assert run(command, "Ana Ficticia", "ana.ficticia", hidden=(new_password(),) * 2) == 1

    output = capsys.readouterr()
    assert "not updated" in output.err
    assert "already in use" not in output.err
    assert count_records(engine, "users", "user_credentials") == [0, 0]


@pytest.mark.parametrize("command", ["create-admin", "create-operator"])
def test_reset_is_recorded_once(run: Run, engine: Engine, command: str) -> None:
    """TC-016-64: a reset adds one audit record without an actor, and a rejected one adds none."""
    old, new = new_password(), new_password()
    run(command, "Ana Ficticia", "ana.ficticia", hidden=(old, old))

    assert run("reset-password", "ana.ficticia", hidden=(new, new)) == 0

    user_id, password_hash = saved_credential(engine, "ana.ficticia")
    with Session(engine) as session:
        records = session.scalars(select(AccountEvent).order_by(AccountEvent.id)).all()
        assert [(item.actor_id, item.account_id, item.action) for item in records] == [
            (None, user_id, "created"),
            (None, user_id, "password_reset"),
        ]
        saved = str(session.execute(text("SELECT * FROM account_events")).all())
    for value in (old, new, password_hash):
        assert value not in saved

    assert run("reset-password", "otra.ficticia", hidden=(old, old)) == 1
    assert run("reset-password", "ana.ficticia", hidden=("short", "short")) == 1
    assert count_records(engine, "account_events") == [2]
    assert saved_credential(engine, "ana.ficticia") == (user_id, password_hash)


def test_failed_audit_undoes_the_reset(run: Run, engine: Engine) -> None:
    """TC-016-65: without its audit record, a reset changes neither the password nor the sessions."""
    old, new = new_password(), new_password()
    run("create-admin", "Ana Ficticia", "ana.ficticia", hidden=(old, old))
    before = saved_credential(engine, "ana.ficticia")
    add_sessions(engine, before[0], "ana-1")

    def fail(_connection, cursor, sql, *_) -> None:
        if sql.startswith("INSERT INTO account_events"):
            cursor.execute("INSERT INTO missing_table VALUES (1)")

    event.listen(engine, "before_cursor_execute", fail)
    try:
        assert run("reset-password", "ana.ficticia", hidden=(new, new)) == 1
    finally:
        event.remove(engine, "before_cursor_execute", fail)

    assert saved_credential(engine, "ana.ficticia") == before
    assert count_records(engine, "user_sessions", "account_events") == [1, 1]
    assert run("reset-password", "ana.ficticia", hidden=(new, new)) == 0


def test_busy_database_is_explained(
    run: Run, engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-016-66: a reset that cannot lock the database changes nothing, and explains the reason."""
    old, new = new_password(), new_password()
    run("create-admin", "Ana Ficticia", "ana.ficticia", hidden=(old, old))
    before = saved_credential(engine, "ana.ficticia")

    def do_not_wait(connection, _record, _proxy) -> None:
        connection.execute("PRAGMA busy_timeout = 0")

    event.listen(engine, "checkout", do_not_wait)
    try:
        with Session(engine) as other, other.begin():
            other.execute(text("BEGIN IMMEDIATE"))
            assert run("reset-password", "ana.ficticia", hidden=(new, new)) == 1
    finally:
        event.remove(engine, "checkout", do_not_wait)

    assert "The database is busy. Nothing was changed." in capsys.readouterr().err
    assert saved_credential(engine, "ana.ficticia") == before
    assert run("reset-password", "ana.ficticia", hidden=(new, new)) == 0
