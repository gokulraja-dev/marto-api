
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    DateTime,
    Enum as SQLAlchemyEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class OrderStatus(str, Enum):
    REQUESTED = "REQUESTED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    DISPATCHED = "DISPATCHED"
    DELIVERED = "DELIVERED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    order_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
    )

    buyer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    seller_id: Mapped[int] = mapped_column(
        ForeignKey("sellers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # Original saved address reference.
    # The address snapshot below preserves historical details.
    address_id: Mapped[int | None] = mapped_column(
        ForeignKey("addresses.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Delivery address snapshot
    delivery_full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    delivery_phone: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    delivery_address_line_1: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    delivery_address_line_2: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    delivery_city: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    delivery_state: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    delivery_country: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    delivery_postal_code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    delivery_landmark: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[OrderStatus] = mapped_column(
        SQLAlchemyEnum(OrderStatus, name="order_status"),
        default=OrderStatus.REQUESTED,
        nullable=False,
        index=True,
    )

    # Indicative order total. Null if any product has no price.
    total_amount: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        Index(
            "ix_orders_buyer_created",
            "buyer_id",
            "created_at",
        ),
        Index(
            "ix_orders_seller_created",
            "seller_id",
            "created_at",
        ),
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Nullable to preserve the order if a product is deleted.
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Product snapshots
    product_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    unit: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    quantity: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    unit_price: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    line_total: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    order: Mapped["Order"] = relationship(
        back_populates="items",
    )
