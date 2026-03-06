# FitAgent Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build FitAgent — an AI-driven fashion content production system with a FastAPI backend, PostgreSQL database, Aliyun OSS file storage, and a single-page Web UI.

**Architecture:** FastAPI serves pure `/api/*` routes plus `static/index.html`. The selection pipeline calls Taobao Alliance API to fetch products, filters them, then uses Claude to pick a final outfit. All structured data goes to PostgreSQL; uploaded media files go to Aliyun OSS with URLs stored in the DB.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy (async), Alembic, asyncpg, anthropic SDK, oss2, pytest, httpx (TestClient)

---

## Task 1: Project Scaffolding

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `main.py`
- Create: `database.py`

**Step 1: Create `requirements.txt`**

```
fastapi
uvicorn[standard]
sqlalchemy[asyncio]
asyncpg
alembic
anthropic
oss2
python-dotenv
requests
python-multipart
pytest
pytest-asyncio
httpx
```

**Step 2: Install dependencies**

```bash
pip install -r requirements.txt
```

**Step 3: Create `.env.example`**

```bash
# Taobao Alliance
APP_KEY=your_app_key
APP_SECRET=your_app_secret
ADZONE_ID=your_adzone_id

# Anthropic
ANTHROPIC_API_KEY=your_key

# PostgreSQL
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/fitagent

# Aliyun OSS
OSS_ACCESS_KEY_ID=your_key
OSS_ACCESS_KEY_SECRET=your_secret
OSS_BUCKET_NAME=your_bucket
OSS_ENDPOINT=https://oss-cn-hangzhou.aliyuncs.com
OSS_BASE_URL=https://your-bucket.oss-cn-hangzhou.aliyuncs.com
```

**Step 4: Create `database.py`**

```python
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session
```

**Step 5: Create minimal `main.py`**

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

app = FastAPI(title="FitAgent")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    return FileResponse("static/index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}
```

**Step 6: Create placeholder `static/index.html`**

```html
<!DOCTYPE html>
<html><body><h1>FitAgent</h1></body></html>
```

**Step 7: Verify server starts**

```bash
uvicorn main:app --reload
```

Visit `http://localhost:8000/health` — expect `{"status":"ok"}`

**Step 8: Commit**

```bash
git init
git add requirements.txt .env.example main.py database.py static/index.html docs/
git commit -m "feat: project scaffolding — FastAPI + DB connection"
```

---

## Task 2: Database Models

**Files:**
- Create: `models/__init__.py`
- Create: `models/session.py`
- Create: `models/item.py`
- Create: `models/prompt.py`
- Create: `models/material.py`
- Create: `models/skill.py`
- Create: `models/work.py`
- Create: `models/analytics.py`
- Create: `alembic.ini` (generated)
- Create: `alembic/` (generated)

**Step 1: Init Alembic**

```bash
alembic init alembic
```

Edit `alembic/env.py` — add these lines after imports:

```python
from database import Base
from models import *  # noqa: F401, F403

# replace the existing target_metadata line:
target_metadata = Base.metadata

# also load .env for the DB URL:
from dotenv import load_dotenv
load_dotenv()
import os
config.set_main_option("sqlalchemy.url", os.getenv("DATABASE_URL").replace("+asyncpg", ""))
```

**Step 2: Write `models/skill.py`** (no FK deps, define first)

```python
from sqlalchemy import Integer, Text, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str | None] = mapped_column(Text)
    type: Mapped[str | None] = mapped_column(Text)
    platform: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

**Step 3: Write `models/session.py`**

```python
from sqlalchemy import Integer, Text, ARRAY, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    theme: Mapped[str] = mapped_column(Text, nullable=False)
    style: Mapped[str | None] = mapped_column(Text)
    budget: Mapped[int | None] = mapped_column(Integer)
    season: Mapped[str | None] = mapped_column(Text)
    body_type: Mapped[str | None] = mapped_column(Text)
    total_price: Mapped[int | None] = mapped_column(Integer)
    color_palette: Mapped[list | None] = mapped_column(ARRAY(Text))
    styling_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

**Step 4: Write `models/item.py`**

```python
from sqlalchemy import Integer, Text, Numeric, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    category: Mapped[str | None] = mapped_column(Text)
    item_id: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    price: Mapped[float | None] = mapped_column(Numeric(10, 2))
    image_url: Mapped[str | None] = mapped_column(Text)
    affiliate_url: Mapped[str | None] = mapped_column(Text)
    commission: Mapped[float | None] = mapped_column(Numeric(10, 2))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

**Step 5: Write `models/prompt.py`**

```python
from sqlalchemy import Integer, Text, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Prompt(Base):
    __tablename__ = "prompts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.id"))
    style_block: Mapped[str | None] = mapped_column(Text)
    midjourney_prompt: Mapped[str | None] = mapped_column(Text)
    nano_banana_prompt: Mapped[str | None] = mapped_column(Text)
    jimeng_prompt: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

**Step 6: Write `models/material.py`**

```python
from sqlalchemy import Integer, Text, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    prompt_id: Mapped[int | None] = mapped_column(ForeignKey("prompts.id"))
    type: Mapped[str | None] = mapped_column(Text)   # 'image' | 'video'
    tool: Mapped[str | None] = mapped_column(Text)   # 'midjourney' | 'nano_banana' | 'jimeng'
    oss_url: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

**Step 7: Write `models/work.py`**

```python
from sqlalchemy import Integer, Text, ARRAY, ForeignKey, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class Work(Base):
    __tablename__ = "works"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str | None] = mapped_column(Text)
    platform: Mapped[str | None] = mapped_column(Text)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.id"))
    prompt_id: Mapped[int | None] = mapped_column(ForeignKey("prompts.id"))
    skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.id"))
    cover_material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id"))
    body_text: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list | None] = mapped_column(ARRAY(Text))
    status: Mapped[str] = mapped_column(Text, default="draft")
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

**Step 8: Write `models/analytics.py`**

