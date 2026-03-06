from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional
from datetime import date

from database import get_db
from models.analytics import WorkAnalytics

router = APIRouter(prefix="/api", tags=["analytics"])


class AnalyticsCreate(BaseModel):
    platform: Optional[str] = None
    recorded_at: date
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saves: int = 0
    click_through: int = 0


@router.post("/works/{work_id}/analytics")
async def add_analytics(work_id: int, payload: AnalyticsCreate, db: AsyncSession = Depends(get_db)):
    row = WorkAnalytics(work_id=work_id, **payload.dict())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id}


@router.get("/works/{work_id}/analytics")
async def get_analytics(work_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(WorkAnalytics)
        .where(WorkAnalytics.work_id == work_id)
        .order_by(WorkAnalytics.recorded_at)
    )
    rows = result.scalars().all()
    return [
        {
            "recorded_at": str(r.recorded_at),
            "views": r.views,
            "likes": r.likes,
            "comments": r.comments,
            "shares": r.shares,
            "saves": r.saves,
            "click_through": r.click_through,
        }
        for r in rows
    ]


@router.get("/analytics/summary")
async def analytics_summary(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(
            func.sum(WorkAnalytics.views).label("total_views"),
            func.sum(WorkAnalytics.likes).label("total_likes"),
            func.sum(WorkAnalytics.saves).label("total_saves"),
            func.count(WorkAnalytics.work_id.distinct()).label("works_with_data"),
        )
    )
    row = result.one()
    return {
        "total_views": row.total_views or 0,
        "total_likes": row.total_likes or 0,
        "total_saves": row.total_saves or 0,
        "works_with_data": row.works_with_data or 0,
    }
