"""Roles, and what each one can do. Everything that is not written here is denied."""

from collections.abc import Mapping
from enum import StrEnum


class Role(StrEnum):
    """Values of users.role. The database also accepts others, which have no permissions."""

    ADMINISTRATOR = "administrator"
    ADMINISTRATIVE_OPERATOR = "administrative_operator"
    FIELD_TECHNICIAN = "field_technician"


class Permission(StrEnum):
    REGISTER_CUSTOMERS = "customers.register"
    CONSULT_CUSTOMERS = "customers.consult"
    CREATE_ORDERS = "orders.create"
    CONSULT_ALL_ORDERS = "orders.consult_all"
    # Which accounts each role can see is in visible_account_roles().
    CONSULT_ACCOUNTS = "accounts.consult"
    CREATE_ACCOUNTS = "accounts.create"
    CHANGE_ACCOUNT_STATE = "accounts.change_state"
    CHANGE_ACCOUNT_ROLE = "accounts.change_role"


PERMISSIONS: Mapping[Role, frozenset[Permission]] = {
    Role.ADMINISTRATOR: frozenset(
        {
            Permission.REGISTER_CUSTOMERS,
            Permission.CONSULT_CUSTOMERS,
            Permission.CREATE_ORDERS,
            Permission.CONSULT_ALL_ORDERS,
            Permission.CONSULT_ACCOUNTS,
            Permission.CREATE_ACCOUNTS,
            Permission.CHANGE_ACCOUNT_STATE,
            Permission.CHANGE_ACCOUNT_ROLE,
        }
    ),
    Role.ADMINISTRATIVE_OPERATOR: frozenset(
        {
            Permission.REGISTER_CUSTOMERS,
            Permission.CONSULT_CUSTOMERS,
            Permission.CREATE_ORDERS,
            Permission.CONSULT_ALL_ORDERS,
            Permission.CONSULT_ACCOUNTS,
            Permission.CREATE_ACCOUNTS,
            Permission.CHANGE_ACCOUNT_STATE,
        }
    ),
    # Access to their own orders needs a check of each order, which does not exist yet.
    Role.FIELD_TECHNICIAN: frozenset(),
}

# Technicians cannot sign in until their access is limited to their own orders.
SIGN_IN_ROLES = frozenset({Role.ADMINISTRATOR, Role.ADMINISTRATIVE_OPERATOR})


def is_allowed(role: str, permission: Permission | None) -> bool:
    """Whether a role has a permission. An unknown role, or no permission, is always denied."""
    return permission is not None and permission in PERMISSIONS.get(role, frozenset())


def visible_account_roles(role: str) -> frozenset[str] | None:
    """Roles of the accounts that a role can see, or None if it can see all of them."""
    if role == Role.ADMINISTRATOR:
        return None
    if role == Role.ADMINISTRATIVE_OPERATOR:
        return frozenset({Role.FIELD_TECHNICIAN})
    # Any other role sees nothing.
    return frozenset()
