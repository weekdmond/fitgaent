from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional

from database import get_db
from models.skill import Skill

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.post("")
async def upload_skill(
    name: str = Form(...),
    version: Optional[str] = Form(None),
    type: Optional[str] = Form(None),
    platform: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    content = (await file.read()).decode("utf-8")
    skill = Skill(name=name, version=version, type=type, platform=platform, content=content)
    db.add(skill)
    await db.commit()
    await db.refresh(skill)
    return {"id": skill.id, "name": skill.name}


@router.get("")
async def list_skills(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Skill).order_by(Skill.created_at.desc()))
    skills = result.scalars().all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "type": s.type,
            "platform": s.platform,
            "version": s.version,
            "created_at": str(s.created_at),
        }
        for s in skills
    ]


@router.get("/{skill_id}")
async def get_skill(skill_id: int, db: AsyncSession = Depends(get_db)):
    s = await db.get(Skill, skill_id)
    if not s:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {
        "id": s.id,
        "name": s.name,
        "type": s.type,
        "platform": s.platform,
        "version": s.version,
        "content": s.content,
    }