```python
from sqlalchemy import Integer, Text, ForeignKey, Date, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class WorkAnalytics(Base):
    __tablename__ = "work_analytics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    work_id: Mapped[int] = mapped_column(ForeignKey("works.id"))
    platform: Mapped[str | None] = mapped_column(Text)
    recorded_at: Mapped[object] = mapped_column(Date, nullable=False)
    views: Mapped[int] = mapped_column(Integer, default=0)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    comments: Mapped[int] = mapped_column(Integer, default=0)
    shares: Mapped[int] = mapped_column(Integer, default=0)
    saves: Mapped[int] = mapped_column(Integer, default=0)
    click_through: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[object] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

**Step 9: Write `models/__init__.py`**

```python
from .session import Session
from .item import Item
from .prompt import Prompt
from .material import Material
from .skill import Skill
from .work import Work
from .analytics import WorkAnalytics

__all__ = ["Session", "Item", "Prompt", "Material", "Skill", "Work", "WorkAnalytics"]
```

**Step 10: Generate and run migration**

```bash
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

Expected: all 7 tables created in PostgreSQL.

**Step 11: Commit**

```bash
git add models/ alembic/ alembic.ini
git commit -m "feat: database models and initial migration"
```

---

## Task 3: Taobao Alliance API Client

**Files:**
- Create: `api/taobao.py`
- Create: `api/__init__.py`
- Create: `tests/test_taobao.py`

**Step 1: Write failing test (with mock)**

```python
# tests/test_taobao.py
from unittest.mock import patch, MagicMock
from api.taobao import TaobaoClient, sign


def test_sign_is_uppercase_md5():
    result = sign({"a": "1", "b": "2"}, "secret")
    assert result == result.upper()
    assert len(result) == 32


def test_sign_includes_secret_wrapping():
    # With secret "S" and params a=1: sign("S" + "a1" + "S")
    import hashlib
    params = {"a": "1"}
    secret = "S"
    expected = hashlib.md5(("S" + "a1" + "S").encode()).hexdigest().upper()
    assert sign(params, secret) == expected


def test_search_items_returns_list():
    client = TaobaoClient("key", "secret", "adzone")
    mock_response = {
        "tbk_dg_item_get_response": {
            "result": {
                "result_list": {
                    "map_data": [
                        {
                            "item_id": "123",
                            "title": "Test Shirt",
                            "pict_url": "http://img.jpg",
                            "zk_final_price": "99.00",
                            "volume": 1000,
                            "url": "http://affiliate.link",
                            "commission_rate": "10.00",
                            "commission": "9.90",
                        }
                    ]
                }
            }
        }
    }
    with patch("api.taobao.requests.get") as mock_get:
        mock_get.return_value = MagicMock(json=lambda: mock_response, status_code=200)
        items = client.search_items("梨形 上衣 显瘦", page_size=20)
    assert len(items) == 1
    assert items[0]["item_id"] == "123"
    assert items[0]["volume"] == 1000
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_taobao.py -v
```

Expected: ImportError — `api.taobao` not found.

**Step 3: Write `api/__init__.py`** (empty)

```python
```

**Step 4: Write `api/taobao.py`**

```python
import hashlib
import time
import requests
import os
from dotenv import load_dotenv

load_dotenv()

TAOBAO_API_URL = "https://eco.taobao.com/router/rest"


def sign(params: dict, app_secret: str) -> str:
    sorted_params = sorted(params.items())
    param_str = "".join(f"{k}{v}" for k, v in sorted_params)
    sign_str = app_secret + param_str + app_secret
    return hashlib.md5(sign_str.encode("utf-8")).hexdigest().upper()


class TaobaoClient:
    def __init__(self, app_key: str, app_secret: str, adzone_id: str):
        self.app_key = app_key
        self.app_secret = app_secret
        self.adzone_id = adzone_id

    def _base_params(self, method: str) -> dict:
        return {
            "app_key": self.app_key,
            "session": "",
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "format": "json",
            "v": "2.0",
            "sign_method": "md5",
            "method": method,
        }

    def search_items(self, keyword: str, cat: str = "", page_size: int = 20, page_no: int = 1) -> list[dict]:
        params = self._base_params("taobao.tbk.dg.item.get")
        params.update({
            "q": keyword,
            "sort": "tk_total_sell_num_d30_desc",
            "page_size": str(page_size),
            "page_no": str(page_no),
            "material_id": "2836",
            "adzone_id": self.adzone_id,
        })
        if cat:
            params["cat"] = cat
        params["sign"] = sign(params, self.app_secret)

        resp = requests.get(TAOBAO_API_URL, params=params, timeout=10)
        data = resp.json()
        try:
            items = (
                data["tbk_dg_item_get_response"]["result"]["result_list"]["map_data"]
            )
            return items
        except (KeyError, TypeError):
            return []


def get_client() -> TaobaoClient:
    return TaobaoClient(
        app_key=os.getenv("APP_KEY", ""),
        app_secret=os.getenv("APP_SECRET", ""),
        adzone_id=os.getenv("ADZONE_ID", ""),
    )
```

**Step 5: Run tests**

```bash
pytest tests/test_taobao.py -v
```

Expected: 3 PASS.

**Step 6: Commit**

```bash
git add api/ tests/test_taobao.py
git commit -m "feat: Taobao Alliance API client with signing"
```

---

## Task 4: Agent — Keyword Parser & Filter

**Files:**
- Create: `agent/__init__.py`
- Create: `agent/keyword_parser.py`
- Create: `agent/filter.py`
- Create: `tests/test_agent.py`

**Step 1: Write failing tests**

