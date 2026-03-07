# Product Pool & Smart Select Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将选品从"实时调淘宝→Claude直选"改为"人工建立候选池→本地LLM打标→Claude从池中选品"三段式流程。

**Architecture:**
新增 `product_pool` 表作为候选商品库。人工通过 Web UI 搜索淘宝并导入商品到池中，本地 Ollama 模型异步对每件商品打风格/身型/季节标签，最终 `POST /api/select` 从本地池中按标签筛选候选品再交 Claude Sonnet 4.6 选品，不再实时调淘宝。

**Tech Stack:** FastAPI, SQLAlchemy 2.x async, Alembic, Ollama REST API (localhost:11434), httpx, anthropic SDK, 单页 HTML+JS

---

## Task 1: ProductPool 数据库模型 + Migration

**Files:**
- Create: `models/product_pool.py`
- Modify: `models/__init__.py`
- Modify: `alembic/env.py` (已自动导入 models，无需改动)
- Create: `alembic/versions/<hash>_add_product_pool.py`

**Step 1: 写失败测试**

在 `tests/test_pool_model.py`：

```python
import pytest
from sqlalchemy import select
from models.product_pool import ProductPool

@pytest.mark.asyncio
async def test_create_product_pool_item(db_session):
    item = ProductPool(
        taobao_item_id="abc123",
        title="白色显瘦衬衫",
        price=99.0,
        image_url="https://img.alicdn.com/test.jpg",
        affiliate_url="https://s.click.taobao.com/t1",
        commission_rate="10",
        commission="9.9",
        category="上装",
        source_keyword="梨形 上衣 显瘦",
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    assert item.id is not None
    assert item.tags is None
    assert item.tagged_at is None
```

**Step 2: 运行验证失败**

```bash
pytest tests/test_pool_model.py -v
```
Expected: `ModuleNotFoundError: No module named 'models.product_pool'`

**Step 3: 创建 `models/product_pool.py`**

```python
from typing import Optional
from datetime import datetime
from sqlalchemy import Integer, Text, Numeric, TIMESTAMP, func, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class ProductPool(Base):
    __tablename__ = "product_pool"
    __table_args__ = (UniqueConstraint("taobao_item_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    taobao_item_id: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(Text)
    affiliate_url: Mapped[Optional[str]] = mapped_column(Text)
    commission_rate: Mapped[Optional[str]] = mapped_column(Text)
    commission: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(Text)       # 上装/下装/鞋子/配件
    source_keyword: Mapped[Optional[str]] = mapped_column(Text)
    tags: Mapped[Optional[dict]] = mapped_column(JSONB)         # {"style":[], "body_type":[], "season":[]}
    tagged_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[Optional[datetime]] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
```

**Step 4: 注册到 `models/__init__.py`**

在文件末尾添加：
```python
from models.product_pool import ProductPool  # noqa
```

**Step 5: 生成并运行 migration**

```bash
alembic revision --autogenerate -m "add product_pool"
alembic upgrade head
```

检查生成的 migration 文件确认包含 `product_pool` 表，含 `JSONB` 类型的 `tags` 列。

**Step 6: 运行测试验证通过**

```bash
pytest tests/test_pool_model.py -v
```
Expected: PASS

**Step 7: Commit**

```bash
git add models/product_pool.py models/__init__.py alembic/versions/ tests/test_pool_model.py
git commit -m "feat: add product_pool model and migration"
```

---

## Task 2: Pool Router — 搜索淘宝 & 导入到池

**Files:**
- Create: `routers/pool.py`
- Modify: `main.py`
- Create: `tests/test_routes_pool.py`

**Step 1: 写失败测试**

