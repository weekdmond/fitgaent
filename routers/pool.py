from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from database import get_db
from api.taobao import get_client
from models.product_pool import ProductPool
from agent.tagger import tag_product

router = APIRouter(prefix="/api/pool", tags=["pool"])

CATEGORY_CATS = {"上装": "16", "下装": "1624", "鞋子": "", "配件": ""}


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


@router.post("/search")
async def search_taobao(req: PoolSearchRequest):
    """搜索淘宝，返回预览结果（不存库）"""
    client = get_client()
    items = client.search_items(
        req.keyword,
        cat=CATEGORY_CATS.get(req.category, ""),
        page_size=req.page_size,
    )
    if req.max_price:
        items = [i for i in items if float(i.get("zk_final_price", 999)) <= req.max_price]
    return {"items": items, "total": len(items)}


@router.post("/import")
async def import_to_pool(req: PoolImportRequest, db: AsyncSession = Depends(get_db)):
    """将选中商品导入候选品池"""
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


@router.get("")
async def list_pool(
    category: Optional[str] = None,
    tagged_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """列出候选品池，可按品类/是否已打标过滤"""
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


@router.post("/tag-all")
async def tag_all_untagged(db: AsyncSession = Depends(get_db)):
    """批量对所有未打标商品打标签"""
    result = await db.execute(
        select(ProductPool).where(ProductPool.tags.is_(None))
    )
    items = result.scalars().all()
    count = 0
    for item in items:
        tags = await tag_product(item.title, float(item.price), item.category or "")
        item.tags = tags
        item.tagged_at = datetime.now(timezone.utc)
        count += 1
    await db.commit()
    return {"tagged": count}


@router.post("/{item_id}/tag")
async def tag_pool_item(item_id: int, db: AsyncSession = Depends(get_db)):
    """调用本地 Ollama 对商品打标签"""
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
