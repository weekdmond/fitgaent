from typing import Optional
from datetime import datetime
from sqlalchemy import Integer, Text, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Prompt(Base):
    __tablename__ = "prompts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    skill_id: Mapped[Optional[int]] = mapped_column(ForeignKey("skills.id"))
    style_block: Mapped[Optional[str]] = mapped_column(Text)
    midjourney_prompt: Mapped[Optional[str]] = mapped_column(Text)
    nano_banana_prompt: Mapped[Optional[str]] = mapped_column(Text)
    jimeng_prompt: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