```python
# tests/test_routes_pool.py
import pytest
from unittest.mock import patch

@pytest.mark.asyncio
async def test_pool_search_returns_list(client):
    mock_items = [
        {"item_id": "id1", "title": "白色衬衫", "zk_final_price": "99.0",
         "pict_url": "https://img.test/1.jpg", "coupon_click_url": "https://s.click.taobao.com/t1",
         "commission_rate": "10", "commission": "9.9", "volume": 100}
    ]
    with patch("routers.pool.get_client") as mock_client:
        mock_client.return_value.search_items.return_value = mock_items
        resp = await client.post("/api/pool/search", json={
            "keyword": "梨形 上衣 显瘦", "category": "上装",
            "max_price": 200, "page_size": 20
        })
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["title"] == "白色衬衫"


@pytest.mark.asyncio
async def test_pool_import_saves_to_db(client):
    payload = {
        "items": [
            {"taobao_item_id": "id1", "title": "白色衬衫", "price": 99.0,
             "image_url": "https://img.test/1.jpg",
             "affiliate_url": "https://s.click.taobao.com/t1",
             "commission_rate": "10", "commission": "9.9",
             "category": "上装", "source_keyword": "梨形 上衣 显瘦"}
        ]
    }
    resp = await client.post("/api/pool/import", json=payload)
    assert resp.status_code == 200
    assert resp.json()["imported"] == 1

    resp2 = await client.get("/api/pool")
    assert resp2.status_code == 200
    assert len(resp2.json()) == 1


@pytest.mark.asyncio
async def test_pool_import_skips_duplicates(client):
    item = {"taobao_item_id": "dup1", "title": "T恤", "price": 50.0,
            "image_url": "", "affiliate_url": "", "commission_rate": "5",
            "commission": "2.5", "category": "上装", "source_keyword": "上衣"}
    await client.post("/api/pool/import", json={"items": [item]})
    resp = await client.post("/api/pool/import", json={"items": [item]})
    assert resp.json()["imported"] == 0
    assert resp.json()["skipped"] == 1
```

**Step 2: 运行验证失败**

```bash
pytest tests/test_routes_pool.py -v
```
Expected: FAIL — `404 Not Found`

**Step 3: 创建 `routers/pool.py`**

```python
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from database import get_db
from api.taobao import get_client
from models.product_pool import ProductPool

router = APIRouter(prefix="/api/pool", tags=["pool"])


class PoolSearchRequest(BaseModel):
    keyword: str
    category: str = "上装"      # 上装/下装/鞋子/配件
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
    CATEGORY_CATS = {"上装": "16", "下装": "1624", "鞋子": "", "配件": ""}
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
        db.add(ProductPool(**it.dict()))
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
            "created_at": str(i.created_at),
        }
        for i in items
    ]


@router.delete("/{item_id}")
async def delete_pool_item(item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(ProductPool, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Not found")
    await db.delete(item)
    await db.commit()
    return {"ok": True}
```

**Step 4: 注册路由到 `main.py`**

在 `main.py` 已有 import 区域添加：
```python
from routers.pool import router as pool_router
```
在 `app.include_router(...)` 区域添加：
```python
app.include_router(pool_router)
```

**Step 5: 运行测试验证通过**

```bash
pytest tests/test_routes_pool.py -v
```
Expected: PASS (3 tests)

**Step 6: Commit**

```bash
git add routers/pool.py main.py tests/test_routes_pool.py
git commit -m "feat: product pool search and import endpoints"
```

---

## Task 3: Tagger Agent — 本地 Ollama LLM 打标签

**Files:**
- Create: `agent/tagger.py`
- Modify: `routers/pool.py` (新增 tag 端点)
- Create: `tests/test_tagger.py`

**前提：** 确认 Ollama 已安装并运行，有可用模型（推荐 `qwen2.5:7b` 或 `llama3.2`）：
```bash
ollama list
```
如果没有模型，先拉取：`ollama pull qwen2.5:7b`

**Step 1: 写失败测试**

```python
# tests/test_tagger.py
import pytest
from unittest.mock import AsyncMock, patch
from agent.tagger import tag_product


@pytest.mark.asyncio
async def test_tag_product_returns_dict():
    mock_resp = {
        "style": ["简约"],
        "body_type": ["梨形", "沙漏形"],
        "season": ["春季", "夏季"],
        "keywords": ["显瘦", "百搭"]
    }
    with patch("agent.tagger.call_ollama", new_callable=AsyncMock) as mock_ollama:
        mock_ollama.return_value = mock_resp
        result = await tag_product("白色V领雪纺衬衫显瘦款", price=89.0, category="上装")
    assert "style" in result
    assert "body_type" in result
    assert "season" in result
    assert isinstance(result["style"], list)


@pytest.mark.asyncio
async def test_tag_product_handles_ollama_failure():
    with patch("agent.tagger.call_ollama", new_callable=AsyncMock) as mock_ollama:
        mock_ollama.side_effect = Exception("Connection refused")
        result = await tag_product("商品标题", price=100.0, category="上装")
    # 失败时返回空标签而非抛出异常
    assert result == {"style": [], "body_type": [], "season": [], "keywords": []}
```

**Step 2: 运行验证失败**

```bash
pytest tests/test_tagger.py -v
```
Expected: `ModuleNotFoundError: No module named 'agent.tagger'`

**Step 3: 创建 `agent/tagger.py`**

