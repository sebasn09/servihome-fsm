"""Accounts of the administrative users, and their sessions."""

import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import BoundedSemaphore

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import write_transaction
from app.core.security import (
    hash_password,
    hash_token,
    new_token,
    normalize_password,
    unmatchable_hash,
    verify_password,
)
from app.models import AccountAction, User, UserCredential
from app.models.base import utc_now
from app.repositories import accounts, auth
from app.services.passwords import MAX_LENGTH, check_new_password
from app.services.permissions import SIGN_IN_ROLES, Role

# The database has the same limits.
USERNAME = re.compile(r"[a-z0-9._-]{3,50}")

SESSION_LIFETIME = timedelta(hours=12)
MAX_INACTIVITY = timedelta(minutes=30)
# Saving every request would be slow, so a session can end up to this time earlier.
ACTIVITY_INTERVAL = timedelta(minutes=1)
# Each check uses 128 MiB of memory.
_password_checks = BoundedSemaphore(2)


class AccountError(ValueError):
    """An account cannot be created or changed. The message can be shown to the user."""


class InvalidCredentialsError(Exception):
    """The user cannot sign in. The reason is never explained."""


class SessionEndedError(Exception):
    """The session that made the request ended before its change was saved."""


@dataclass(frozen=True)
class SignedInUser:
    id: int
    username: str
    name: str
    # Role at the time of the check. It is not part of the responses.
    role: str
    # It identifies the session in check_session(). Without it, that check always fails.
    session_hash: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class ActiveSession:
    user: SignedInUser
    # Seconds.
    expires_in: int


def normalize_username(value: str) -> str:
    """Return the username as it is stored, without a difference between uppercase and lowercase."""
    username = value.strip().lower()
    # Some letters of other alphabets become normal ones in lowercase, so the original is checked.
    if not value.strip().isascii() or not USERNAME.fullmatch(username):
        raise AccountError(
            "The username must have between 3 and 50 characters: letters without accents, numbers, "
            "periods, underscores and hyphens."
        )
    return username


def limited_username(value: str) -> str:
    """Name used to count attempts. All the usernames that cannot exist are counted together."""
    try:
        return normalize_username(value)
    except AccountError:
        return ""


def create_administrator(session: Session, *, name: str, username: str, password: str) -> None:
    """Create an active administrator who can sign in."""
    _create_account(session, Role.ADMINISTRATOR, name=name, username=username, password=password)


def create_operator(session: Session, *, name: str, username: str, password: str) -> None:
    """Create an active administrative operator who can sign in."""
    role = Role.ADMINISTRATIVE_OPERATOR
    _create_account(session, role, name=name, username=username, password=password)


def _create_account(
    session: Session, role: Role, *, name: str, username: str, password: str
) -> None:
    username = normalize_username(username)
    name = name.strip()
    if not name:
        raise AccountError("The name is required.")
    check_new_password(password, username=username, name=name)
    # It is slow, so it is done before the transaction.
    password_hash = hash_password(password)

    # The account and its audit record are saved together, or neither of them is.
    with session.begin():
        user = User(name=name, role=role, is_active=True)
        credential = UserCredential(user=user, username=username, password_hash=password_hash)
        try:
            auth.add_credential(session, credential)
        except IntegrityError:
            # The other values are already valid. The original error is hidden because it has the hash.
            raise AccountError("The username is already in use.") from None
        # Outside the previous check, because a failure here is not about the username.
        accounts.add_event(
            session, actor_id=None, account_id=credential.user_id, action=AccountAction.CREATED
        )


def reset_password(session: Session, *, username: str, password: str) -> None:
    """Change the password of an administrative user, and end all their sessions at the same time.

    It does not activate or deactivate the account: whoever knows the new password can sign in.
    """
    username = normalize_username(username)
    with session.begin():
        name = _get_administrative_user(session, username).user.name
    check_new_password(password, username=username, name=name)
    password_hash = hash_password(password)

    with write_transaction(session):
        user_id = _get_administrative_user(session, username).user_id
        auth.replace_password_hash(session, user_id, password_hash)
        auth.delete_user_sessions(session, user_id)
        accounts.add_event(
            session, actor_id=None, account_id=user_id, action=AccountAction.PASSWORD_RESET
        )


