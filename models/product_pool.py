from decimal import Decimal
from typing import Optional
from datetime import datetime
from sqlalchemy import Integer, Text, Numeric, TIMESTAMP, func, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class ProductPool(Base):
    __tablename__ = "product_pool"
    __table_args__ = (UniqueConstraint("taobao_item_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    taobao_item_id: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(Text)
    affiliate_url: Mapped[Optional[str]] = mapped_column(Text)
    commission_rate: Mapped[Optional[str]] = mapped_column(Text)
    commission: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(Text)
    source_keyword: Mapped[Optional[str]] = mapped_column(Text)
    tags: Mapped[Optional[dict]] = mapped_column(JSONB)
    tagged_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[Optional[datetime]] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
