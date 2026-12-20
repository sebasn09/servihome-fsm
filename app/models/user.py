"""Application users."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.order_history import OrderHistory
    from app.models.service_order import ServiceOrder


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    role: Mapped[str]
    is_active: Mapped[bool]

    # passive_deletes="all" leaves the rejection of invalid deletions to the database.
    assigned_orders: Mapped[list[ServiceOrder]] = relationship(
        back_populates="technician", passive_deletes="all"
    )
    history_entries: Mapped[list[OrderHistory]] = relationship(
        back_populates="user", passive_deletes="all"
    )