```python
# tests/test_agent.py
from agent.keyword_parser import parse_keywords
from agent.filter import filter_items


def test_parse_keywords_returns_four_categories():
    result = parse_keywords("梨形身材春季通勤穿搭", "简约", "春季", "梨形")
    assert set(result.keys()) == {"上装", "下装", "鞋子", "配件"}
    for v in result.values():
        assert isinstance(v, str)
        assert len(v) > 0


def test_filter_removes_low_volume():
    items = [
        {"volume": 100, "zk_final_price": "89.00", "commission_rate": "10"},
        {"volume": 600, "zk_final_price": "89.00", "commission_rate": "10"},
    ]
    result = filter_items(items, max_price=200, min_volume=500)
    assert len(result) == 1
    assert result[0]["volume"] == 600


def test_filter_removes_over_budget():
    items = [
        {"volume": 600, "zk_final_price": "300.00", "commission_rate": "10"},
        {"volume": 600, "zk_final_price": "89.00", "commission_rate": "10"},
    ]
    result = filter_items(items, max_price=200, min_volume=500)
    assert len(result) == 1
    assert result[0]["zk_final_price"] == "89.00"


def test_filter_removes_zero_commission():
    items = [
        {"volume": 600, "zk_final_price": "89.00", "commission_rate": "0"},
        {"volume": 600, "zk_final_price": "89.00", "commission_rate": "10"},
    ]
    result = filter_items(items, max_price=200, min_volume=500)
    assert len(result) == 1


def test_filter_caps_at_three():
    items = [
        {"volume": 600, "zk_final_price": "89.00", "commission_rate": "10"}
    ] * 10
    result = filter_items(items, max_price=200, min_volume=500)
    assert len(result) == 3
```

**Step 2: Run to verify failure**

```bash
pytest tests/test_agent.py -v
```

Expected: ImportError.

**Step 3: Write `agent/__init__.py`** (empty)

```python
```

**Step 4: Write `agent/keyword_parser.py`**

```python
# MVP: hardcoded keyword templates
TEMPLATES = {
    "梨形": {
        "上装": "{season} 梨形身材 上衣 显瘦 {style}",
        "下装": "梨形 阔腿裤 高腰 {season} {style}",
        "鞋子": "{style} 小白鞋 女 {season}",
        "配件": "{style} 包包 通勤 女",
    },
    "苹果形": {
        "上装": "{season} 苹果形 上衣 遮肚 {style}",
        "下装": "苹果形 直筒裤 {season} {style}",
        "鞋子": "{style} 女鞋 {season}",
        "配件": "{style} 包包 女",
    },
}
DEFAULT_TEMPLATE = {
    "上装": "{season} 女 上衣 显瘦 {style}",
    "下装": "{season} 女 裤子 {style}",
    "鞋子": "{style} 女鞋 {season}",
    "配件": "{style} 包包 女",
}


def parse_keywords(theme: str, style: str, season: str, body_type: str) -> dict[str, str]:
    template = TEMPLATES.get(body_type, DEFAULT_TEMPLATE)
    return {
        cat: kw.format(season=season, style=style, theme=theme)
        for cat, kw in template.items()
    }
```

**Step 5: Write `agent/filter.py`**

```python
def filter_items(items: list[dict], max_price: float, min_volume: int = 500) -> list[dict]:
    result = []
    for item in items:
        try:
            price = float(item.get("zk_final_price", 0) or 0)
            volume = int(item.get("volume", 0) or 0)
            commission_rate = float(item.get("commission_rate", 0) or 0)
        except (ValueError, TypeError):
            continue

        if volume < min_volume:
            continue
        if price > max_price:
            continue
        if commission_rate <= 0:
            continue

        result.append(item)
        if len(result) == 3:
            break

    return result
```

**Step 6: Run tests**

```bash
pytest tests/test_agent.py -v
```

Expected: 5 PASS.

**Step 7: Commit**

```bash
git add agent/ tests/test_agent.py
git commit -m "feat: keyword parser and product filter"
```

---

## Task 5: Agent — Claude Selector

**Files:**
- Create: `agent/selector.py`
- Create: `prompts/selector/v1.0.md`
- Modify: `tests/test_agent.py` (add selector test)

**Step 1: Write `prompts/selector/v1.0.md`**

```markdown
你是一位专业穿搭造型师，擅长根据身型和风格为用户挑选最合适的服装搭配。

## 任务
从以下候选商品中，每个品类各选 1 件，组成一套完整搭配。

## 选品原则
1. 颜色搭配协调，主色不超过 3 个
2. 风格统一，符合穿搭主题
3. 价格总和不超过预算
4. 说明每件单品为何适合该身型

## 输入格式
主题：{theme}
身型：{body_type}
风格：{style}
季节：{season}
预算：{budget}元

候选商品（JSON）：
{candidates_json}

## 输出格式（严格 JSON，无其他文字）
{
  "theme": "...",
  "total_price": 数字,
  "color_palette": ["色1", "色2", "色3"],
  "styling_note": "整体搭配说明",
  "items": [
    {
      "category": "上装",
      "item_id": "...",
      "title": "...",
      "price": 数字,
      "image_url": "...",
      "affiliate_url": "...",
      "commission": 数字,
      "reason": "适合该身型的理由"
    }
  ]
}
```

**Step 2: Add selector test to `tests/test_agent.py`**

```python
from unittest.mock import MagicMock, patch
from agent.selector import select_outfit


def test_select_outfit_returns_structured_result():
    candidates = {
        "上装": [{"item_id": "1", "title": "衬衫", "zk_final_price": "89", "pict_url": "http://a.jpg", "url": "http://link1", "commission": "8.9", "volume": 1000, "commission_rate": "10"}],
        "下装": [{"item_id": "2", "title": "阔腿裤", "zk_final_price": "129", "pict_url": "http://b.jpg", "url": "http://link2", "commission": "12.9", "volume": 800, "commission_rate": "10"}],
        "鞋子": [{"item_id": "3", "title": "小白鞋", "zk_final_price": "79", "pict_url": "http://c.jpg", "url": "http://link3", "commission": "7.9", "volume": 600, "commission_rate": "10"}],
        "配件": [{"item_id": "4", "title": "帆布包", "zk_final_price": "39", "pict_url": "http://d.jpg", "url": "http://link4", "commission": "3.9", "volume": 500, "commission_rate": "10"}],
    }
    mock_text = '{"theme":"test","total_price":336,"color_palette":["白","黑"],"styling_note":"note","items":[{"category":"上装","item_id":"1","title":"衬衫","price":89,"image_url":"http://a.jpg","affiliate_url":"http://link1","commission":8.9,"reason":"适合"}]}'

    with patch("agent.selector.anthropic.Anthropic") as MockClient:
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        mock_client.messages.create.return_value = MagicMock(
            content=[MagicMock(text=mock_text)]
        )
        result = select_outfit(
            candidates=candidates,
            theme="梨形身材春季通勤穿搭",
            style="简约",
            budget=500,
            season="春季",
            body_type="梨形",
        )

    assert "items" in result
    assert result["total_price"] == 336
```

