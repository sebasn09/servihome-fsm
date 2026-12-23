"""Service order endpoints."""

from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.authorization import authorize
from app.api.dependencies import SessionDependency
from app.models import ServiceOrder
from app.schemas.order import OrderCreate, OrderRead
from app.schemas.types import RecordId
from app.services import orders

router = APIRouter(
    prefix="/orders",
    tags=["orders"],
    dependencies=[Depends(authorize)],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "Not authenticated"},
        status.HTTP_403_FORBIDDEN: {"description": "Not allowed"},
    },
)


@router.post(
    "",
    response_model=OrderRead,
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Customer not found"}},
)
def create_order(data: OrderCreate, session: SessionDependency) -> ServiceOrder:
    """Create a pending service order for an existing customer."""
    try:
        return orders.create_order(session, data)
    except orders.CustomerNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found") from None


@router.get("", response_model=list[OrderRead])
def list_orders(session: SessionDependency) -> Sequence[ServiceOrder]:
    """List the service orders, ordered by ID."""
    return orders.list_orders(session)


@router.get(
    "/{order_id}",
    response_model=OrderRead,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Order not found"}},
)
def get_order(order_id: RecordId, session: SessionDependency) -> ServiceOrder:
    """Return one service order."""
    order = orders.get_order(session, order_id)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    return order
