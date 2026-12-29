"""Integration tests for the database foundation. All the data is fictional."""

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import CheckConstraint, Engine, MetaData, inspect, select, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.core.database import DEVELOPMENT_DATABASE, create_database_engine, sqlite_url
from app.models import (
    AccountAction,
    AccountEvent,
    Base,
    Customer,
    OrderHistory,
    ServiceOrder,
    User,
    UserCredential,
    UserSession,
)

INITIAL_REVISION = "36ea922a0e71"
INITIAL_TABLES = {"customers", "users", "service_orders", "order_history"}
AUTHENTICATION_REVISION = "6e27a0789fee"
AUTHENTICATION_TABLES = INITIAL_TABLES | {"user_credentials", "user_sessions"}
TABLES = AUTHENTICATION_TABLES | {"account_events"}
MISSING_ID = 999


def make_customer(**values: Any) -> Customer:
    return Customer(**{"name": "Fictional Customer", "phone": "000-0000"} | values)


def make_user(**values: Any) -> User:
    return User(**{"name": "Fictional Technician", "role": "test-role", "is_active": True} | values)


def make_order(**values: Any) -> ServiceOrder:
    """Build an order with only its required values. Formats and valid values are still TBD."""
    defaults = {
        "order_number": "TEST-1",
        "customer_name": "Fictional Customer",
        "contact_phone": "000-0000",
        "municipality": "Test Municipality",
        "original_address": "Calle 0 # 0-00",
        "normalized_address": "Cll 0 # 0-00",
        "service_category": "test-category",
        "description": "Fictional problem",
        "priority": "test-priority",
        "status": "test-status",
    }
    return ServiceOrder(**defaults | values)