def _get_administrative_user(session: Session, username: str) -> UserCredential:
    credential = auth.get_credential(session, username)
    if credential is None or credential.user.role not in SIGN_IN_ROLES:
        raise AccountError(
            "There is no administrator with that username, and no administrative operator."
        )
    return credential


def sign_in(
    session: Session, *, username: str, password: str, previous_token: str | None = None
) -> tuple[str, ActiveSession]:
    """Start a session, and return its token. The previous session of the same browser is ended."""
    if len(normalize_password(password)) > MAX_LENGTH:
        raise InvalidCredentialsError
    # The same work is done when the user does not exist, so the time does not reveal it.
    user = None
    password_hash = unmatchable_hash()
    with session.begin():
        credential = auth.get_credential(session, limited_username(username))
        if credential is not None:
            user = SignedInUser(
                id=credential.user_id,
                username=credential.username,
                name=credential.user.name,
                role=credential.user.role,
            )
            password_hash = credential.password_hash
    with _password_checks:
        matches = verify_password(password, password_hash)
    if user is None or not matches or user.role not in SIGN_IN_ROLES:
        raise InvalidCredentialsError

    now = utc_now()
    token = new_token()
    with session.begin():
        auth.delete_ended_sessions(session, now=now, inactive_since=now - MAX_INACTIVITY)
        if previous_token is not None:
            auth.delete_session(session, hash_token(previous_token))
        # The role, the state or the password could have changed since they were read. Any change of
        # role rejects the sign-in, even between two roles that can sign in.
        saved = auth.add_session(
            session,
            user_id=user.id,
            password_hash=password_hash,
            role=user.role,
            token_hash=hash_token(token),
            now=now,
            expires_at=now + SESSION_LIFETIME,
        )
        if not saved:
            raise InvalidCredentialsError
    return token, ActiveSession(user, _seconds_left(now, now, now + SESSION_LIFETIME))


def get_active_session(
    session: Session, token: str, *, is_activity: bool = True
) -> ActiveSession | None:
    """Return the session of a token, or None if it has ended or the user cannot sign in anymore."""
    now = utc_now()
    # It has its own transaction, because the services start theirs afterwards.
    with session.begin():
        found = auth.find_session(
            session,
            token_hash=hash_token(token),
            roles=SIGN_IN_ROLES,
            now=now,
            inactive_since=now - MAX_INACTIVITY,
        )
        if found is None:
            return None
        last_activity_at = found.last_activity_at
        if is_activity and now - last_activity_at >= ACTIVITY_INTERVAL:
            auth.update_activity(session, found.id, now)
            last_activity_at = now
    user = SignedInUser(
        id=found.user_id,
        username=found.username,
        name=found.name,
        role=found.role,
        session_hash=hash_token(token),
    )
    return ActiveSession(user, _seconds_left(now, last_activity_at, found.expires_at))


def check_session(session: Session, actor: SignedInUser) -> None:
    """Reject a change if the session of the actor ended after the request was accepted.

    Use it inside write_transaction(), so that it cannot end between this check and the change. The
    session is checked, and not only the user, because a password reset also ends it.
    """
    now = utc_now()
    found = auth.find_session(
        session,
        token_hash=actor.session_hash or "",
        roles=SIGN_IN_ROLES & {actor.role},
        now=now,
        inactive_since=now - MAX_INACTIVITY,
    )
    if found is None or found.user_id != actor.id:
        raise SessionEndedError


def sign_out(session: Session, token: str) -> None:
    with session.begin():
        auth.delete_session(session, hash_token(token))


def _seconds_left(now: datetime, last_activity_at: datetime, expires_at: datetime) -> int:
    """Time until the first of the two limits, rounded up."""
    end = min(last_activity_at + MAX_INACTIVITY, expires_at)
    return math.ceil((end - now).total_seconds())
