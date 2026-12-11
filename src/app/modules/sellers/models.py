from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Seller(Base):
    __tablename__ = "sellers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    business_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    slug: Mapped[str] = mapped_column(
        String(180), unique=True, nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    logo_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )

    email: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    address: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    city: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    state: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    country: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    postal_code: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    images: Mapped[list["SellerImage"]] = relationship(
        back_populates="seller",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class SellerImage(Base):
    __tablename__ = "seller_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    seller_id: Mapped[int] = mapped_column(
        ForeignKey("sellers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    image_url: Mapped[str] = mapped_column(
        String(500), nullable=False
    )

    caption: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    display_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    seller: Mapped["Seller"] = relationship(
        back_populates="images"
    )