**Step 3: Run to verify failure**

```bash
pytest tests/test_agent.py::test_select_outfit_returns_structured_result -v
```

**Step 4: Write `agent/selector.py`**

```python
import json
import os
import anthropic
from pathlib import Path

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "selector" / "v1.0.md"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def select_outfit(
    candidates: dict[str, list[dict]],
    theme: str,
    style: str,
    budget: int,
    season: str,
    body_type: str,
) -> dict:
    prompt_template = _load_prompt()
    candidates_json = json.dumps(candidates, ensure_ascii=False, indent=2)

    prompt = prompt_template.format(
        theme=theme,
        body_type=body_type,
        style=style,
        season=season,
        budget=budget,
        candidates_json=candidates_json,
    )

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )

    text = message.content[0].text
    # Strip markdown code fences if present
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    return json.loads(text.strip())
```

**Step 5: Run all agent tests**

```bash
pytest tests/test_agent.py -v
```

Expected: 6 PASS.

**Step 6: Commit**

```bash
git add agent/selector.py prompts/ tests/test_agent.py
git commit -m "feat: Claude selector agent"
```

---

## Task 6: OSS Storage Module

**Files:**
- Create: `storage/__init__.py`
- Create: `storage/oss.py`
- Create: `tests/test_oss.py`

**Step 1: Write failing test**

```python
# tests/test_oss.py
from unittest.mock import patch, MagicMock
from storage.oss import OSSClient


def test_upload_returns_url():
    with patch("storage.oss.oss2.Auth") as MockAuth, \
         patch("storage.oss.oss2.Bucket") as MockBucket:
        mock_bucket = MagicMock()
        MockBucket.return_value = mock_bucket
        mock_bucket.put_object.return_value = MagicMock(status=200)

        client = OSSClient("key", "secret", "bucket", "https://endpoint", "https://base")
        url = client.upload_file(b"data", "materials/test.jpg", "image/jpeg")

    assert url == "https://base/materials/test.jpg"
    mock_bucket.put_object.assert_called_once()
```

**Step 2: Run to verify failure**

```bash
pytest tests/test_oss.py -v
```

**Step 3: Write `storage/__init__.py`** (empty)

**Step 4: Write `storage/oss.py`**

```python
import oss2
import os
from dotenv import load_dotenv

load_dotenv()


class OSSClient:
    def __init__(self, access_key_id: str, access_key_secret: str,
                 bucket_name: str, endpoint: str, base_url: str):
        self.base_url = base_url.rstrip("/")
        auth = oss2.Auth(access_key_id, access_key_secret)
        self.bucket = oss2.Bucket(auth, endpoint, bucket_name)

    def upload_file(self, data: bytes, object_key: str, content_type: str) -> str:
        self.bucket.put_object(object_key, data, headers={"Content-Type": content_type})
        return f"{self.base_url}/{object_key}"


def get_oss_client() -> OSSClient:
    return OSSClient(
        access_key_id=os.getenv("OSS_ACCESS_KEY_ID", ""),
        access_key_secret=os.getenv("OSS_ACCESS_KEY_SECRET", ""),
        bucket_name=os.getenv("OSS_BUCKET_NAME", ""),
        endpoint=os.getenv("OSS_ENDPOINT", ""),
        base_url=os.getenv("OSS_BASE_URL", ""),
    )
```

**Step 5: Run test**

```bash
pytest tests/test_oss.py -v
```

Expected: 1 PASS.

**Step 6: Commit**

```bash
git add storage/ tests/test_oss.py
git commit -m "feat: Aliyun OSS storage client"
```

---

## Task 7: Router — /api/select (Core Pipeline)

**Files:**
- Create: `routers/__init__.py`
- Create: `routers/select.py`
- Create: `tests/test_routes_select.py`
- Modify: `main.py`

**Step 1: Write failing test**

```python
# tests/test_routes_select.py
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock, MagicMock
from main import app


MOCK_RESULT = {
    "theme": "梨形身材春季通勤穿搭",
    "total_price": 336,
    "color_palette": ["米白", "卡其"],
    "styling_note": "经典搭配",
    "items": [
        {"category": "上装", "item_id": "1", "title": "衬衫", "price": 89,
         "image_url": "http://a.jpg", "affiliate_url": "http://link1",
         "commission": 8.9, "reason": "适合梨形"}
    ],
}


@pytest.mark.asyncio
async def test_select_returns_result():
    with patch("routers.select.get_client") as mock_tb, \
         patch("routers.select.select_outfit", return_value=MOCK_RESULT), \
         patch("routers.select.get_db"):
        mock_tb.return_value.search_items.return_value = [
            {"item_id": "1", "volume": 600, "zk_final_price": "89.00",
             "commission_rate": "10", "title": "衬衫", "pict_url": "http://a.jpg",
             "url": "http://link1", "commission": "8.9"}
        ]

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/select", json={
                "theme": "梨形身材春季通勤穿搭",
                "style": "简约",
                "budget": 500,
                "season": "春季",
                "body_type": "梨形",
            })

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "session_id" in data
```

