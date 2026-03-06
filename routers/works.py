from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List

from database import get_db
from models.work import Work

router = APIRouter(prefix="/api/works", tags=["works"])


class WorkCreate(BaseModel):
    title: Optional[str] = None
    platform: Optional[str] = None
    session_id: Optional[int] = None
    prompt_id: Optional[int] = None
    skill_id: Optional[int] = None
    cover_material_id: Optional[int] = None
    body_text: Optional[str] = None
    tags: Optional[List[str]] = None


class WorkUpdate(BaseModel):
    title: Optional[str] = None
    body_text: Optional[str] = None
    tags: Optional[List[str]] = None
    status: Optional[str] = None
    cover_material_id: Optional[int] = None


@router.post("")
async def create_work(payload: WorkCreate, db: AsyncSession = Depends(get_db)):
    work = Work(**payload.dict())
    db.add(work)
    await db.commit()
    await db.refresh(work)
    return {"id": work.id, "status": work.status}


@router.get("")
async def list_works(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Work).order_by(Work.created_at.desc()).limit(50))
    works = result.scalars().all()
    return [
        {
            "id": w.id,
            "title": w.title,
            "platform": w.platform,
            "status": w.status,
            "created_at": str(w.created_at),
        }
        for w in works
    ]


@router.get("/{work_id}")
async def get_work(work_id: int, db: AsyncSession = Depends(get_db)):
    w = await db.get(Work, work_id)
    if not w:
        raise HTTPException(status_code=404, detail="Work not found")
    return {
        "id": w.id,
        "title": w.title,
        "platform": w.platform,
        "session_id": w.session_id,
        "prompt_id": w.prompt_id,
        "body_text": w.body_text,
        "tags": w.tags,
        "status": w.status,
        "cover_material_id": w.cover_material_id,
        "created_at": str(w.created_at),
    }


@router.patch("/{work_id}")
async def update_work(work_id: int, payload: WorkUpdate, db: AsyncSession = Depends(get_db)):
    w = await db.get(Work, work_id)
    if not w:
        raise HTTPException(status_code=404, detail="Work not found")
    for k, v in payload.dict(exclude_none=True).items():
        setattr(w, k, v)
    await db.commit()
    return {"id": w.id, "status": w.status}