def table_names(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_migration_creates_the_approved_tables(
    empty_engine: Engine, alembic_config: Config
) -> None:
    """TC-DB-001 and TC-DB-002: an empty database is migrated and has the approved tables."""
    assert table_names(empty_engine) == set()

    command.upgrade(alembic_config, "head")

    assert table_names(empty_engine) == TABLES


@pytest.mark.parametrize(
    "make_invalid_record",
    [
        pytest.param(lambda: make_order(customer_id=MISSING_ID), id="order-customer"),
        pytest.param(
            lambda: make_order(customer=make_customer(), technician_id=MISSING_ID),
            id="order-technician",
        ),
        pytest.param(
            lambda: OrderHistory(order_id=MISSING_ID, user=make_user(), action="test"),
            id="history-order",
        ),
        pytest.param(
            lambda: OrderHistory(
                service_order=make_order(customer=make_customer()),
                user_id=MISSING_ID,
                action="test",
            ),
            id="history-user",
        ),
    ],
)
def test_invalid_foreign_key_is_rejected(
    engine: Engine, make_invalid_record: Callable[[], Base]
) -> None:
    """TC-DB-003: a record cannot refer to another one that does not exist."""
    with Session(engine) as session:
        session.add(make_invalid_record())
        with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
            session.commit()


def test_duplicate_order_number_is_rejected(engine: Engine) -> None:
    """TC-DB-004: two orders cannot have the same identifier."""
    with Session(engine) as session:
        customer = make_customer()
        session.add(make_order(customer=customer))
        session.commit()

        session.add(make_order(customer=customer))
        with pytest.raises(IntegrityError, match="UNIQUE constraint failed"):
            session.commit()


def test_data_persists_across_connections(engine: Engine, database_path: Path) -> None:
    """TC-DB-005: saved data is available from a new engine and connection."""
    with Session(engine) as session:
        order = make_order(
            customer=make_customer(),
            technician=make_user(),
            scheduled_date=date(2030, 1, 15),
            scheduled_start_time=time(8, 30),
            estimated_duration=90,
        )
        entry = OrderHistory(
            service_order=order, user=order.technician, action="test", new_values={"priority": "á"}
        )
        session.add(entry)
        session.commit()
    engine.dispose()

    new_engine = create_database_engine(sqlite_url(database_path))
    try:
        with Session(new_engine) as session:
            saved = session.scalars(select(ServiceOrder)).one()
            assert saved.order_number == "TEST-1"
            assert saved.customer.name == "Fictional Customer"
            assert saved.technician is not None
            assert saved.technician.is_active is True
            assert saved.scheduled_date == date(2030, 1, 15)
            assert saved.scheduled_start_time == time(8, 30)
            assert saved.estimated_duration == 90
            assert saved.completion_notes is None
            assert saved.history_entries[0].new_values == {"priority": "á"}
            assert saved.history_entries[0].previous_values is None
    finally:
        new_engine.dispose()


def test_downgrade_and_upgrade(
    engine: Engine, alembic_config: Config, database_path: Path
) -> None:
    """TC-DB-006: the migration can be undone and applied again on an isolated database."""
    assert database_path != DEVELOPMENT_DATABASE

    command.downgrade(alembic_config, "base")
    assert table_names(engine) == set()

    command.upgrade(alembic_config, "head")
    assert table_names(engine) == TABLES


def test_migrations_match_the_models(engine: Engine, alembic_config: Config) -> None:
    """TC-DB-007: the migrated schema has no differences with the models."""
    command.check(alembic_config)

    # Compared here as well, so that the result does not depend on what Alembic detects.
    migrated = {
        (table, constraint["name"], constraint["sqltext"])
        for table in TABLES
        for constraint in inspect(engine).get_check_constraints(table)
    }
    defined = {
        (table.name, constraint.name, str(constraint.sqltext))
        for table in Base.metadata.tables.values()
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert migrated == defined


def test_foreign_keys_are_enabled_on_every_connection(engine: Engine) -> None:
    """TC-DB-008: simultaneous connections all enforce foreign keys."""
    with engine.connect() as first, engine.connect() as second:
        for connection in (first, second):
            assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1


def test_referenced_user_cannot_be_deleted(engine: Engine) -> None:
    """TC-DB-009: deleting a user does not silently remove the technician from an order."""
    with Session(engine) as session:
        technician = make_user()
        session.add(make_order(customer=make_customer(), technician=technician))
        session.commit()

        session.delete(technician)
        with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
            session.commit()


def test_audit_timestamps_are_stored_in_utc(engine: Engine) -> None:
    """TC-DB-010: timestamps are converted to UTC, and updated when the record changes."""
    local_time = datetime(2030, 1, 15, 20, 0, tzinfo=timezone(timedelta(hours=-5)))
    with Session(engine) as session:
        customer = make_customer(created_at=local_time, updated_at=local_time)
        session.add(customer)
        session.commit()

        stored = session.execute(text("SELECT created_at FROM customers")).scalar_one()
        assert stored.startswith("2030-01-16 01:00:00")
        assert customer.created_at == local_time
        assert customer.created_at.tzinfo is UTC

        before = datetime.now(UTC)
        customer.name = "Another Fictional Customer"
        session.commit()
        assert customer.created_at == local_time
        assert before <= customer.updated_at <= datetime.now(UTC)


def test_timestamp_without_time_zone_is_rejected(engine: Engine) -> None:
    """TC-DB-011: a timestamp without a time zone is ambiguous, so it is not saved."""
    with Session(engine) as session:
        session.add(make_customer(created_at=datetime(2030, 1, 15, 20, 0)))
        with pytest.raises(StatementError, match="need a time zone"):
            session.commit()


@pytest.mark.parametrize("duration", [None, 1, 90])
def test_empty_or_positive_duration_is_accepted(engine: Engine, duration: int | None) -> None:
    """TC-DB-012 and TC-DB-013: the duration can be empty, or greater than zero."""
    with Session(engine) as session:
        session.add(make_order(customer=make_customer(), estimated_duration=duration))
        session.commit()

        assert session.scalars(select(ServiceOrder.estimated_duration)).one() == duration


@pytest.mark.parametrize("duration", [0, -1])
def test_zero_or_negative_duration_is_rejected(engine: Engine, duration: int) -> None:
    """TC-DB-014 and TC-DB-015: the database rejects a duration that is not greater than zero."""
    with Session(engine) as session:
        session.add(make_order(customer=make_customer(), estimated_duration=duration))
        with pytest.raises(IntegrityError, match="ck_service_orders_estimated_duration_positive"):
            session.commit()


def make_credential(user: User, username: str) -> UserCredential:
    return UserCredential(user=user, username=username, password_hash="test-hash")


def read_tables(engine: Engine, names: set[str]) -> dict[str, list[Any]]:
    """Every value of some tables, as they are in the database."""
    metadata = MetaData()
    metadata.reflect(engine, only=sorted(names))
    with engine.connect() as connection:
        return {
            table.name: [tuple(row) for row in connection.execute(select(table).order_by(table.c.id))]
            for table in metadata.sorted_tables
        }


def test_authentication_migration_preserves_data(
    empty_engine: Engine, alembic_config: Config
) -> None:
    """TC-DB-016: existing records do not change, and existing users do not get credentials."""
    command.upgrade(alembic_config, INITIAL_REVISION)
    with Session(empty_engine) as session, session.begin():
        order = make_order(customer=make_customer(), technician=make_user())
        session.add(OrderHistory(service_order=order, user=order.technician, action="test"))
        session.add(make_user(name="Another Fictional User", is_active=False))
    before = read_tables(empty_engine, INITIAL_TABLES)
    assert {name: len(rows) for name, rows in before.items()} == {
        "customers": 1,
        "users": 2,
        "service_orders": 1,
        "order_history": 1,
    }

    command.upgrade(alembic_config, "head")

    assert read_tables(empty_engine, INITIAL_TABLES) == before
    with Session(empty_engine) as session, session.begin():
        assert session.scalars(select(UserCredential)).all() == []
        assert session.scalars(select(UserSession)).all() == []
        session.add(make_credential(session.get_one(User, 1), "test-user"))

    command.downgrade(alembic_config, INITIAL_REVISION)

    assert table_names(empty_engine) == INITIAL_TABLES
    assert read_tables(empty_engine, INITIAL_TABLES) == before


@pytest.mark.parametrize("username", ["abc", "a" * 50, "test.user_1-x"])
def test_valid_username_is_accepted(engine: Engine, username: str) -> None:
    """TC-DB-017: the database accepts usernames with the approved characters and length."""
    with Session(engine) as session:
        session.add(make_credential(make_user(), username))
        session.commit()


@pytest.mark.parametrize(
    ("username", "constraint"),
    [
        pytest.param("ab", "username_length", id="short"),
        pytest.param("a" * 51, "username_length", id="long"),
        pytest.param("Test-user", "username_characters", id="uppercase"),
        pytest.param("ñandú", "username_characters", id="accents"),
        pytest.param("test user", "username_characters", id="space"),
        pytest.param("test@user", "username_characters", id="symbol"),
        pytest.param("test^user", "username_characters", id="caret"),
        pytest.param("test-user\0", "username_without_nul", id="nul"),
        pytest.param("test-user\0Ñ" + "x" * 50, "username_without_nul", id="text-after-nul"),
    ],
)
def test_invalid_username_is_rejected(engine: Engine, username: str, constraint: str) -> None:
    """TC-DB-018: the database rejects other usernames, without depending on the application."""
    with Session(engine) as session:
        session.add(make_credential(make_user(), username))
        with pytest.raises(IntegrityError, match=f"ck_user_credentials_{constraint}"):
            session.commit()


def test_usernames_and_tokens_are_unique(engine: Engine) -> None:
    """TC-DB-019: two users cannot share a username, and two sessions cannot share a token."""
    now = datetime.now(UTC)
    with Session(engine) as session:
        user = make_user()
        session.add(make_credential(user, "test-user"))
        session.add(UserSession(user=user, token_hash="test", last_activity_at=now, expires_at=now))
        session.commit()

        session.add(make_credential(make_user(), "test-user"))
        with pytest.raises(IntegrityError, match="UNIQUE.*user_credentials.username"):
            session.commit()
        session.rollback()

        session.add(UserSession(user=user, token_hash="test", last_activity_at=now, expires_at=now))
        with pytest.raises(IntegrityError, match="UNIQUE.*user_sessions.token_hash"):
            session.commit()


def read_schema_and_data(engine: Engine, names: set[str]) -> dict[str, tuple[str, list[Any]]]:
    """Definition and every value of some tables, as they are in the database."""
    metadata = MetaData()
    metadata.reflect(engine, only=sorted(names))
    definition = text("SELECT group_concat(sql, ';') FROM sqlite_master WHERE tbl_name = :name")
    with engine.connect() as connection:
        return {
            table.name: (
                connection.execute(definition, {"name": table.name}).scalar_one(),
                [
                    tuple(row)
                    for row in connection.execute(select(table).order_by(*table.primary_key))
                ],
            )
            for table in metadata.sorted_tables
        }


def test_account_events_migration_preserves_data(
    empty_engine: Engine, alembic_config: Config, database_path: Path
) -> None:
    """TC-DB-020: existing records and their relationships do not change, and no events are invented."""
    assert database_path != DEVELOPMENT_DATABASE
    command.upgrade(alembic_config, AUTHENTICATION_REVISION)
    now = datetime.now(UTC)
    with Session(empty_engine) as session, session.begin():
        administrator = make_user(name="Fictional Administrator", role="administrator")
        operator = make_user(name="Fictional Operator", role="administrative_operator")
        technician = make_user(role="field_technician")
        inactive = make_user(name="Inactive Technician", role="field_technician", is_active=False)
        session.add_all([make_credential(administrator, "test-admin"), inactive])
        session.add(make_credential(operator, "test-operator"))
        session.add(
            UserSession(user=operator, token_hash="test", last_activity_at=now, expires_at=now)
        )
        customer = make_customer(email="test@example.com")
        assigned = make_order(customer=customer, technician=technician)
        session.add(make_order(order_number="TEST-2", customer=customer))
        session.add(make_order(order_number="TEST-3", customer=make_customer(name="Another")))
        session.add(OrderHistory(service_order=assigned, user=operator, action="test"))
    before = read_schema_and_data(empty_engine, AUTHENTICATION_TABLES)
    assert {name: len(rows) for name, (_, rows) in before.items()} == {
        "customers": 2,
        "users": 4,
        "service_orders": 3,
        "order_history": 1,
        "user_credentials": 2,
        "user_sessions": 1,
    }

    command.upgrade(alembic_config, "head")

    assert table_names(empty_engine) == TABLES
    assert read_schema_and_data(empty_engine, AUTHENTICATION_TABLES) == before
    with Session(empty_engine) as session, session.begin():
        assert session.execute(text("PRAGMA foreign_key_check")).all() == []
        assert session.scalars(select(AccountEvent)).all() == []
        order = session.scalars(select(ServiceOrder).filter_by(order_number="TEST-1")).one()
        assert order.technician.name == "Fictional Technician"
        assert [entry.user.name for entry in order.history_entries] == ["Fictional Operator"]
        session.add(AccountEvent(account=order.technician, action=AccountAction.CREATED))

    command.downgrade(alembic_config, AUTHENTICATION_REVISION)

    # Only the audit records are lost.
    assert table_names(empty_engine) == AUTHENTICATION_TABLES
    assert read_schema_and_data(empty_engine, AUTHENTICATION_TABLES) == before


def test_valid_account_events_are_accepted(engine: Engine) -> None:
    """TC-DB-021: the database accepts the six approved actions, with or without an actor."""
    actions = [
        "created",
        "deactivated",
        "reactivated",
        "changed_to_administrator",
        "changed_to_administrative_operator",
        "password_reset",
    ]
    assert list(AccountAction) == actions
    with Session(engine) as session:
        actor, account = make_user(), make_user()
        session.add_all(AccountEvent(account=account, action=action) for action in actions)
        session.add(AccountEvent(actor=actor, account=account, action="created"))
        session.commit()


@pytest.mark.parametrize(
    ("values", "error"),
    [
        pytest.param({"action": "deleted"}, "ck_account_events_action", id="action"),
        pytest.param({"action": "CREATED"}, "ck_account_events_action", id="uppercase"),
        pytest.param({"action": ""}, "ck_account_events_action", id="empty"),
        pytest.param({"action": "created\0other"}, "ck_account_events_action", id="nul"),
        pytest.param({"action": None}, "NOT NULL", id="no-action"),
        pytest.param({"account_id": None}, "NOT NULL", id="no-account"),
        pytest.param({"account_id": MISSING_ID}, "FOREIGN KEY", id="missing-account"),
        pytest.param({"actor_id": MISSING_ID}, "FOREIGN KEY", id="missing-actor"),
    ],
)
def test_invalid_account_event_is_rejected(
    engine: Engine, values: dict[str, Any], error: str
) -> None:
    """TC-DB-022: the database rejects other actions, and users who do not exist."""
    with Session(engine) as session:
        user = make_user()
        session.add(user)
        session.commit()
        session.add(AccountEvent(**{"account_id": user.id, "action": "created"} | values))
        with pytest.raises(IntegrityError, match=error):
            session.commit()


@pytest.mark.parametrize("position", ["actor", "account"])
def test_user_with_account_events_cannot_be_deleted(engine: Engine, position: str) -> None:
    """TC-DB-023: deleting a user cannot leave audit records without their actor or account."""
    with Session(engine) as session:
        users = {"actor": make_user(), "account": make_user()}
        session.add(AccountEvent(**users, action="created"))
        session.commit()

        session.delete(users[position])
        with pytest.raises(IntegrityError, match="FOREIGN KEY"):
            session.commit()
