
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Product(Base):
    __tablename__ = "products"

    __table_args__ = (
        UniqueConstraint(
            "seller_id",
            "slug",
            name="uq_product_seller_slug",
        ),
        CheckConstraint(
            "reserved_stock >= 0",
            name="ck_products_reserved_stock_non_negative",
        ),

        CheckConstraint(
            "available_stock IS NULL OR reserved_stock <= available_stock",
            name="ck_products_reserved_not_exceed_available",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    seller_id: Mapped[int] = mapped_column(
        ForeignKey("sellers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(200), nullable=False
    )

    slug: Mapped[str] = mapped_column(
        String(220), nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    price: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    unit: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    minimum_order_quantity: Mapped[float] = mapped_column(
        Float, default=1, nullable=False
    )

    available_stock: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    reserved_stock: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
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

    images: Mapped[list["ProductImage"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    


class ProductImage(Base):
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    image_url: Mapped[str] = mapped_column(
        String(500), nullable=False
    )

    caption: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    display_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    is_primary: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    product: Mapped["Product"] = relationship(
        back_populates="images"
    )
