"""SQLAlchemy models. Importing this package registers every table."""

from app.models.base import Base
from app.models.customer import Customer
from app.models.order_history import OrderHistory
from app.models.service_order import ServiceOrder
from app.models.user import User

__all__ = ["Base", "Customer", "OrderHistory", "ServiceOrder", "User"]
