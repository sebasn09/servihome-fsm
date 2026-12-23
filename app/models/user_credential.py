"""Credentials of the users who can sign in."""

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.user import User


class UserCredential(TimestampMixin, Base):
    """A user without this record cannot sign in."""

    __tablename__ = "user_credentials"
    __table_args__ = (
        # Without uppercase, two usernames cannot differ only in it. GLOB only exists in SQLite.
        CheckConstraint("username NOT GLOB '*[^a-z0-9._-]*'", name="username_characters"),
        CheckConstraint("length(username) BETWEEN 3 AND 50", name="username_length"),
        # SQLite ignores the rest of the text after this character in the other two constraints.
        CheckConstraint("instr(username, char(0)) = 0", name="username_without_nul"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]

    user: Mapped[User] = relationship()
