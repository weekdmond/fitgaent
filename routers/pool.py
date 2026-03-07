import asyncio
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent.tagger import tag_product
from api.taobao import get_client
from database import AsyncSessionLocal, get_db
from models.product_pool import ProductPool
from services.job_logger import log_job

router = APIRouter(prefix="/api/pool", tags=["pool"])

CATEGORY_CATS = {"上装": "16", "下装": "1624", "鞋子": "", "配件": ""}


# ---------------------------------------------------------------------------
# In-memory progress tracker for the current tag-all job
# ---------------------------------------------------------------------------

@dataclass
class _TagProgress:
    status: str = "idle"   # idle | running | done | error
    total: int = 0
    done: int = 0
    current_title: str = ""
    error_count: int = 0
    task_id: str = ""

_progress = _TagProgress()


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class PoolSearchRequest(BaseModel):
    keyword: str
    category: str = "上装"
    max_price: Optional[float] = None
    page_size: int = 20


class PoolImportItem(BaseModel):
    taobao_item_id: str
    title: str
    price: float
    image_url: Optional[str] = None
    affiliate_url: Optional[str] = None
    commission_rate: Optional[str] = None
    commission: Optional[str] = None
    category: str
    source_keyword: Optional[str] = None


class PoolImportRequest(BaseModel):
    items: List[PoolImportItem]


# ---------------------------------------------------------------------------
# Endpoints — IMPORTANT: fixed paths before parameterised paths
# ---------------------------------------------------------------------------

@router.post("/search")
async def search_taobao(req: PoolSearchRequest, db: AsyncSession = Depends(get_db)):
    """Search Taobao and return preview (not persisted). Logs to job_log."""
    client = get_client()
    async with log_job(db, "taobao_search", f"搜索：{req.keyword} [{req.category}]") as entry:
        items = client.search_items(
            req.keyword,
            cat=CATEGORY_CATS.get(req.category, ""),
            page_size=req.page_size,
        )
        if req.max_price:
            items = [i for i in items if float(i.get("zk_final_price", 999)) <= req.max_price]
        entry.summary = f"搜索：{req.keyword} → {len(items)}件"
    return {"items": items, "total": len(items)}


@router.post("/import")
async def import_to_pool(req: PoolImportRequest, db: AsyncSession = Depends(get_db)):
    """Bulk import items into product_pool, skipping duplicates."""
    imported = 0
    skipped = 0
    for it in req.items:
        existing = await db.execute(
            select(ProductPool).where(ProductPool.taobao_item_id == it.taobao_item_id)
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue
        db.add(ProductPool(**it.model_dump()))
        imported += 1
    await db.commit()
    return {"imported": imported, "skipped": skipped}


@router.post("/tag-all")
async def tag_all_untagged(db: AsyncSession = Depends(get_db)):
    """Start background tagging job. Returns immediately."""
    global _progress
    if _progress.status == "running":
        return {"status": "already_running", "task_id": _progress.task_id}

    result = await db.execute(select(ProductPool).where(ProductPool.tags.is_(None)))
    items = result.scalars().all()
    if not items:
        return {"status": "done", "task_id": "", "total": 0}

    task_id = str(uuid.uuid4())[:8]
    _progress.status = "running"
    _progress.total = len(items)
    _progress.done = 0
    _progress.error_count = 0
    _progress.task_id = task_id
    _progress.current_title = ""

    item_ids = [i.id for i in items]
    asyncio.create_task(_run_tag_all(item_ids, task_id))

    return {"status": "started", "task_id": task_id, "total": len(items)}


async def _run_tag_all(item_ids: list[int], task_id: str) -> None:
    """Background coroutine: tag each item, update progress, log to job_log."""
    global _progress
    try:
        async with AsyncSessionLocal() as db:
            for item_id in item_ids:
                item = await db.get(ProductPool, item_id)
                if not item:
                    _progress.done += 1
                    continue
                _progress.current_title = item.title
                try:
                    async with log_job(db, "ollama_tag", f"打标：{item.title[:30]}"):
                        tags = await tag_product(
                            item.title, float(item.price), item.category or ""
                        )
                    item.tags = tags
                    item.tagged_at = datetime.now(timezone.utc)
                    await db.commit()
                except Exception:
                    _progress.error_count += 1
                _progress.done += 1
        _progress.status = "done"
    except Exception as e:
        _progress.status = "error"
        _progress.current_title = str(e)


@router.get("/tag-progress")
async def tag_progress():
    """Return current tag-all job progress."""
    return {
        "status": _progress.status,
        "total": _progress.total,
        "done": _progress.done,
        "current_title": _progress.current_title,
        "error_count": _progress.error_count,
        "task_id": _progress.task_id,
    }


@router.get("")
async def list_pool(
    category: Optional[str] = None,
    tagged_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """List candidate pool with optional category/tagged_only filters."""
    q = select(ProductPool).order_by(ProductPool.created_at.desc())
    if category:
        q = q.where(ProductPool.category == category)
    if tagged_only:
        q = q.where(ProductPool.tags.isnot(None))
    result = await db.execute(q)
    items = result.scalars().all()
    return [
        {
            "id": i.id,
            "taobao_item_id": i.taobao_item_id,
            "title": i.title,
            "price": float(i.price),
            "image_url": i.image_url,
            "affiliate_url": i.affiliate_url,
            "category": i.category,
            "tags": i.tags,
            "tagged_at": str(i.tagged_at) if i.tagged_at else None,
            "created_at": str(i.created_at) if i.created_at else None,
        }
        for i in items
    ]


@router.post("/{item_id}/tag")
async def tag_pool_item(item_id: int, db: AsyncSession = Depends(get_db)):
    """Tag a single pool item using Ollama."""
    item = await db.get(ProductPool, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Not found")
    tags = await tag_product(item.title, float(item.price), item.category or "")
    item.tags = tags
    item.tagged_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": item.id, "tags": tags}


@router.delete("/{item_id}")
async def delete_pool_item(item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(ProductPool, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Not found")
    await db.delete(item)
    await db.commit()
    return {"ok": True}