**Step 2: Run to verify failure**

```bash
pytest tests/test_routes_select.py -v
```

**Step 3: Write `routers/__init__.py`** (empty)

**Step 4: Write `routers/select.py`**

```python
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import insert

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


@router.post("/select")
async def select(req: SelectRequest, db: AsyncSession = Depends(get_db)):
    keywords = parse_keywords(req.theme, req.style, req.season, req.body_type)
    client = get_client()

    candidates: dict[str, list] = {}
    for cat, kw in keywords.items():
        items = client.search_items(kw, cat=CATEGORY_CATS.get(cat, ""), page_size=20)
        max_price = req.budget * BUDGET_SPLIT[cat]
        candidates[cat] = filter_items(items, max_price=max_price)

    result = select_outfit(
        candidates=candidates,
        theme=req.theme,
        style=req.style,
        budget=req.budget,
        season=req.season,
        body_type=req.body_type,
    )

    # Persist to DB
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

**Step 5: Register router in `main.py`**

```python
from routers.select import router as select_router
app.include_router(select_router)
```

**Step 6: Add `pytest.ini` for asyncio**

```ini
[pytest]
asyncio_mode = auto
```

**Step 7: Run test**

```bash
pytest tests/test_routes_select.py -v
```

Expected: 1 PASS.

**Step 8: Commit**

```bash
git add routers/ tests/test_routes_select.py main.py pytest.ini
git commit -m "feat: /api/select — core selection pipeline"
```

---

## Task 8: Routers — Sessions & Materials

**Files:**
- Create: `routers/sessions.py`
- Create: `tests/test_routes_sessions.py`
- Modify: `main.py`

**Step 1: Write failing tests**

```python
# tests/test_routes_sessions.py
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock, AsyncMock
from main import app


@pytest.mark.asyncio
async def test_get_sessions_returns_list():
    with patch("routers.sessions.get_db"):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/sessions")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_upload_material_returns_oss_url():
    with patch("routers.sessions.get_oss_client") as mock_oss, \
         patch("routers.sessions.get_db"):
        mock_oss.return_value.upload_file.return_value = "https://oss.example.com/mat.jpg"
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/sessions/1/materials",
                files={"file": ("test.jpg", b"imagedata", "image/jpeg")},
                data={"type": "image", "tool": "midjourney"},
            )
    assert response.status_code == 200
    assert "oss_url" in response.json()
```

**Step 2: Run to verify failure**

```bash
pytest tests/test_routes_sessions.py -v
```

**Step 3: Write `routers/sessions.py`**

```python
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.session import Session
from models.item import Item
from models.material import Material
from storage.oss import get_oss_client

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.get("")
async def list_sessions(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Session).order_by(Session.created_at.desc()).limit(50))
    sessions = result.scalars().all()
    return [
        {"id": s.id, "theme": s.theme, "total_price": s.total_price,
         "created_at": str(s.created_at)}
        for s in sessions
    ]


@router.get("/{session_id}")
async def get_session(session_id: int, db: AsyncSession = Depends(get_db)):
    s = await db.get(Session, session_id)
    if not s:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Session not found")

    items_result = await db.execute(select(Item).where(Item.session_id == session_id))
    items = items_result.scalars().all()

    return {
        "id": s.id, "theme": s.theme, "style": s.style, "budget": s.budget,
        "season": s.season, "body_type": s.body_type,
        "total_price": s.total_price, "color_palette": s.color_palette,
        "styling_note": s.styling_note, "created_at": str(s.created_at),
        "items": [
            {"id": it.id, "category": it.category, "title": it.title,
             "price": float(it.price or 0), "image_url": it.image_url,
             "affiliate_url": it.affiliate_url, "reason": it.reason}
            for it in items
        ],
    }


@router.post("/{session_id}/materials")
async def upload_material(
    session_id: int,
    file: UploadFile = File(...),
    type: str = Form(...),
    tool: str = Form(...),
    prompt_id: int | None = Form(None),
    db: AsyncSession = Depends(get_db),
):
    data = await file.read()
    ext = file.filename.rsplit(".", 1)[-1] if "." in file.filename else "bin"
    object_key = f"materials/{session_id}/{uuid.uuid4()}.{ext}"

    oss = get_oss_client()
    oss_url = oss.upload_file(data, object_key, file.content_type or "application/octet-stream")

    material = Material(
        session_id=session_id,
        prompt_id=prompt_id,
        type=type,
        tool=tool,
        oss_url=oss_url,
    )
    db.add(material)
    await db.commit()
    await db.refresh(material)

    return {"id": material.id, "oss_url": oss_url}
```

**Step 4: Register in `main.py`**

```python
from routers.sessions import router as sessions_router
app.include_router(sessions_router)
```

**Step 5: Run tests**

```bash
pytest tests/test_routes_sessions.py -v
```

Expected: 2 PASS.

**Step 6: Commit**

```bash
git add routers/sessions.py tests/test_routes_sessions.py main.py
git commit -m "feat: sessions and materials upload endpoints"
```

---

## Task 9: Routers — Skills, Works, Analytics

**Files:**
- Create: `routers/skills.py`
- Create: `routers/works.py`
- Create: `routers/analytics.py`
- Create: `tests/test_routes_works.py`
- Modify: `main.py`

**Step 1: Write `routers/skills.py`**

```python
from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.skill import Skill

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.post("")
async def upload_skill(
    name: str = Form(...),
    version: str = Form(None),
    type: str = Form(None),
    platform: str = Form(None),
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
    return [{"id": s.id, "name": s.name, "type": s.type, "platform": s.platform,
             "version": s.version, "created_at": str(s.created_at)} for s in skills]


@router.get("/{skill_id}")
async def get_skill(skill_id: int, db: AsyncSession = Depends(get_db)):
    s = await db.get(Skill, skill_id)
    if not s:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"id": s.id, "name": s.name, "type": s.type, "platform": s.platform,
            "version": s.version, "content": s.content}
