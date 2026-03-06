from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from database import get_db
from api.taobao import get_client
from agent.keyword_parser import parse_keywords
from agent.filter import filter_items
from agent.selector import select_outfit
from models.session import Session
from models.item import Item

router = APIRouter(prefix="/api", tags=["select"])

BUDGET_SPLIT = {"上装": 0.35, "下装": 0.35, "鞋子": 0.20, "配件": 0.10}
CATEGORY_CATS = {"上装": "16", "下装": "1624", "鞋子": "40", "配件": "50022520"}


class SelectRequest(BaseModel):
    theme: str
    style: str = "简约"
    budget: int = 500
    season: str = "春季"
    body_type: str = "梨形"
    provider: str = "claude"


@router.post("/select")
async def select(req: SelectRequest, db: AsyncSession = Depends(get_db)):
    keywords = parse_keywords(req.theme, req.style, req.season, req.body_type)
    client = get_client()

    candidates = {}
    for cat, kw in keywords.items():
        items = client.search_items(kw, cat=CATEGORY_CATS.get(cat, ""), page_size=20)
        max_price = req.budget * BUDGET_SPLIT[cat]
        candidates[cat] = filter_items(items, max_price=max_price)

    # Check if we got any products at all
    total_candidates = sum(len(v) for v in candidates.values())
    if total_candidates == 0:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=503,
            detail="No products found from Taobao API. Check your API credentials and try again."
        )

    try:
        result = select_outfit(
            candidates=candidates,
            theme=req.theme,
            style=req.style,
            budget=req.budget,
            season=req.season,
            body_type=req.body_type,
            provider=req.provider,
        )
    except Exception as e:
        from fastapi import HTTPException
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