```python
import json
import httpx
from typing import Dict, List

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:7b"   # 可改为本地已有模型名

EMPTY_TAGS: Dict[str, List] = {"style": [], "body_type": [], "season": [], "keywords": []}

STYLES = ["简约", "休闲", "复古", "甜美", "街头", "优雅", "运动"]
BODY_TYPES = ["梨形", "苹果形", "沙漏形", "直筒形"]
SEASONS = ["春季", "夏季", "秋季", "冬季"]

TAG_PROMPT = """你是一个服装商品分析专家。分析以下商品，输出JSON格式标签，不要输出其他任何内容。

商品标题：{title}
价格：{price}元
类目：{category}

输出格式（严格JSON，只选择列表中存在的值）：
{{
  "style": {styles},
  "body_type": {body_types},
  "season": {seasons},
  "keywords": ["最多3个描述关键词"]
}}"""


async def call_ollama(prompt: str) -> dict:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "")
        # 提取 JSON
        start = raw.find("{")
        end = raw.rfind("}") + 1
        return json.loads(raw[start:end])


async def tag_product(title: str, price: float, category: str) -> dict:
    prompt = TAG_PROMPT.format(
        title=title, price=price, category=category,
        styles=json.dumps(STYLES, ensure_ascii=False),
        body_types=json.dumps(BODY_TYPES, ensure_ascii=False),
        seasons=json.dumps(SEASONS, ensure_ascii=False),
    )
    try:
        result = await call_ollama(prompt)
        # 确保所有 key 存在
        return {
            "style": result.get("style", []),
            "body_type": result.get("body_type", []),
            "season": result.get("season", []),
            "keywords": result.get("keywords", []),
        }
    except Exception:
        return dict(EMPTY_TAGS)
```

**Step 4: 在 `routers/pool.py` 新增 tag 端点**

在文件顶部 imports 添加：
```python
from datetime import datetime, timezone
from agent.tagger import tag_product
```

在路由末尾添加：
```python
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
```

**Step 5: 运行测试验证通过**

```bash
pytest tests/test_tagger.py -v
```
Expected: PASS

**Step 6: Commit**

```bash
git add agent/tagger.py routers/pool.py tests/test_tagger.py
git commit -m "feat: ollama tagger agent and pool tag endpoints"
```

---

## Task 4: 更新 Select 逻辑 — 从候选池选品

**Files:**
- Modify: `routers/select.py`
- Modify: `prompts/selector/v1.0.md`
- Modify: `tests/test_routes_select.py`

**Step 1: 写失败测试**

在 `tests/test_routes_select.py` 新增：
```python
@pytest.mark.asyncio
async def test_select_from_pool(client, db_session):
    from models.product_pool import ProductPool
    # 预先插入有标签的候选品
    for cat in ["上装", "下装", "鞋子"]:
        db_session.add(ProductPool(
            taobao_item_id=f"pool_{cat}",
            title=f"测试{cat}商品",
            price=99.0,
            category=cat,
            commission_rate="10",
            commission="9.9",
            tags={"style": ["简约"], "body_type": ["梨形"], "season": ["春季"], "keywords": []},
        ))
    await db_session.commit()

    from unittest.mock import patch
    mock_result = {
        "theme": "测试", "total_price": 297,
        "color_palette": ["白色"], "styling_note": "测试搭配",
        "items": [{"category": "上装", "item_id": "pool_上装", "title": "测试上装商品",
                   "price": 99.0, "image_url": "", "affiliate_url": "",
                   "commission": 9.9, "reason": "适合梨形"}]
    }
    with patch("routers.select.select_outfit", return_value=mock_result):
        resp = await client.post("/api/select", json={
            "theme": "梨形春季简约穿搭", "budget": 500,
            "style": "简约", "season": "春季", "body_type": "梨形", "provider": "claude"
        })
    assert resp.status_code == 200
    assert "session_id" in resp.json()
```

**Step 2: 运行验证当前行为**

```bash
pytest tests/test_routes_select.py -v
```
记录当前通过状态。

**Step 3: 修改 `routers/select.py`**

将整个文件替换为如下（从池中选品，不再实时调淘宝）：

```python
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional

from database import get_db
from agent.selector import select_outfit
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
            select(ProductPool)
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
```

**Step 4: 更新 Selector Prompt (`prompts/selector/v1.0.md`)**

在现有 prompt 的"候选商品"部分，说明每个商品可能含 `tags` 字段。在 `## 选品原则` 后追加：

```
5. 优先选择 tags 中 body_type 匹配当前身型、season 匹配当前季节的商品
6. tags.keywords 可作为辅助参考
```

**Step 5: 运行所有测试**

```bash
pytest tests/ -v
```
Expected: 全部 PASS

