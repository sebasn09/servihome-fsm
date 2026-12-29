"""Permission that each operation needs. The routers with data use authorize() in all of them."""

from collections.abc import Mapping
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.api.dependencies import require_user
from app.services.auth import SignedInUser
from app.services.permissions import Permission, is_allowed

# The key is the method and the complete path of the route, with the names of its parameters.
OPERATION_PERMISSIONS: Mapping[tuple[str, str], Permission] = {
    ("POST", "/customers"): Permission.REGISTER_CUSTOMERS,
    ("GET", "/customers"): Permission.CONSULT_CUSTOMERS,
    ("GET", "/customers/{customer_id}"): Permission.CONSULT_CUSTOMERS,
    ("POST", "/orders"): Permission.CREATE_ORDERS,
    ("GET", "/orders"): Permission.CONSULT_ALL_ORDERS,
    ("GET", "/orders/{order_id}"): Permission.CONSULT_ALL_ORDERS,
    ("POST", "/users"): Permission.CREATE_ACCOUNTS,
    ("GET", "/users"): Permission.CONSULT_ACCOUNTS,
    ("GET", "/users/{user_id}"): Permission.CONSULT_ACCOUNTS,
    ("PUT", "/users/{user_id}/state"): Permission.CHANGE_ACCOUNT_STATE,
    ("PUT", "/users/{user_id}/role"): Permission.CHANGE_ACCOUNT_ROLE,
}


def authorize(request: Request, user: Annotated[SignedInUser, Depends(require_user)]) -> None:
    """Reject the request without a session (401), or without permission (403).

    An operation that is not in the table is rejected for every role.
    """
    permission = OPERATION_PERMISSIONS.get((request.method, request.scope["route"].path))
    if not is_allowed(user.role, permission):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
