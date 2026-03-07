from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select as sa_select
from typing import Optional

from database import get_db
from agent.selector import select_outfit
from services.job_logger import log_job
from models.session import Session
from models.item import Item
from models.product_pool import ProductPool

router = APIRouter(prefix="/api", tags=["select"])

BUDGET_SPLIT = {"上装": 0.35, "下装": 0.35, "鞋子": 0.20, "配件": 0.10}


class SelectRequest(BaseModel):
    theme: str
    style: str = "简约"
    budget: int = 500
    season: str = "春季"
    body_type: str = "梨形"
    provider: str = "claude"


def _pool_item_to_candidate(item: ProductPool) -> dict:
    tags = item.tags or {}
    return {
        "item_id": item.taobao_item_id,
        "title": item.title,
        "zk_final_price": str(item.price),
        "pict_url": item.image_url or "",
        "coupon_click_url": item.affiliate_url or "",
        "commission_rate": item.commission_rate or "0",
        "commission": item.commission or "0",
        "tags": tags,
    }


@router.post("/select")
async def select(req: SelectRequest, db: AsyncSession = Depends(get_db)):
    candidates = {}
    for cat in ["上装", "下装", "鞋子", "配件"]:
        max_price = req.budget * BUDGET_SPLIT[cat]
        q = (
            sa_select(ProductPool)
            .where(ProductPool.category == cat)
            .where(ProductPool.price <= max_price)
        )
        result = await db.execute(q)
        pool_items = result.scalars().all()
        candidates[cat] = [_pool_item_to_candidate(i) for i in pool_items]

    total = sum(len(v) for v in candidates.values())
    if total == 0:
        raise HTTPException(
            status_code=503,
            detail="候选品池为空，请先在「选品库」页面从淘宝导入商品。",
        )

    job_type = f"{req.provider}_select"
    summary = f"选品：{req.theme}（{req.body_type}/{req.season}，预算¥{req.budget}）"
    try:
        async with log_job(db, job_type, summary) as job_entry:
            result, usage = select_outfit(
                candidates=candidates,
                theme=req.theme,
                style=req.style,
                budget=req.budget,
                season=req.season,
                body_type=req.body_type,
                provider=req.provider,
            )
            job_entry.input_tokens = usage.get("input_tokens")
            job_entry.output_tokens = usage.get("output_tokens")
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI selection failed: {str(e)}")

    session_row = Session(
        theme=req.theme,
        style=req.style,
        budget=req.budget,
        season=req.season,
        body_type=req.body_type,
        total_price=result.get("total_price"),
        color_palette=result.get("color_palette"),
        styling_note=result.get("styling_note"),
    )
    db.add(session_row)
    await db.flush()

    for it in result.get("items", []):
        db.add(Item(
            session_id=session_row.id,
            category=it.get("category"),
            item_id=it.get("item_id"),
            title=it.get("title"),
            price=it.get("price"),
            image_url=it.get("image_url"),
            affiliate_url=it.get("affiliate_url"),
            commission=it.get("commission"),
            reason=it.get("reason"),
        ))

    await db.commit()
    return {**result, "session_id": session_row.id}
