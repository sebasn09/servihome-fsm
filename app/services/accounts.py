"""Accounts that a signed-in user can consult, create and change."""

from collections.abc import Sequence

from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.core.database import write_transaction
from app.core.security import unmatchable_hash
from app.models import AccountAction, User
from app.repositories import accounts, auth
from app.services.auth import SignedInUser, check_session
from app.services.permissions import Role, visible_account_roles

ROLE_ACTIONS = {
    Role.ADMINISTRATOR: AccountAction.CHANGED_TO_ADMINISTRATOR,
    Role.ADMINISTRATIVE_OPERATOR: AccountAction.CHANGED_TO_ADMINISTRATIVE_OPERATOR,
}


class AccountNotFoundError(Exception):
    """The account does not exist, or the user cannot see it."""


class AccountConflictError(Exception):
    """A rule prevents the change of this account. The message can be shown to the user."""


def list_accounts(session: Session, actor: SignedInUser) -> Sequence[Row]:
    """List the accounts that the user can see."""
    return accounts.find(session, roles=visible_account_roles(actor.role))


def get_account(session: Session, actor: SignedInUser, user_id: int) -> Row | None:
    """Return an account, or None if it does not exist or the user cannot see it."""
    return accounts.get(session, user_id, roles=visible_account_roles(actor.role))


def create_technician(session: Session, actor: SignedInUser, *, name: str) -> Row:
    """Create an active technician without credentials, who cannot sign in."""
    # The account and its audit record are saved together, or neither of them is.
    with write_transaction(session):
        check_session(session, actor)
        user = User(name=name, role=Role.FIELD_TECHNICIAN, is_active=True)
        accounts.add(session, user)
        accounts.add_event(
            session, actor_id=actor.id, account_id=user.id, action=AccountAction.CREATED
        )
        account = accounts.get(session, user.id, roles={Role.FIELD_TECHNICIAN})
        if account is None:
            # It cannot happen now. An error here undoes everything, instead of failing after saving.
            raise RuntimeError("The created account was not found")
        return account


def change_state(session: Session, actor: SignedInUser, user_id: int, *, is_active: bool) -> Row:
    """Deactivate or reactivate an account. Repeating its current state changes nothing."""
    with write_transaction(session):
        user = _get_account_to_change(session, actor, user_id)
        if user.is_active != is_active:
            if not is_active:
                _check_last_administrator(session, user)
            user.is_active = is_active
            # Also when reactivating: a password set while the account was inactive cannot work, nor
            # the old one of an account that was deactivated directly in the database.
            auth.replace_password_hash(session, user_id, unmatchable_hash())
            action = AccountAction.REACTIVATED if is_active else AccountAction.DEACTIVATED
            _finish_change(session, actor, user_id, action)
        return _read_changed_account(session, user_id)


def change_role(session: Session, actor: SignedInUser, user_id: int, *, role: Role) -> Row:
    """Change between the two administrative roles. Repeating the current one changes nothing.

    It does not change the state or the password, not even in an inactive account.
    """
    with write_transaction(session):
        user = _get_account_to_change(session, actor, user_id)
        if user.role not in ROLE_ACTIONS:
            raise AccountConflictError("The role of this account cannot be changed")
        if user.role != role:
            _check_last_administrator(session, user)
            user.role = role
            _finish_change(session, actor, user_id, ROLE_ACTIONS[role])
        return _read_changed_account(session, user_id)


def _get_account_to_change(session: Session, actor: SignedInUser, user_id: int) -> User:
    check_session(session, actor)
    user = accounts.get_user(session, user_id, roles=visible_account_roles(actor.role))
    if user is None:
        raise AccountNotFoundError
    if user.id == actor.id:
        raise AccountConflictError("Your own account cannot be changed")
    return user


def _check_last_administrator(session: Session, user: User) -> None:
    # The actor is always another active administrator, so this only protects from future changes.
    if (
        user.role == Role.ADMINISTRATOR
        and user.is_active
        and not accounts.exists_another_active(session, user.id, role=Role.ADMINISTRATOR)
    ):
        raise AccountConflictError("The last active administrator cannot be changed")


def _finish_change(
    session: Session, actor: SignedInUser, user_id: int, action: AccountAction
) -> None:
    """Every change of state or role ends the sessions of the account, and is recorded."""
    auth.delete_user_sessions(session, user_id)
    accounts.add_event(session, actor_id=actor.id, account_id=user_id, action=action)


def _read_changed_account(session: Session, user_id: int) -> Row:
    account = accounts.get(session, user_id, roles=None)
    if account is None:
        raise RuntimeError("The changed account was not found")
    return account
