"""Queries for credentials and sessions."""

from collections.abc import Collection
from datetime import datetime

from sqlalchemy import Row, delete, insert, literal, select, update
from sqlalchemy.orm import Session

from app.models import User, UserCredential, UserSession
from app.models.base import UtcDateTime


def add_credential(session: Session, credential: UserCredential) -> None:
    session.add(credential)
    session.flush()


def get_credential(session: Session, username: str) -> UserCredential | None:
    return session.scalars(
        select(UserCredential).where(UserCredential.username == username)
    ).one_or_none()


def replace_password_hash(session: Session, user_id: int, password_hash: str) -> None:
    """Change the hash of a user, if they have credentials."""
    session.execute(
        update(UserCredential)
        .where(UserCredential.user_id == user_id)
        .values(password_hash=password_hash)
    )


def delete_user_sessions(session: Session, user_id: int) -> None:
    session.execute(delete(UserSession).where(UserSession.user_id == user_id))


def add_session(
    session: Session,
    *,
    user_id: int,
    password_hash: str,
    role: str,
    token_hash: str,
    now: datetime,
    expires_at: datetime,
) -> bool:
    """Save a session if the user is still active, with that same role and password hash.

    It is a single statement, so the account cannot change between the check and the insertion.
    """
    allowed = (
        select(
            literal(token_hash),
            User.id,
            literal(now, UtcDateTime),
            literal(now, UtcDateTime),
            literal(expires_at, UtcDateTime),
        )
        .join(UserCredential, UserCredential.user_id == User.id)
        .where(
            User.id == user_id,
            User.role == role,
            User.is_active,
            UserCredential.password_hash == password_hash,
        )
    )
    columns = ["token_hash", "user_id", "created_at", "last_activity_at", "expires_at"]
    result = session.execute(insert(UserSession.__table__).from_select(columns, allowed))
    return result.rowcount == 1


def find_session(
    session: Session,
    *,
    token_hash: str,
    roles: Collection[str],
    now: datetime,
    inactive_since: datetime,
) -> Row | None:
    """Find a session that has not ended, of an active user with one of those roles."""
    return session.execute(
        select(
            UserSession.id,
            UserSession.user_id,
            UserSession.last_activity_at,
            UserSession.expires_at,
            UserCredential.username,
            User.name,
            User.role,
        )
        .join(User, User.id == UserSession.user_id)
        .join(UserCredential, UserCredential.user_id == User.id)
        .where(
            UserSession.token_hash == token_hash,
            UserSession.expires_at > now,
            UserSession.last_activity_at > inactive_since,
            User.role.in_(roles),
            User.is_active,
        )
    ).one_or_none()


def update_activity(session: Session, session_id: int, now: datetime) -> None:
    session.execute(
        update(UserSession)
        .where(UserSession.id == session_id, UserSession.last_activity_at < now)
        .values(last_activity_at=now)
    )


def delete_ended_sessions(session: Session, *, now: datetime, inactive_since: datetime) -> None:
    session.execute(
        delete(UserSession).where(
            (UserSession.expires_at <= now) | (UserSession.last_activity_at <= inactive_since)
        )
    )


def delete_session(session: Session, token_hash: str) -> None:
    session.execute(delete(UserSession).where(UserSession.token_hash == token_hash))