**Step 6: Commit**

```bash
git add routers/select.py prompts/selector/v1.0.md tests/test_routes_select.py
git commit -m "feat: select from product pool instead of live taobao api"
```

---

## Task 5: Web UI — 新增「选品库」Tab

**Files:**
- Modify: `static/index.html`

**Step 1: 在 `<nav>` 中新增 Tab 按钮**

找到 `<nav>` 标签，在现有 5 个按钮中"选品"后面插入：
```html
<button onclick="showPage('pool', this)">选品库</button>
```

**Step 2: 在 HTML body 中新增选品库页面**

在 `<!-- 历史页 -->` 之前插入：

```html
<!-- 选品库页 -->
<div id="page-pool" class="page">
  <div class="card">
    <h2 style="margin-bottom:16px">从淘宝搜索商品</h2>
    <div style="display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:12px;align-items:end">
      <div class="form-group" style="margin:0">
        <label>搜索关键词</label>
        <input id="pool-keyword" placeholder="梨形 上衣 显瘦" />
      </div>
      <div class="form-group" style="margin:0">
        <label>品类</label>
        <select id="pool-category">
          <option value="上装">上装</option>
          <option value="下装">下装</option>
          <option value="鞋子">鞋子</option>
          <option value="配件">配件</option>
        </select>
      </div>
      <div class="form-group" style="margin:0">
        <label>最高价格（元）</label>
        <input id="pool-max-price" type="number" placeholder="不限" />
      </div>
      <button class="btn" onclick="poolSearch()">搜索</button>
    </div>
  </div>

  <div id="pool-search-result"></div>

  <div style="margin-top:24px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
      <h3>候选品池</h3>
      <div style="display:flex;gap:8px">
        <select id="pool-filter-cat" onchange="loadPool()" style="width:auto;padding:8px">
          <option value="">全部品类</option>
          <option value="上装">上装</option>
          <option value="下装">下装</option>
          <option value="鞋子">鞋子</option>
          <option value="配件">配件</option>
        </select>
        <button class="btn btn-outline" onclick="tagAll()">一键打标</button>
      </div>
    </div>
    <div id="pool-list"><div class="loading">加载中...</div></div>
  </div>
</div>
```

**Step 3: 在 `<script>` 中新增 JS 函数**

在现有 script 末尾追加：