```

**Step 2: Write `routers/works.py`**

```python
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.work import Work

router = APIRouter(prefix="/api/works", tags=["works"])


class WorkCreate(BaseModel):
    title: str | None = None
    platform: str | None = None
    session_id: int | None = None
    prompt_id: int | None = None
    skill_id: int | None = None
    cover_material_id: int | None = None
    body_text: str | None = None
    tags: list[str] | None = None


class WorkUpdate(BaseModel):
    title: str | None = None
    body_text: str | None = None
    tags: list[str] | None = None
    status: str | None = None
    cover_material_id: int | None = None


@router.post("")
async def create_work(payload: WorkCreate, db: AsyncSession = Depends(get_db)):
    work = Work(**payload.model_dump())
    db.add(work)
    await db.commit()
    await db.refresh(work)
    return {"id": work.id, "status": work.status}


@router.get("")
async def list_works(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Work).order_by(Work.created_at.desc()).limit(50))
    works = result.scalars().all()
    return [{"id": w.id, "title": w.title, "platform": w.platform,
             "status": w.status, "created_at": str(w.created_at)} for w in works]


@router.get("/{work_id}")
async def get_work(work_id: int, db: AsyncSession = Depends(get_db)):
    w = await db.get(Work, work_id)
    if not w:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Work not found")
    return {
        "id": w.id, "title": w.title, "platform": w.platform,
        "session_id": w.session_id, "prompt_id": w.prompt_id,
        "body_text": w.body_text, "tags": w.tags,
        "status": w.status, "cover_material_id": w.cover_material_id,
        "created_at": str(w.created_at),
    }


@router.patch("/{work_id}")
async def update_work(work_id: int, payload: WorkUpdate, db: AsyncSession = Depends(get_db)):
    w = await db.get(Work, work_id)
    if not w:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Work not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(w, k, v)
    await db.commit()
    return {"id": w.id, "status": w.status}
```

**Step 3: Write `routers/analytics.py`**

```python
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import date

from database import get_db
from models.analytics import WorkAnalytics

router = APIRouter(prefix="/api", tags=["analytics"])


class AnalyticsCreate(BaseModel):
    platform: str | None = None
    recorded_at: date
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saves: int = 0
    click_through: int = 0


@router.post("/works/{work_id}/analytics")
async def add_analytics(work_id: int, payload: AnalyticsCreate, db: AsyncSession = Depends(get_db)):
    row = WorkAnalytics(work_id=work_id, **payload.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id}


@router.get("/works/{work_id}/analytics")
async def get_analytics(work_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(WorkAnalytics).where(WorkAnalytics.work_id == work_id).order_by(WorkAnalytics.recorded_at)
    )
    rows = result.scalars().all()
    return [{"recorded_at": str(r.recorded_at), "views": r.views, "likes": r.likes,
             "comments": r.comments, "shares": r.shares, "saves": r.saves} for r in rows]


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
```

**Step 4: Register all routers in `main.py`**

```python
from routers.skills import router as skills_router
from routers.works import router as works_router
from routers.analytics import router as analytics_router

app.include_router(skills_router)
app.include_router(works_router)
app.include_router(analytics_router)
```

**Step 5: Write smoke test**

```python
# tests/test_routes_works.py
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch
from main import app


@pytest.mark.asyncio
async def test_works_list_empty():
    with patch("routers.works.get_db"):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/works")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_analytics_summary():
    with patch("routers.analytics.get_db"):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/analytics/summary")
    assert response.status_code == 200
