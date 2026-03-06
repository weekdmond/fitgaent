from typing import Optional
from datetime import datetime
from sqlalchemy import Integer, Text, Numeric, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    category: Mapped[Optional[str]] = mapped_column(Text)
    item_id: Mapped[Optional[str]] = mapped_column(Text)
    title: Mapped[Optional[str]] = mapped_column(Text)
    price: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    image_url: Mapped[Optional[str]] = mapped_column(Text)
    affiliate_url: Mapped[Optional[str]] = mapped_column(Text)
    commission: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
