"""Customer endpoints."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.authorization import authorize
from app.api.dependencies import SessionDependency
from app.models import Customer
from app.schemas.customer import CustomerCreate, CustomerRead
from app.schemas.types import RecordId
from app.services import customers

router = APIRouter(
    prefix="/customers",
    tags=["customers"],
    dependencies=[Depends(authorize)],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Not authenticated"},
        status.HTTP_403_FORBIDDEN: {"description": "Not allowed"},
    },
)


@router.post("", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(data: CustomerCreate, session: SessionDependency) -> Customer:
    """Register a customer."""
    return customers.register_customer(session, data)


@router.get("", response_model=list[CustomerRead])
def list_customers(
    session: SessionDependency,
    search: Annotated[str | None, Query(description="Part of a name or phone number")] = None,
) -> Sequence[Customer]:
    """List the customers, optionally filtered by part of their name or phone number."""
    return customers.find_customers(session, search)


@router.get(
    "/{customer_id}",
    response_model=CustomerRead,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Customer not found"}},
)
def get_customer(customer_id: RecordId, session: SessionDependency) -> Customer:
    """Return one customer."""
    customer = customers.get_customer(session, customer_id)
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    return customer
