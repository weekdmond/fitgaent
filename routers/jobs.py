from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional

from database import get_db
from models.job_log import JobLog

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _serialize(j: JobLog) -> dict:
    return {
        "id": j.id,
        "job_type": j.job_type,
        "status": j.status,
        "summary": j.summary,
        "input_tokens": j.input_tokens,
        "output_tokens": j.output_tokens,
        "cost_usd": float(j.cost_usd) if j.cost_usd is not None else None,
        "duration_ms": j.duration_ms,
        "error": j.error,
        "created_at": j.created_at.isoformat() if j.created_at else None,
    }


@router.get("/stats")
async def job_stats(db: AsyncSession = Depends(get_db)):
    """Aggregate job counts, total cost, avg duration by job_type."""
    result = await db.execute(
        select(
            JobLog.job_type,
            func.count().label("count"),
            func.sum(JobLog.cost_usd).label("total_cost"),
            func.avg(JobLog.duration_ms).label("avg_duration_ms"),
        ).group_by(JobLog.job_type)
    )
    return [
        {
            "job_type": r.job_type,
            "count": r.count,
            "total_cost_usd": float(r.total_cost or 0),
            "avg_duration_ms": int(r.avg_duration_ms or 0),
        }
        for r in result.all()
    ]


@router.get("")
async def list_jobs(
    job_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List job log entries, newest first. Filterable by job_type and status."""
    q = select(JobLog).order_by(JobLog.created_at.desc()).limit(limit).offset(offset)
    if job_type:
        q = q.where(JobLog.job_type == job_type)
    if status:
        q = q.where(JobLog.status == status)
    result = await db.execute(q)
    return [_serialize(j) for j in result.scalars().all()]
