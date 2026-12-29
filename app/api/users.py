"""Account endpoints."""

from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Row

from app.api.authorization import authorize
from app.api.dependencies import SessionDependency, UserDependency
from app.schemas.account import AccountRead, TechnicianCreate
from app.schemas.types import RecordId
from app.services import accounts

router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(authorize)],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Not authenticated"},
        status.HTTP_403_FORBIDDEN: {"description": "Not allowed"},
    },
)


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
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
    responses={status.HTTP_404_NOT_FOUND: {"description": "User not found"}},
)
def get_account(user_id: RecordId, session: SessionDependency, user: UserDependency) -> Row:
    """Return one account. One that the user cannot see gets the same response as a missing one."""
    account = accounts.get_account(session, user, user_id)
    if account is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return account
