"""Customer contact records."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.service_order import ServiceOrder


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    phone: Mapped[str]
    email: Mapped[str | None]

    # passive_deletes="all" leaves the rejection of invalid deletions to the database.
    service_orders: Mapped[list[ServiceOrder]] = relationship(
        back_populates="customer", passive_deletes="all"
    )
