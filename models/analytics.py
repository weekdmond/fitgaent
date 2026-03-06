from typing import Optional
from datetime import datetime, date
from sqlalchemy import Integer, Text, ForeignKey, Date, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class WorkAnalytics(Base):
    __tablename__ = "work_analytics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_id: Mapped[int] = mapped_column(ForeignKey("works.id"))
    platform: Mapped[Optional[str]] = mapped_column(Text)
    recorded_at: Mapped[date] = mapped_column(Date, nullable=False)
    views: Mapped[int] = mapped_column(Integer, default=0)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    comments: Mapped[int] = mapped_column(Integer, default=0)
    shares: Mapped[int] = mapped_column(Integer, default=0)
    saves: Mapped[int] = mapped_column(Integer, default=0)
    click_through: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
