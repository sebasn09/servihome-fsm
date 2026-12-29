"""Accounts that a signed-in user can consult and create."""

from collections.abc import Sequence

from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.models import AccountAction, User
from app.repositories import accounts
from app.services.auth import SignedInUser
from app.services.permissions import Role, visible_account_roles


def list_accounts(session: Session, actor: SignedInUser) -> Sequence[Row]:
    """List the accounts that the user can see."""
    return accounts.find(session, roles=visible_account_roles(actor.role))


def get_account(session: Session, actor: SignedInUser, user_id: int) -> Row | None:
    """Return an account, or None if it does not exist or the user cannot see it."""
    return accounts.get(session, user_id, roles=visible_account_roles(actor.role))


def create_technician(session: Session, actor: SignedInUser, *, name: str) -> Row:
    """Create an active technician without credentials, who cannot sign in."""
    # The account and its audit record are saved together, or neither of them is.
    with session.begin():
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
