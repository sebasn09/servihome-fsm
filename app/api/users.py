"""Account endpoints."""

from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Row

from app.api.authorization import authorize
from app.api.dependencies import SessionDependency, UserDependency
from app.schemas.account import AccountRead, RoleChange, StateChange, TechnicianCreate
from app.schemas.error import ErrorRead
from app.schemas.types import RecordId
from app.services import accounts

# The normal documentation of a 422 is different, because it describes each invalid field.
INVALID_REQUEST = {"description": "Invalid request", "model": ErrorRead}
DATABASE_BUSY = {"description": "Database busy. Nothing was saved", "model": ErrorRead}
CHANGE_RESPONSES = {
    status.HTTP_404_NOT_FOUND: {"description": "User not found"},
    status.HTTP_409_CONFLICT: {"description": "A rule prevents the change of this account"},
    status.HTTP_422_UNPROCESSABLE_CONTENT: INVALID_REQUEST,
    status.HTTP_503_SERVICE_UNAVAILABLE: DATABASE_BUSY,
}

router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(authorize)],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Not authenticated"},
        status.HTTP_403_FORBIDDEN: {"description": "Not allowed"},
    },
)


@router.post(
    "",
    response_model=AccountRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: INVALID_REQUEST,
        status.HTTP_503_SERVICE_UNAVAILABLE: DATABASE_BUSY,
    },
)
def create_technician(
    data: TechnicianCreate, session: SessionDependency, user: UserDependency
) -> Row:
    """Create the account of a field technician, who cannot sign in."""
    return accounts.create_technician(session, user, name=data.name)


@router.get("", response_model=list[AccountRead])
def list_accounts(session: SessionDependency, user: UserDependency) -> Sequence[Row]:
    """List the accounts that the user can see. Operators only see field technicians."""
    return accounts.list_accounts(session, user)


@router.get(
    "/{user_id}",
    response_model=AccountRead,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "User not found"},
        status.HTTP_422_UNPROCESSABLE_CONTENT: INVALID_REQUEST,
    },
)
def get_account(user_id: RecordId, session: SessionDependency, user: UserDependency) -> Row:
    """Return one account. One that the user cannot see gets the same response as a missing one."""
    account = accounts.get_account(session, user, user_id)
    if account is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return account


@router.put("/{user_id}/state", response_model=AccountRead, responses=CHANGE_RESPONSES)
def change_state(
    user_id: RecordId, data: StateChange, session: SessionDependency, user: UserDependency
) -> Row:
    """Deactivate or reactivate an account. After a reactivation, a new password is needed."""
    return accounts.change_state(session, user, user_id, is_active=data.is_active)


@router.put("/{user_id}/role", response_model=AccountRead, responses=CHANGE_RESPONSES)
def change_role(
    user_id: RecordId, data: RoleChange, session: SessionDependency, user: UserDependency
) -> Row:
    """Change an account between administrator and administrative operator."""
    return accounts.change_role(session, user, user_id, role=data.role)
