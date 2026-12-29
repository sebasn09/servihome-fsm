"""Audit records of the changes of accounts."""

from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin
from app.models.user import User


class AccountAction(StrEnum):
    """Allowed values of account_events.action. Changing them needs a migration."""

    CREATED = "created"
    DEACTIVATED = "deactivated"
    REACTIVATED = "reactivated"
    CHANGED_TO_ADMINISTRATOR = "changed_to_administrator"
    CHANGED_TO_ADMINISTRATIVE_OPERATOR = "changed_to_administrative_operator"
    PASSWORD_RESET = "password_reset"


_ACTIONS = ", ".join(f"'{action}'" for action in AccountAction)


class AccountEvent(CreatedAtMixin, Base):
    """It never has passwords, hashes or tokens. The application only adds these records."""

    __tablename__ = "account_events"
    __table_args__ = (CheckConstraint(f"action IN ({_ACTIONS})", name="action"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # Empty for the local commands, which do not know who runs them.
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    account_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str]

    actor: Mapped[User | None] = relationship(foreign_keys=actor_id)
    account: Mapped[User] = relationship(foreign_keys=account_id)
