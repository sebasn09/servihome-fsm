"""Queries for accounts and their audit records. The caller manages the transaction."""

from collections.abc import Collection, Sequence

from sqlalchemy import Row, Select, select
from sqlalchemy.orm import Session

from app.models import AccountAction, AccountEvent, User, UserCredential


def add(session: Session, user: User) -> None:
    session.add(user)
    # The audit record needs the ID, which the database assigns.
    session.flush()


def add_event(
    session: Session, *, actor_id: int | None, account_id: int, action: AccountAction
) -> None:
    """Add an audit record. There are no functions to change or delete them."""
    session.add(AccountEvent(actor_id=actor_id, account_id=account_id, action=action))
    session.flush()


def find(session: Session, *, roles: Collection[str] | None) -> Sequence[Row]:
    """Return the accounts with those roles, or all of them with None."""
    return session.execute(_select_accounts(roles).order_by(User.id)).all()


def get(session: Session, user_id: int, *, roles: Collection[str] | None) -> Row | None:
    """Return an account. One with another role is the same as one that does not exist."""
    return session.execute(_select_accounts(roles).where(User.id == user_id)).one_or_none()


def get_user(session: Session, user_id: int, *, roles: Collection[str] | None) -> User | None:
    """Return a user to change it, with the same visibility as get()."""
    query = select(User).where(User.id == user_id)
    if roles is not None:
        query = query.where(User.role.in_(roles))
    return session.scalars(query).one_or_none()


def exists_another_active(session: Session, user_id: int, *, role: str) -> bool:
    """Whether another active account has that role."""
    query = select(User.id).where(User.role == role, User.is_active, User.id != user_id)
    return session.scalars(query.limit(1)).first() is not None


def _select_accounts(roles: Collection[str] | None) -> Select:
    # The columns are chosen one by one, so the password hash is never read.
    query = select(
        User.id,
        User.name,
        User.role,
        User.is_active,
        UserCredential.username,
        User.created_at,
        User.updated_at,
    ).outerjoin(UserCredential, UserCredential.user_id == User.id)
    return query if roles is None else query.where(User.role.in_(roles))
