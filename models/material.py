from typing import Optional
from datetime import datetime
from sqlalchemy import Integer, Text, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    prompt_id: Mapped[Optional[int]] = mapped_column(ForeignKey("prompts.id"))
    type: Mapped[Optional[str]] = mapped_column(Text)
    tool: Mapped[Optional[str]] = mapped_column(Text)
    oss_url: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