```javascript
// ===== 选品库 =====
let poolSearchItems = [];

async function poolSearch() {
  const keyword = document.getElementById('pool-keyword').value.trim();
  const category = document.getElementById('pool-category').value;
  const maxPrice = document.getElementById('pool-max-price').value;
  if (!keyword) return alert('请输入搜索关键词');

  const el = document.getElementById('pool-search-result');
  el.innerHTML = '<div class="loading">搜索中...</div>';

  const body = { keyword, category, page_size: 20 };
  if (maxPrice) body.max_price = parseFloat(maxPrice);

  const resp = await fetch('/api/pool/search', {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)
  });
  const data = await resp.json();
  poolSearchItems = data.items || [];

  if (!poolSearchItems.length) {
    el.innerHTML = '<div class="loading">未找到商品</div>'; return;
  }

  el.innerHTML = `
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <span>找到 ${poolSearchItems.length} 件商品</span>
        <button class="btn" onclick="importSelected()">导入勾选商品</button>
      </div>
      <div class="item-grid">
        ${poolSearchItems.map((it, i) => `
          <div class="item-card">
            <img src="${it.pict_url}" onerror="this.style.display='none'" />
            <div class="info">
              <label style="display:flex;gap:8px;align-items:flex-start;cursor:pointer">
                <input type="checkbox" data-idx="${i}" checked style="margin-top:2px;width:auto" />
                <span class="title">${it.title}</span>
              </label>
              <div class="price">¥${it.zk_final_price}</div>
              <div style="font-size:12px;color:#888;margin-top:4px">
                佣金率 ${it.commission_rate}% · 销量 ${it.volume}
              </div>
            </div>
          </div>
        `).join('')}
      </div>
    </div>`;
}

async function importSelected() {
  const checkboxes = document.querySelectorAll('#pool-search-result input[type=checkbox]:checked');
  const category = document.getElementById('pool-category').value;
  const keyword = document.getElementById('pool-keyword').value.trim();
  const items = Array.from(checkboxes).map(cb => {
    const it = poolSearchItems[parseInt(cb.dataset.idx)];
    return {
      taobao_item_id: it.item_id,
      title: it.title,
      price: parseFloat(it.zk_final_price),
      image_url: it.pict_url,
      affiliate_url: it.coupon_click_url,
      commission_rate: it.commission_rate,
      commission: it.commission,
      category,
      source_keyword: keyword,
    };
  });
  if (!items.length) return alert('请勾选要导入的商品');
  const resp = await fetch('/api/pool/import', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ items })
  });
  const data = await resp.json();
  alert(`导入 ${data.imported} 件，跳过重复 ${data.skipped} 件`);
  loadPool();
}

async function loadPool() {
  const cat = document.getElementById('pool-filter-cat')?.value || '';
  const url = '/api/pool' + (cat ? `?category=${cat}` : '');
  const resp = await fetch(url);
  const items = await resp.json();
  const el = document.getElementById('pool-list');

  if (!items.length) {
    el.innerHTML = '<div class="loading">池中暂无商品，请先搜索并导入</div>'; return;
  }

  el.innerHTML = `<div class="item-grid">${items.map(it => `
    <div class="item-card">
      <img src="${it.image_url || ''}" onerror="this.style.display='none'" />
      <div class="info">
        <div class="cat">${it.category || ''}</div>
        <div class="title">${it.title}</div>
        <div class="price">¥${it.price}</div>
        <div style="margin-top:6px">
          ${it.tags ? Object.entries(it.tags).flatMap(([k,v])=>v.map(t=>`<span class="tag">${t}</span>`)).join('') : '<span style="color:#aaa;font-size:12px">未打标</span>'}
        </div>
        <div style="display:flex;gap:6px;margin-top:8px">
          <button class="btn btn-outline" style="flex:1;padding:6px" onclick="tagOne(${it.id}, this)">打标</button>
          <button class="btn btn-outline" style="flex:1;padding:6px;color:#c00;border-color:#c00" onclick="deletePoolItem(${it.id})">删除</button>
        </div>
      </div>
    </div>`).join('')}</div>`;
}

async function tagOne(id, btn) {
  btn.disabled = true; btn.textContent = '打标中...';
  await fetch(`/api/pool/${id}/tag`, { method: 'POST' });
  loadPool();
}

async function tagAll() {
  if (!confirm('对所有未打标商品调用本地大模型打标，可能需要几分钟，确认？')) return;
  const resp = await fetch('/api/pool/tag-all', { method: 'POST' });
  const data = await resp.json();
  alert(`已完成 ${data.tagged} 件商品打标`);
  loadPool();
}

async function deletePoolItem(id) {
  if (!confirm('确认从池中删除该商品？')) return;
  await fetch(`/api/pool/${id}`, { method: 'DELETE' });
  loadPool();
}
```

**Step 4: 在 `showPage` 函数中加入 pool 页面加载触发**

找到 JS 中的 `showPage` 函数（或页面切换逻辑），在切换到 pool 页时调用 `loadPool()`。原有逻辑类似：
```javascript
if (name === 'history') loadHistory();
if (name === 'works') loadWorks();
// 新增：
if (name === 'pool') loadPool();
```

**Step 5: 手动验证**

```bash
uvicorn main:app --reload
```
- 打开 http://localhost:8000
- 点击「选品库」Tab
- 输入关键词搜索
- 勾选商品导入
- 点击「打标」或「一键打标」
- 验证商品卡片显示标签

**Step 6: Commit**

```bash
git add static/index.html
git commit -m "feat: product pool UI tab with search, import, and tagging"
```

---

## Task 6: 运行全量测试 & 验证

**Step 1: 运行所有测试**

```bash
pytest tests/ -v --tb=short
```
Expected: 全部 PASS

**Step 2: 端到端验证流程**

1. 启动服务：`uvicorn main:app --reload`
2. 进入「选品库」→ 搜索"梨形 上衣 显瘦"→ 导入 3 件上装
3. 搜索"阔腿裤"→ 导入 2 件下装
4. 搜索"小白鞋 女"→ 导入 2 件鞋子
5. 点击「一键打标」（需 Ollama 运行中）
6. 进入「选品」Tab → 填写主题"梨形春季通勤穿搭"→ 点击"开始选品"
7. 验证返回结果中的商品来自本地候选池

**Step 3: 最终 Commit**

```bash
git add .
git commit -m "feat: complete product pool + smart select refactor"
```

---

## 环境前提检查

运行前确认：
```bash
# Ollama 是否运行
curl http://localhost:11434/api/tags

# 有哪些可用模型
ollama list

# 如无模型，拉取（推荐 7B 级别）
ollama pull qwen2.5:7b
```

如果 Ollama 不可用，`tag_product()` 会返回空标签 `{}` 而不抛异常，系统仍可正常运行（只是没有标签辅助筛选）。
