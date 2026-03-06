from typing import Optional, List
from datetime import datetime
from sqlalchemy import Integer, Text, ARRAY, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    theme: Mapped[str] = mapped_column(Text, nullable=False)
    style: Mapped[Optional[str]] = mapped_column(Text)
    budget: Mapped[Optional[int]] = mapped_column(Integer)
    season: Mapped[Optional[str]] = mapped_column(Text)
    body_type: Mapped[Optional[str]] = mapped_column(Text)
    total_price: Mapped[Optional[int]] = mapped_column(Integer)
    color_palette: Mapped[Optional[List]] = mapped_column(ARRAY(Text))
    styling_note: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
