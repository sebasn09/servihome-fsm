"""Service orders."""

from __future__ import annotations

from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.order_history import OrderHistory
    from app.models.user import User


class ServiceOrder(TimestampMixin, Base):
    __tablename__ = "service_orders"
    __table_args__ = (
        # An empty duration is accepted.
        CheckConstraint("estimated_duration > 0", name="estimated_duration_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))

    # Contact information preserved for this order.
    customer_name: Mapped[str]
    contact_phone: Mapped[str]
    contact_email: Mapped[str | None]

    municipality: Mapped[str]
    original_address: Mapped[str]
    normalized_address: Mapped[str]
    address_complement: Mapped[str | None]

    service_category: Mapped[str]
    description: Mapped[str]
    priority: Mapped[str]
    status: Mapped[str]

    technician_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    # Local date and time in America/Bogota, stored without conversion.
    scheduled_date: Mapped[date | None]
    scheduled_start_time: Mapped[time | None]
    # Minutes.
    estimated_duration: Mapped[int | None]

    additional_notes: Mapped[str | None]
    completion_notes: Mapped[str | None]

    customer: Mapped[Customer] = relationship(back_populates="service_orders")
    technician: Mapped[User | None] = relationship(back_populates="assigned_orders")
    # passive_deletes="all" leaves the rejection of invalid deletions to the database.
    history_entries: Mapped[list[OrderHistory]] = relationship(
        back_populates="service_order", passive_deletes="all"
    )