```

**Step 6: Run all tests**

```bash
pytest tests/ -v
```

Expected: all PASS.

**Step 7: Commit**

```bash
git add routers/skills.py routers/works.py routers/analytics.py tests/test_routes_works.py main.py
git commit -m "feat: skills, works, and analytics endpoints"
```

---

## Task 10: Web UI — index.html

**Files:**
- Modify: `static/index.html`

Replace the placeholder with a full single-page UI. The page has 5 sections navigated by a tab bar.

**Step 1: Write `static/index.html`**

```html
<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FitAgent</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
         background: #f5f5f5; color: #222; }
  nav { background: #fff; border-bottom: 1px solid #e0e0e0; display: flex; gap: 0; }
  nav button { flex: 1; padding: 14px; border: none; background: none; cursor: pointer;
               font-size: 14px; color: #666; border-bottom: 3px solid transparent; }
  nav button.active { color: #000; border-bottom-color: #000; font-weight: 600; }
  .page { display: none; max-width: 960px; margin: 0 auto; padding: 24px 16px; }
  .page.active { display: block; }
  .form-group { margin-bottom: 16px; }
  label { display: block; font-size: 13px; color: #555; margin-bottom: 6px; }
  input, select { width: 100%; padding: 10px 12px; border: 1px solid #ddd;
                  border-radius: 8px; font-size: 14px; }
  .btn { padding: 12px 24px; background: #000; color: #fff; border: none;
         border-radius: 8px; cursor: pointer; font-size: 14px; }
  .btn:disabled { background: #999; cursor: default; }
  .btn-outline { background: #fff; color: #000; border: 1px solid #000; }
  .card { background: #fff; border-radius: 12px; padding: 16px; margin-bottom: 16px;
          box-shadow: 0 1px 4px rgba(0,0,0,.08); }
  .item-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 16px; }
  .item-card { background: #fff; border-radius: 12px; overflow: hidden;
               box-shadow: 0 1px 4px rgba(0,0,0,.08); }
  .item-card img { width: 100%; aspect-ratio: 1; object-fit: cover; background: #eee; }
  .item-card .info { padding: 12px; }
  .item-card .cat { font-size: 11px; color: #888; margin-bottom: 4px; }
  .item-card .title { font-size: 13px; font-weight: 500; margin-bottom: 6px;
                      display: -webkit-box; -webkit-line-clamp: 2;
                      -webkit-box-orient: vertical; overflow: hidden; }
  .item-card .price { font-size: 16px; font-weight: 700; color: #e53; }
  .item-card .reason { font-size: 12px; color: #666; margin-top: 6px; }
  .item-card a { display: block; margin-top: 8px; font-size: 12px; color: #1a73e8; }
  .loading { text-align: center; padding: 48px; color: #999; }
  .tag { display: inline-block; background: #f0f0f0; border-radius: 4px;
         padding: 2px 8px; font-size: 12px; margin: 2px; }
  .status-badge { padding: 2px 8px; border-radius: 4px; font-size: 12px; }
  .status-draft { background: #fff3cd; color: #856404; }
  .status-ready { background: #d4edda; color: #155724; }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid #eee; font-size: 14px; }
  th { font-weight: 600; color: #555; font-size: 12px; }
</style>
</head>
<body>

<nav>
  <button class="active" onclick="showPage('select')">选品</button>
  <button onclick="showPage('history')">历史</button>
  <button onclick="showPage('works')">作品</button>
  <button onclick="showPage('skills')">Skills</button>
  <button onclick="showPage('analytics')">数据</button>
</nav>

<!-- 选品页 -->
<div id="page-select" class="page active">
  <div class="card">
    <h2 style="margin-bottom:16px">新建选品</h2>
    <div class="form-group">
      <label>穿搭主题</label>
      <input id="theme" placeholder="例：梨形身材春季通勤穿搭" />
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
      <div class="form-group">
        <label>风格</label>
        <select id="style">
          <option>简约</option><option>休闲</option><option>复古</option><option>甜美</option>
        </select>
      </div>
      <div class="form-group">
        <label>季节</label>
        <select id="season">
          <option>春季</option><option>夏季</option><option>秋季</option><option>冬季</option>
        </select>
      </div>
      <div class="form-group">
        <label>身型</label>
        <select id="body_type">
          <option>梨形</option><option>苹果形</option><option>沙漏形</option><option>直筒形</option>
        </select>
      </div>
      <div class="form-group">
        <label>预算（元）</label>
        <input id="budget" type="number" value="500" />
      </div>
    </div>
    <button class="btn" id="btn-select" onclick="doSelect()">开始选品</button>
  </div>
  <div id="select-result"></div>
</div>

<!-- 历史页 -->
<div id="page-history" class="page">
  <h2 style="margin-bottom:16px">选品历史</h2>
  <div id="history-list"><div class="loading">加载中...</div></div>
</div>

<!-- 作品页 -->
<div id="page-works" class="page">
  <h2 style="margin-bottom:16px">作品管理</h2>
  <div id="works-list"><div class="loading">加载中...</div></div>
</div>

<!-- Skills 页 -->
<div id="page-skills" class="page">
  <div class="card">
    <h2 style="margin-bottom:16px">上传 Skill</h2>
    <div class="form-group"><label>名称</label><input id="skill-name" /></div>
    <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px">
      <div class="form-group">
        <label>版本</label><input id="skill-version" placeholder="v1.0" />
      </div>
      <div class="form-group">
        <label>类型</label>
        <select id="skill-type">
          <option value="prompt_generator">prompt_generator</option>
          <option value="copywriter">copywriter</option>
          <option value="style_analyzer">style_analyzer</option>
        </select>
      </div>
      <div class="form-group">
        <label>平台</label>
        <select id="skill-platform">
          <option value="general">general</option>
          <option value="xiaohongshu">小红书</option>
          <option value="douyin">抖音</option>
        </select>
      </div>
    </div>
    <div class="form-group">
      <label>Skill 文件（.md）</label>
      <input type="file" id="skill-file" accept=".md,.txt" />
    </div>
    <button class="btn" onclick="uploadSkill()">上传</button>
  </div>
  <div id="skills-list" style="margin-top:16px"></div>
</div>

<!-- 数据看板页 -->
<div id="page-analytics" class="page">
  <h2 style="margin-bottom:16px">数据看板</h2>
  <div id="analytics-summary"></div>
</div>

<script>
// ── 导航 ──
function showPage(name) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
  document.getElementById('page-' + name).classList.add('active');
  event.target.classList.add('active');
  if (name === 'history') loadHistory();
  if (name === 'works') loadWorks();
  if (name === 'skills') loadSkills();
  if (name === 'analytics') loadAnalytics();
}

// ── 选品 ──
async function doSelect() {
  const btn = document.getElementById('btn-select');
  btn.disabled = true; btn.textContent = '选品中...';
  document.getElementById('select-result').innerHTML = '<div class="loading">正在调用 AI 选品，约 15-30 秒...</div>';
  try {
    const res = await fetch('/api/select', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        theme: document.getElementById('theme').value,
        style: document.getElementById('style').value,
        season: document.getElementById('season').value,
        body_type: document.getElementById('body_type').value,
        budget: parseInt(document.getElementById('budget').value),
      }),
    });
    const data = await res.json();
    renderSelectResult(data);
  } catch (e) {
    document.getElementById('select-result').innerHTML = '<div class="card" style="color:red">错误：' + e.message + '</div>';
  }
  btn.disabled = false; btn.textContent = '开始选品';
}

function renderSelectResult(data) {
  const palette = (data.color_palette || []).map(c => `<span class="tag">${c}</span>`).join('');
  let html = `
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <div>
          <div style="font-weight:600;font-size:16px">${data.theme}</div>
          <div style="color:#888;font-size:13px;margin-top:4px">总价 ¥${data.total_price} · Session #${data.session_id}</div>
        </div>
        <div>${palette}</div>
      </div>
      <div style="color:#555;font-size:14px;margin-bottom:16px">${data.styling_note || ''}</div>
      <div class="item-grid">
        ${(data.items || []).map(renderItemCard).join('')}
      </div>
    </div>`;
  document.getElementById('select-result').innerHTML = html;
}

function renderItemCard(item) {
  return `<div class="item-card">
    <img src="${item.image_url || ''}" alt="${item.title}" onerror="this.style.background='#eee'">
    <div class="info">
      <div class="cat">${item.category}</div>
      <div class="title">${item.title}</div>
      <div class="price">¥${item.price}</div>
      <div class="reason">${item.reason || ''}</div>
      <a href="${item.affiliate_url}" target="_blank">推广链接 →</a>
    </div>
  </div>`;
}

// ── 历史 ──
async function loadHistory() {
  const res = await fetch('/api/sessions');
  const sessions = await res.json();
  if (!sessions.length) {
    document.getElementById('history-list').innerHTML = '<div class="card">暂无历史记录</div>';
    return;
  }
  document.getElementById('history-list').innerHTML = sessions.map(s => `
    <div class="card" style="cursor:pointer" onclick="loadSessionDetail(${s.id}, this)">
      <div style="display:flex;justify-content:space-between">
        <div style="font-weight:500">${s.theme}</div>
        <div style="color:#888;font-size:13px">¥${s.total_price || '-'}</div>
      </div>
      <div style="color:#999;font-size:12px;margin-top:4px">${s.created_at}</div>
      <div id="session-detail-${s.id}"></div>
    </div>`).join('');
}

async function loadSessionDetail(id, el) {
  const detailEl = document.getElementById('session-detail-' + id);
  if (detailEl.innerHTML) { detailEl.innerHTML = ''; return; }
  detailEl.innerHTML = '<div style="padding:8px;color:#999">加载中...</div>';
  const res = await fetch('/api/sessions/' + id);
  const data = await res.json();
  detailEl.innerHTML = `<div style="margin-top:12px"><div class="item-grid">${(data.items||[]).map(renderItemCard).join('')}</div></div>`;
}

// ── 作品 ──
async function loadWorks() {
  const res = await fetch('/api/works');
  const works = await res.json();
  if (!works.length) {
    document.getElementById('works-list').innerHTML = '<div class="card">暂无作品</div>';
    return;
  }
  document.getElementById('works-list').innerHTML = `
    <table><thead><tr><th>ID</th><th>标题</th><th>平台</th><th>状态</th><th>创建时间</th></tr></thead>
    <tbody>${works.map(w => `
      <tr>
        <td>${w.id}</td>
        <td>${w.title || '-'}</td>
        <td>${w.platform || '-'}</td>
        <td><span class="status-badge status-${w.status}">${w.status}</span></td>
        <td style="color:#999;font-size:12px">${w.created_at}</td>
      </tr>`).join('')}
    </tbody></table>`;
}

// ── Skills ──
async function uploadSkill() {
  const file = document.getElementById('skill-file').files[0];
  if (!file) { alert('请选择文件'); return; }
  const form = new FormData();
  form.append('name', document.getElementById('skill-name').value);
  form.append('version', document.getElementById('skill-version').value);
  form.append('type', document.getElementById('skill-type').value);
  form.append('platform', document.getElementById('skill-platform').value);
  form.append('file', file);
  await fetch('/api/skills', { method: 'POST', body: form });
  loadSkills();
}

async function loadSkills() {
  const res = await fetch('/api/skills');
  const skills = await res.json();
  if (!skills.length) {
    document.getElementById('skills-list').innerHTML = '<div class="card">暂无 Skills</div>';
    return;
  }
  document.getElementById('skills-list').innerHTML = skills.map(s => `
    <div class="card">
      <div style="display:flex;justify-content:space-between">
        <div style="font-weight:500">${s.name} <span style="color:#999;font-weight:400">${s.version||''}</span></div>
        <div><span class="tag">${s.type||''}</span> <span class="tag">${s.platform||''}</span></div>
      </div>
    </div>`).join('');
}

// ── 数据 ──
async function loadAnalytics() {
  const res = await fetch('/api/analytics/summary');
  const data = await res.json();
  document.getElementById('analytics-summary').innerHTML = `
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:16px">
      ${[['总曝光', data.total_views], ['总点赞', data.total_likes],
         ['总收藏', data.total_saves], ['作品数', data.works_with_data]]
        .map(([label, val]) => `
        <div class="card" style="text-align:center">
          <div style="font-size:28px;font-weight:700">${val}</div>
          <div style="color:#888;font-size:13px;margin-top:4px">${label}</div>
        </div>`).join('')}
    </div>`;
}
</script>
</body>
</html>
```

**Step 2: Start server and verify UI manually**

```bash
uvicorn main:app --reload
```

Open `http://localhost:8000` — verify all 5 tabs render without errors.

**Step 3: Commit**

```bash
git add static/index.html
git commit -m "feat: single-page Web UI with 5 tabs"
```

---

## Task 11: End-to-End Smoke Test

**Step 1: Run all tests**

```bash
pytest tests/ -v
```

Expected: all PASS.

**Step 2: Manual smoke test (requires real API keys in .env)**

```bash
uvicorn main:app --reload
```

- Open `http://localhost:8000`
- Fill in theme: "梨形身材春季通勤穿搭", budget: 500
- Click "开始选品"
- Verify product cards appear with images and affiliate links
- Go to "历史" tab — verify session appears
- Go to "数据" tab — verify summary loads

**Step 3: Final commit**

```bash
git add .
git commit -m "feat: FitAgent MVP complete — selector agent with Web UI"
```

---

## Environment Setup Checklist

Before running, copy `.env.example` to `.env` and fill in:

```bash
cp .env.example .env
```

Required values:
- `APP_KEY`, `APP_SECRET`, `ADZONE_ID` — from pub.alimama.com
- `ANTHROPIC_API_KEY` — from console.anthropic.com
- `DATABASE_URL` — PostgreSQL connection string
- `OSS_ACCESS_KEY_ID`, `OSS_ACCESS_KEY_SECRET`, `OSS_BUCKET_NAME`, `OSS_ENDPOINT`, `OSS_BASE_URL` — from Aliyun console

Create the database:

```bash
createdb fitagent
alembic upgrade head
```
