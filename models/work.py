from typing import Optional, List
from datetime import datetime
from sqlalchemy import Integer, Text, ARRAY, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Work(Base):
    __tablename__ = "works"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[Optional[str]] = mapped_column(Text)
    platform: Mapped[Optional[str]] = mapped_column(Text)
    session_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sessions.id"))
    prompt_id: Mapped[Optional[int]] = mapped_column(ForeignKey("prompts.id"))
    skill_id: Mapped[Optional[int]] = mapped_column(ForeignKey("skills.id"))
    cover_material_id: Mapped[Optional[int]] = mapped_column(ForeignKey("materials.id"))
    body_text: Mapped[Optional[str]] = mapped_column(Text)
    tags: Mapped[Optional[List]] = mapped_column(ARRAY(Text))
    status: Mapped[str] = mapped_column(Text, default="draft")
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
