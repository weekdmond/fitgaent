# React Frontend Rebuild + Job Logging System

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将前端从单页 HTML 重构为 React + Vite + TypeScript + Tailwind + shadcn/ui，新增 `job_log` PostgreSQL 表记录所有任务（淘宝搜索、Ollama 打标、Claude/Gemini 选品）的耗时和费用，打标任务改为后台运行并提供进度查询接口。

**Architecture:** 后端新增 `models/job_log.py` + `services/job_logger.py`，每次 Taobao 搜索 / Ollama 打标 / LLM 选品都写 job_log 记录；`tag-all` 改为 asyncio 后台任务，进度存内存；前端用 React + react-router-dom 实现 6 个页面 SPA，通过 Vite dev proxy 对接 FastAPI，生产 build 产物放 `static/dist/` 由 FastAPI 托管。

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2.x async, Alembic, PostgreSQL, React 19, Vite 6, TypeScript, Tailwind CSS v4, shadcn/ui, TanStack Query v5, react-router-dom v7

---

## 环境前提

```bash
# 确认 Node.js >= 18
node -v

# 确认服务器可达
curl http://localhost:8000/health

# 确认 Ollama（打标用）
curl http://localhost:11434/api/tags
```

---

## Task 1: JobLog 数据库模型 + Migration

**Files:**
- Create: `models/job_log.py`
- Modify: `models/__init__.py`
- Create: `tests/test_job_log_model.py`
- Create: `alembic/versions/<hash>_add_job_log.py` (autogenerate)

**Step 1: 写失败测试**

```python
# tests/test_job_log_model.py
import pytest
from decimal import Decimal
from models.job_log import JobLog


@pytest.mark.asyncio
async def test_create_job_log(db_session):
    log = JobLog(
        job_type="ollama_tag",
        status="done",
        summary="打标：白色衬衫",
        duration_ms=1200,
    )
    db_session.add(log)
    await db_session.commit()
    await db_session.refresh(log)
    assert log.id is not None
    assert log.cost_usd is None
    assert log.created_at is not None


@pytest.mark.asyncio
async def test_create_job_log_with_cost(db_session):
    log = JobLog(
        job_type="claude_select",
        status="done",
        summary="选品：梨形春季",
        input_tokens=800,
        output_tokens=400,
        cost_usd=Decimal("0.008400"),
        duration_ms=3500,
    )
    db_session.add(log)
    await db_session.commit()
    await db_session.refresh(log)
    assert log.input_tokens == 800
    assert float(log.cost_usd) == pytest.approx(0.0084, rel=1e-3)
```

**Step 2: 运行验证失败**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_job_log_model.py -v 2>&1 | head -20
```
Expected: `ModuleNotFoundError: No module named 'models.job_log'`

**Step 3: 创建 `models/job_log.py`**

```python
from decimal import Decimal
from datetime import datetime
from typing import Optional
from sqlalchemy import Integer, Text, Numeric, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column
from database import Base


class JobLog(Base):
    __tablename__ = "job_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # taobao_search | ollama_tag | claude_select | gemini_select
    job_type: Mapped[str] = mapped_column(Text, nullable=False)
    # done | error
    status: Mapped[str] = mapped_column(Text, nullable=False, default="done")
    # 人类可读摘要，如"搜索：梨形 上衣 显瘦 → 20件"
    summary: Mapped[Optional[str]] = mapped_column(Text)
    input_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    cost_usd: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 6))
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    error: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[Optional[datetime]] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
```

**Step 4: 注册到 `models/__init__.py`**

在文件末尾添加（使用相对导入，与其他模型一致）：
```python
from .job_log import JobLog
```
在 `__all__` 列表末尾加 `"JobLog"`。

**Step 5: 生成并应用 migration**

```bash
cd /Users/zee/code/fitgaent && alembic revision --autogenerate -m "add job_log"
alembic upgrade head
```

检查生成文件确认包含 `job_log` 表，含 `Numeric` 类型的 `cost_usd` 列。

**Step 6: 运行测试验证通过**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_job_log_model.py -v
```
Expected: 2 tests PASS

**Step 7: 运行全量测试确认无回归**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/ -v 2>&1 | tail -10
```

**Step 8: Commit**

```bash
cd /Users/zee/code/fitgaent && git add models/job_log.py models/__init__.py alembic/versions/ tests/test_job_log_model.py
git commit -m "feat: add job_log model and migration"
```

---

## Task 2: Job Logger Service（上下文管理器）

**Files:**
- Create: `services/__init__.py`
- Create: `services/job_logger.py`
- Create: `tests/test_job_logger.py`

**Step 1: 写失败测试**

```python
# tests/test_job_logger.py
import pytest
from decimal import Decimal
from sqlalchemy import select
from models.job_log import JobLog
from services.job_logger import log_job, PRICE_PER_M


@pytest.mark.asyncio
async def test_log_job_writes_done_record(db_session):
    async with log_job(db_session, "ollama_tag", "打标：白色衬衫") as entry:
        pass  # 无 token 费用
    result = await db_session.execute(select(JobLog))
    logs = result.scalars().all()
    assert len(logs) == 1
    assert logs[0].status == "done"
    assert logs[0].job_type == "ollama_tag"
    assert logs[0].duration_ms is not None
    assert logs[0].cost_usd is None


@pytest.mark.asyncio
async def test_log_job_calculates_cost_for_claude(db_session):
    async with log_job(db_session, "claude_select", "选品") as entry:
        entry.input_tokens = 1000
        entry.output_tokens = 500
    result = await db_session.execute(select(JobLog))
    log = result.scalars().first()
    # claude_select: $3/M input + $15/M output
    # 1000 * 3/1e6 + 500 * 15/1e6 = 0.003 + 0.0075 = 0.0105
    assert float(log.cost_usd) == pytest.approx(0.0105, rel=1e-3)


@pytest.mark.asyncio
async def test_log_job_records_error_on_exception(db_session):
    with pytest.raises(ValueError):
        async with log_job(db_session, "claude_select", "选品") as entry:
            raise ValueError("API timeout")
    result = await db_session.execute(select(JobLog))
    log = result.scalars().first()
    assert log.status == "error"
    assert "API timeout" in log.error
```

**Step 2: 运行验证失败**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_job_logger.py -v 2>&1 | head -20
```
Expected: `ModuleNotFoundError: No module named 'services'`

**Step 3: 创建 `services/__init__.py`**

空文件：
```python
```

**Step 4: 创建 `services/job_logger.py`**

```python
import time
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from models.job_log import JobLog

# 价格表：每百万 token 的 USD 成本（2025年价格，按需更新）
PRICE_PER_M = {
    "claude_select": {"input": 3.0, "output": 15.0},   # claude-sonnet-4-6
    "gemini_select": {"input": 0.15, "output": 0.60},  # gemini-2.5-flash
    # ollama_tag 和 taobao_search 无成本
}


@asynccontextmanager
async def log_job(db: AsyncSession, job_type: str, summary: str = ""):
    """
    异步上下文管理器，自动记录任务耗时和费用到 job_log 表。

    用法：
        async with log_job(db, "claude_select", "选品：梨形春季") as entry:
            entry.input_tokens = response.usage.input_tokens
            entry.output_tokens = response.usage.output_tokens

    异常会被自动捕获并记录 status="error"，然后重新抛出。
    """
    start = time.monotonic()
    entry = JobLog(job_type=job_type, status="done", summary=summary)
    db.add(entry)
    try:
        yield entry
        entry.duration_ms = int((time.monotonic() - start) * 1000)
        if entry.input_tokens and job_type in PRICE_PER_M:
            p = PRICE_PER_M[job_type]
            entry.cost_usd = Decimal(str(
                entry.input_tokens * p["input"] / 1_000_000
                + (entry.output_tokens or 0) * p["output"] / 1_000_000
            ))
        await db.commit()
    except Exception as exc:
        entry.status = "error"
        entry.error = str(exc)
        entry.duration_ms = int((time.monotonic() - start) * 1000)
        await db.commit()
        raise
```

**Step 5: 运行测试验证通过**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_job_logger.py -v
```
Expected: 3 tests PASS

**Step 6: 运行全量测试**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/ -v 2>&1 | tail -10
```

**Step 7: Commit**

```bash
cd /Users/zee/code/fitgaent && git add services/ tests/test_job_logger.py
git commit -m "feat: job logger service with cost calculation"
```

---

## Task 3: 重构 selector.py 返回用量，并在 select router 记录日志

**Files:**
- Modify: `agent/selector.py`
- Modify: `routers/select.py`
- Modify: `tests/test_routes_select.py`

**Step 1: 修改 `agent/selector.py`**

将 `_call_claude` 和 `_call_gemini` 改为返回 `(text, usage_dict)` 元组，`select_outfit` 改为返回 `(result_dict, usage_dict)`：

```python
import json
import os
import time
import anthropic
from google import genai
from pathlib import Path
from typing import Dict, List, Any, Tuple

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "selector" / "v1.0.md"
PROVIDERS = ("claude", "gemini")


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _strip_fences(text: str) -> str:
    if text.startswith("```"):
        lines = text.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)
    return text


def _call_claude(prompt: str) -> Tuple[str, dict]:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    usage = {
        "input_tokens": message.usage.input_tokens,
        "output_tokens": message.usage.output_tokens,
    }
    return message.content[0].text, usage


def _call_gemini(prompt: str) -> Tuple[str, dict]:
    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    meta = response.usage_metadata
    usage = {
        "input_tokens": getattr(meta, "prompt_token_count", 0) or 0,
        "output_tokens": getattr(meta, "candidates_token_count", 0) or 0,
    }
    return response.text, usage


def select_outfit(
    candidates: Dict[str, List[Dict[str, Any]]],
    theme: str,
    style: str,
    budget: int,
    season: str,
    body_type: str,
    provider: str = "claude",
) -> Tuple[Dict[str, Any], Dict[str, int]]:
    """返回 (result_dict, usage_dict)。usage_dict 含 input_tokens, output_tokens。"""
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider '{provider}'. Choose from: {PROVIDERS}")

    prompt_template = _load_prompt()
    prompt = prompt_template.format(
        theme=theme,
        body_type=body_type,
        style=style,
        season=season,
        budget=budget,
        candidates_json=json.dumps(candidates, ensure_ascii=False, indent=2),
    )

    text, usage = _call_claude(prompt) if provider == "claude" else _call_gemini(prompt)
    text = _strip_fences(text)

    try:
        return json.loads(text.strip()), usage
    except json.JSONDecodeError as e:
        raise ValueError(
            f"{provider} returned invalid JSON: {e}\nRaw response:\n{text}"
        ) from e
```

**Step 2: 修改 `routers/select.py`** — 用 `log_job` 记录选品调用

在顶部 import 区添加：
```python
from services.job_logger import log_job
```

将 `select` 路由函数中调用 `select_outfit` 的部分改为：

```python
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
```

**Step 3: 更新 `tests/test_routes_select.py` 中的 mock**

`select_outfit` 现在返回 `(result, usage)` 元组，所有 `patch("routers.select.select_outfit", return_value=mock_result)` 需改为：

```python
mock_usage = {"input_tokens": 100, "output_tokens": 50}
with patch("routers.select.select_outfit", return_value=(mock_result, mock_usage)):
```

**Step 4: 运行测试验证通过**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_routes_select.py tests/test_agent.py -v
```
Expected: PASS

**Step 5: 运行全量测试**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/ -v 2>&1 | tail -10
```

**Step 6: Commit**

```bash
cd /Users/zee/code/fitgaent && git add agent/selector.py routers/select.py tests/test_routes_select.py
git commit -m "feat: log claude/gemini select calls to job_log with token usage"
```

---

## Task 4: 后台打标任务 + Taobao 搜索日志

**Files:**
- Modify: `routers/pool.py`
- Modify: `tests/test_routes_pool.py`

**Step 1: 写新增测试**

在 `tests/test_routes_pool.py` 末尾追加：

```python
@pytest.mark.asyncio
async def test_tag_all_returns_immediately(client):
    """tag-all 应立即返回，不阻塞"""
    from unittest.mock import patch, AsyncMock
    with patch("routers.pool.tag_product", new_callable=AsyncMock) as mock_tag:
        mock_tag.return_value = {"style": [], "body_type": [], "season": [], "keywords": []}
        resp = await client.post("/api/pool/tag-all")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data  # 返回 started / done
    assert "task_id" in data


@pytest.mark.asyncio
async def test_tag_progress_returns_status(client):
    resp = await client.get("/api/pool/tag-progress")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "total" in data
    assert "done" in data
```

**Step 2: 运行验证失败**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_routes_pool.py::test_tag_all_returns_immediately tests/test_routes_pool.py::test_tag_progress_returns_status -v 2>&1 | head -20
```

**Step 3: 重写 `routers/pool.py` 中的 tag-all 逻辑**

在文件顶部添加：
```python
import asyncio
import time
from dataclasses import dataclass, field
from database import AsyncSessionLocal
from services.job_logger import log_job
```

添加全局进度状态（放在 router 定义前）：
```python
@dataclass
class _TagProgress:
    status: str = "idle"   # idle | running | done | error
    total: int = 0
    done: int = 0
    current_title: str = ""
    error_count: int = 0
    task_id: str = ""

_progress = _TagProgress()
```

将 `tag_all_untagged` 替换为：
```python
@router.post("/tag-all")
async def tag_all_untagged(background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    """启动后台打标任务，立即返回"""
    global _progress
    if _progress.status == "running":
        return {"status": "already_running", "task_id": _progress.task_id}

    # 统计未打标数量
    result = await db.execute(select(ProductPool).where(ProductPool.tags.is_(None)))
    items = result.scalars().all()
    if not items:
        return {"status": "done", "task_id": "", "total": 0}

    import uuid
    task_id = str(uuid.uuid4())[:8]
    _progress.status = "running"
    _progress.total = len(items)
    _progress.done = 0
    _progress.error_count = 0
    _progress.task_id = task_id

    item_ids = [i.id for i in items]
    asyncio.create_task(_run_tag_all(item_ids, task_id))

    return {"status": "started", "task_id": task_id, "total": len(items)}


async def _run_tag_all(item_ids: list[int], task_id: str):
    """后台协程：逐个打标，更新进度，记录 job_log"""
    global _progress
    try:
        async with AsyncSessionLocal() as db:
            for item_id in item_ids:
                item = await db.get(ProductPool, item_id)
                if not item:
                    _progress.done += 1
                    continue
                _progress.current_title = item.title
                summary = f"打标：{item.title[:30]}"
                try:
                    async with log_job(db, "ollama_tag", summary):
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
    """查询当前打标任务进度"""
    return {
        "status": _progress.status,
        "total": _progress.total,
        "done": _progress.done,
        "current_title": _progress.current_title,
        "error_count": _progress.error_count,
        "task_id": _progress.task_id,
    }
```

在路由函数参数中添加 `BackgroundTasks`，需先 import：
```python
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
```

**Step 4: 在 `/search` 端点中记录 taobao_search 日志**

修改 `search_taobao` 函数签名，增加 `db` 依赖，并用 `log_job` 包裹：

```python
@router.post("/search")
async def search_taobao(req: PoolSearchRequest, db: AsyncSession = Depends(get_db)):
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
```

**Step 5: 运行测试**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_routes_pool.py -v
```
Expected: 全部 PASS（含新增 2 个）

**Step 6: 运行全量测试**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/ -v 2>&1 | tail -15
```

**Step 7: Commit**

```bash
cd /Users/zee/code/fitgaent && git add routers/pool.py tests/test_routes_pool.py
git commit -m "feat: background tag-all task with progress tracking and job logging"
```

---

## Task 5: Jobs Router（任务日志 API）

**Files:**
- Create: `routers/jobs.py`
- Modify: `main.py`
- Create: `tests/test_routes_jobs.py`

**Step 1: 写失败测试**

```python
# tests/test_routes_jobs.py
import pytest
from decimal import Decimal
from models.job_log import JobLog


@pytest.mark.asyncio
async def test_list_jobs_empty(client):
    resp = await client.get("/api/jobs")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_jobs_returns_records(client, db_session):
    db_session.add(JobLog(job_type="ollama_tag", status="done",
                          summary="打标：衬衫", duration_ms=800))
    db_session.add(JobLog(job_type="claude_select", status="done",
                          summary="选品：梨形", input_tokens=500,
                          output_tokens=200, cost_usd=Decimal("0.0045"),
                          duration_ms=3200))
    await db_session.commit()

    resp = await client.get("/api/jobs")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    # 按 created_at 降序
    assert data[0]["job_type"] == "claude_select"


@pytest.mark.asyncio
async def test_list_jobs_filter_by_type(client, db_session):
    db_session.add(JobLog(job_type="ollama_tag", status="done", summary="a"))
    db_session.add(JobLog(job_type="claude_select", status="done", summary="b"))
    await db_session.commit()

    resp = await client.get("/api/jobs?job_type=ollama_tag")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["job_type"] == "ollama_tag"


@pytest.mark.asyncio
async def test_job_stats(client, db_session):
    db_session.add(JobLog(job_type="claude_select", status="done",
                          cost_usd=Decimal("0.01"), duration_ms=3000))
    db_session.add(JobLog(job_type="claude_select", status="done",
                          cost_usd=Decimal("0.02"), duration_ms=4000))
    db_session.add(JobLog(job_type="ollama_tag", status="done", duration_ms=500))
    await db_session.commit()

    resp = await client.get("/api/jobs/stats")
    assert resp.status_code == 200
    data = resp.json()
    by_type = {r["job_type"]: r for r in data}
    assert by_type["claude_select"]["count"] == 2
    assert float(by_type["claude_select"]["total_cost_usd"]) == pytest.approx(0.03, rel=1e-3)
    assert by_type["ollama_tag"]["total_cost_usd"] == 0.0
```

**Step 2: 运行验证失败**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_routes_jobs.py -v 2>&1 | head -20
```
Expected: 404 Not Found

**Step 3: 创建 `routers/jobs.py`**

```python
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


@router.get("")
async def list_jobs(
    job_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """列出任务日志，支持按类型/状态过滤，按时间降序"""
    q = select(JobLog).order_by(JobLog.created_at.desc()).limit(limit).offset(offset)
    if job_type:
        q = q.where(JobLog.job_type == job_type)
    if status:
        q = q.where(JobLog.status == status)
    result = await db.execute(q)
    return [_serialize(j) for j in result.scalars().all()]


@router.get("/stats")
async def job_stats(db: AsyncSession = Depends(get_db)):
    """按任务类型汇总：调用次数、总费用、平均耗时"""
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
```

**Step 4: 注册到 `main.py`**

```python
from routers.jobs import router as jobs_router
# ...
app.include_router(jobs_router)
```

**Step 5: 运行测试验证通过**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/test_routes_jobs.py -v
```
Expected: 4 tests PASS

**Step 6: 运行全量测试**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/ -v 2>&1 | tail -10
```

**Step 7: Commit**

```bash
cd /Users/zee/code/fitgaent && git add routers/jobs.py main.py tests/test_routes_jobs.py
git commit -m "feat: job log list and stats API endpoints"
```

---

## Task 6: React + Vite 前端脚手架

**Files:**
- Create: `frontend/` (全新目录)
- Modify: `main.py` (SPA fallback)

**Step 1: 初始化 Vite + React + TypeScript**

```bash
cd /Users/zee/code/fitgaent
npm create vite@latest frontend -- --template react-ts
cd frontend && npm install
```

**Step 2: 安装依赖**

```bash
# Tailwind CSS v4（新版 vite 插件方式）
npm install tailwindcss @tailwindcss/vite

# 路由 + 数据请求
npm install react-router-dom @tanstack/react-query

# shadcn/ui 依赖（radix + class-variance-authority + clsx + tailwind-merge）
npm install class-variance-authority clsx tailwind-merge lucide-react
npm install @radix-ui/react-dialog @radix-ui/react-select @radix-ui/react-progress @radix-ui/react-badge

# shadcn/ui CLI 初始化（交互式，选择 Default style, CSS variables: yes）
npx shadcn@latest init

# 添加所需组件
npx shadcn@latest add button input select table card badge progress
```

**Step 3: 配置 `frontend/vite.config.ts`**

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
      '/static': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
  build: {
    outDir: '../static/dist',
    emptyOutDir: true,
  },
})
```

**Step 4: 配置 `frontend/src/main.tsx`**

```typescript
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import './index.css'
import App from './App.tsx'

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
```

**Step 5: 更新 `main.py` 增加 SPA fallback**

在 `main.py` 末尾添加（在 `/health` 路由之后）：

```python
import os
from fastapi.responses import FileResponse

# 生产环境：挂载 React build 产物
_dist = "static/dist"
if os.path.isdir(_dist):
    app.mount("/assets", StaticFiles(directory=f"{_dist}/assets"), name="dist-assets")

@app.get("/{full_path:path}")
async def spa_fallback(full_path: str):
    """为 React Router 的前端路由提供 SPA fallback"""
    dist_index = "static/dist/index.html"
    if os.path.exists(dist_index):
        return FileResponse(dist_index)
    return FileResponse("static/index.html")
```

**Step 6: 验证前端可以启动**

```bash
cd /Users/zee/code/fitgaent/frontend && npm run dev
```
打开 http://localhost:5173 — 应看到 Vite 默认 React 页面

```bash
# 验证 API 代理
curl http://localhost:5173/api/health
```
Expected: `{"status":"ok"}`（代理到 FastAPI）

**Step 7: Commit**

```bash
cd /Users/zee/code/fitgaent
git add frontend/ main.py
git commit -m "feat: scaffold React + Vite + TS + Tailwind + shadcn frontend"
```

---

## Task 7: 前端 Layout + API 客户端 + 路由

**Files:**
- Create: `frontend/src/lib/api.ts`
- Create: `frontend/src/components/Layout.tsx`
- Modify: `frontend/src/App.tsx`

**Step 1: 创建 `frontend/src/lib/api.ts`**

```typescript
// 类型定义
export interface JobLog {
  id: number
  job_type: string
  status: string
  summary: string | null
  input_tokens: number | null
  output_tokens: number | null
  cost_usd: number | null
  duration_ms: number | null
  error: string | null
  created_at: string | null
}

export interface JobStats {
  job_type: string
  count: number
  total_cost_usd: number
  avg_duration_ms: number
}

export interface PoolItem {
  id: number
  taobao_item_id: string
  title: string
  price: number
  image_url: string | null
  affiliate_url: string | null
  category: string | null
  tags: Record<string, string[]> | null
  tagged_at: string | null
  created_at: string | null
}

export interface TagProgress {
  status: string
  total: number
  done: number
  current_title: string
  error_count: number
  task_id: string
}

async function req<T>(url: string, opts?: RequestInit): Promise<T> {
  const r = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  })
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`)
  return r.json()
}

// Jobs API
export const api = {
  jobs: {
    list: (params?: { job_type?: string; status?: string; limit?: number }) => {
      const q = new URLSearchParams(params as Record<string, string>).toString()
      return req<JobLog[]>(`/api/jobs?${q}`)
    },
    stats: () => req<JobStats[]>('/api/jobs/stats'),
  },
  pool: {
    list: (category?: string) => {
      const q = category ? `?category=${category}` : ''
      return req<PoolItem[]>(`/api/pool${q}`)
    },
    search: (body: { keyword: string; category: string; max_price?: number; page_size?: number }) =>
      req<{ items: any[]; total: number }>('/api/pool/search', {
        method: 'POST',
        body: JSON.stringify(body),
      }),
    import: (items: any[]) =>
      req<{ imported: number; skipped: number }>('/api/pool/import', {
        method: 'POST',
        body: JSON.stringify({ items }),
      }),
    tagOne: (id: number) =>
      req<{ id: number; tags: any }>(`/api/pool/${id}/tag`, { method: 'POST' }),
    tagAll: () =>
      req<{ status: string; task_id: string; total: number }>('/api/pool/tag-all', { method: 'POST' }),
    tagProgress: () => req<TagProgress>('/api/pool/tag-progress'),
    delete: (id: number) => req<{ ok: boolean }>(`/api/pool/${id}`, { method: 'DELETE' }),
  },
  select: {
    run: (body: {
      theme: string; style?: string; budget?: number;
      season?: string; body_type?: string; provider?: string
    }) => req<any>('/api/select', { method: 'POST', body: JSON.stringify(body) }),
  },
  sessions: {
    list: () => req<any[]>('/api/sessions'),
    get: (id: number) => req<any>(`/api/sessions/${id}`),
  },
}
```

**Step 2: 创建 `frontend/src/components/Layout.tsx`**

```typescript
import { NavLink, Outlet } from 'react-router-dom'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/pool', label: '选品库' },
  { to: '/jobs', label: '任务日志' },
  { to: '/select', label: '选品' },
  { to: '/history', label: '历史' },
  { to: '/works', label: '作品集' },
  { to: '/analytics', label: '分析' },
]

export default function Layout() {
  return (
    <div className="flex min-h-screen bg-background">
      <aside className="w-48 border-r bg-muted/40 p-4 flex flex-col gap-1">
        <div className="text-lg font-bold mb-6 px-2">FitAgent</div>
        {NAV.map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'rounded-md px-3 py-2 text-sm transition-colors hover:bg-accent',
                isActive ? 'bg-accent font-medium' : 'text-muted-foreground'
              )
            }
          >
            {label}
          </NavLink>
        ))}
      </aside>
      <main className="flex-1 p-6 overflow-auto">
        <Outlet />
      </main>
    </div>
  )
}
```

**Step 3: 替换 `frontend/src/App.tsx`**

```typescript
import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from '@/components/Layout'
import PoolPage from '@/pages/PoolPage'
import JobsPage from '@/pages/JobsPage'
import SelectPage from '@/pages/SelectPage'
import HistoryPage from '@/pages/HistoryPage'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Navigate to="/pool" replace />} />
        <Route path="pool" element={<PoolPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="select" element={<SelectPage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="works" element={<div className="text-muted-foreground">作品集（待实现）</div>} />
        <Route path="analytics" element={<div className="text-muted-foreground">分析（待实现）</div>} />
      </Route>
    </Routes>
  )
}
```

**Step 4: 创建页面占位文件（后续 Task 填充）**

```bash
mkdir -p /Users/zee/code/fitgaent/frontend/src/pages
touch /Users/zee/code/fitgaent/frontend/src/pages/PoolPage.tsx
touch /Users/zee/code/fitgaent/frontend/src/pages/JobsPage.tsx
touch /Users/zee/code/fitgaent/frontend/src/pages/SelectPage.tsx
touch /Users/zee/code/fitgaent/frontend/src/pages/HistoryPage.tsx
```

各占位文件内容：
```typescript
export default function XxxPage() {
  return <div>Loading...</div>
}
```

**Step 5: 验证编译通过**

```bash
cd /Users/zee/code/fitgaent/frontend && npm run build 2>&1 | tail -20
```
Expected: 无 TypeScript 错误，生成 `static/dist/`

**Step 6: Commit**

```bash
cd /Users/zee/code/fitgaent
git add frontend/src/ main.py
git commit -m "feat: frontend layout, routing, and typed API client"
```

---

## Task 8: 前端「选品库」页面（PoolPage）

**Files:**
- Modify: `frontend/src/pages/PoolPage.tsx`

**Step 1: 实现 `PoolPage.tsx`**

```typescript
import { useState, useEffect, useRef } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, PoolItem, TagProgress } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'

const CATEGORIES = ['上装', '下装', '鞋子', '配件']

export default function PoolPage() {
  const queryClient = useQueryClient()

  // 搜索状态
  const [keyword, setKeyword] = useState('')
  const [category, setCategory] = useState('上装')
  const [maxPrice, setMaxPrice] = useState('')
  const [searchResults, setSearchResults] = useState<any[]>([])
  const [selectedIdxs, setSelectedIdxs] = useState<Set<number>>(new Set())
  const [searching, setSearching] = useState(false)

  // 池列表过滤
  const [filterCat, setFilterCat] = useState('')

  // 打标进度轮询
  const [tagJobId, setTagJobId] = useState('')
  const progressRef = useRef<NodeJS.Timeout | null>(null)
  const [progress, setProgress] = useState<TagProgress | null>(null)

  const { data: pool = [], refetch: refetchPool } = useQuery({
    queryKey: ['pool', filterCat],
    queryFn: () => api.pool.list(filterCat || undefined),
  })

  // 轮询进度
  useEffect(() => {
    if (!tagJobId) return
    progressRef.current = setInterval(async () => {
      const p = await api.pool.tagProgress()
      setProgress(p)
      if (p.status === 'done' || p.status === 'error' || p.status === 'idle') {
        clearInterval(progressRef.current!)
        setTagJobId('')
        refetchPool()
      }
    }, 2000)
    return () => clearInterval(progressRef.current!)
  }, [tagJobId])

  async function handleSearch() {
    if (!keyword.trim()) return
    setSearching(true)
    try {
      const body: any = { keyword, category, page_size: 20 }
      if (maxPrice) body.max_price = parseFloat(maxPrice)
      const data = await api.pool.search(body)
      setSearchResults(data.items || [])
      setSelectedIdxs(new Set(data.items.map((_: any, i: number) => i)))
    } finally {
      setSearching(false)
    }
  }

  async function handleImport() {
    const items = Array.from(selectedIdxs).map(i => {
      const it = searchResults[i]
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
      }
    })
    const res = await api.pool.import(items)
    alert(`导入 ${res.imported} 件，跳过重复 ${res.skipped} 件`)
    refetchPool()
  }

  async function handleTagAll() {
    if (!confirm('对所有未打标商品调用本地大模型打标，确认？')) return
    const res = await api.pool.tagAll()
    if (res.status === 'started') {
      setTagJobId(res.task_id)
      setProgress({ status: 'running', total: res.total, done: 0, current_title: '', error_count: 0, task_id: res.task_id })
    } else {
      alert(res.status)
    }
  }

  async function handleTagOne(id: number) {
    await api.pool.tagOne(id)
    refetchPool()
  }

  async function handleDelete(id: number) {
    if (!confirm('确认删除？')) return
    await api.pool.delete(id)
    refetchPool()
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">选品库</h1>

      {/* 搜索区 */}
      <Card>
        <CardHeader><CardTitle>从淘宝搜索商品</CardTitle></CardHeader>
        <CardContent>
          <div className="flex gap-3 items-end flex-wrap">
            <div className="flex-1 min-w-48">
              <label className="text-sm font-medium mb-1 block">关键词</label>
              <Input value={keyword} onChange={e => setKeyword(e.target.value)}
                placeholder="梨形 上衣 显瘦" onKeyDown={e => e.key === 'Enter' && handleSearch()} />
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">品类</label>
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger className="w-28"><SelectValue /></SelectTrigger>
                <SelectContent>{CATEGORIES.map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">最高价格</label>
              <Input type="number" value={maxPrice} onChange={e => setMaxPrice(e.target.value)}
                placeholder="不限" className="w-24" />
            </div>
            <Button onClick={handleSearch} disabled={searching}>
              {searching ? '搜索中...' : '搜索'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* 搜索结果 */}
      {searchResults.length > 0 && (
        <Card>
          <CardContent className="pt-4">
            <div className="flex justify-between items-center mb-3">
              <span className="text-sm text-muted-foreground">找到 {searchResults.length} 件商品</span>
              <Button onClick={handleImport}>导入勾选商品</Button>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
              {searchResults.map((it, i) => (
                <div key={i} className="border rounded-lg p-2 cursor-pointer"
                  onClick={() => setSelectedIdxs(s => {
                    const ns = new Set(s); ns.has(i) ? ns.delete(i) : ns.add(i); return ns
                  })}>
                  <div className={`rounded border-2 ${selectedIdxs.has(i) ? 'border-primary' : 'border-transparent'}`}>
                    <img src={it.pict_url} className="w-full aspect-square object-cover rounded"
                      onError={e => (e.currentTarget.style.display = 'none')} />
                    <div className="p-1">
                      <p className="text-xs line-clamp-2">{it.title}</p>
                      <p className="font-bold text-sm mt-1">¥{it.zk_final_price}</p>
                      <p className="text-xs text-muted-foreground">佣金 {it.commission_rate}%</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* 打标进度 */}
      {progress && progress.status === 'running' && (
        <Card>
          <CardContent className="pt-4">
            <div className="flex justify-between text-sm mb-2">
              <span>打标进度：{progress.done} / {progress.total}</span>
              <span className="text-muted-foreground">{progress.current_title}</span>
            </div>
            <Progress value={progress.total > 0 ? (progress.done / progress.total) * 100 : 0} />
          </CardContent>
        </Card>
      )}

      {/* 候选品池 */}
      <div>
        <div className="flex justify-between items-center mb-3">
          <h2 className="text-lg font-semibold">候选品池（{pool.length} 件）</h2>
          <div className="flex gap-2">
            <Select value={filterCat} onValueChange={setFilterCat}>
              <SelectTrigger className="w-28"><SelectValue placeholder="全部品类" /></SelectTrigger>
              <SelectContent>
                <SelectItem value="">全部品类</SelectItem>
                {CATEGORIES.map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}
              </SelectContent>
            </Select>
            <Button variant="outline" onClick={handleTagAll}>一键打标</Button>
          </div>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
          {pool.map((item: PoolItem) => (
            <Card key={item.id}>
              <img src={item.image_url || ''} className="w-full aspect-square object-cover rounded-t-lg"
                onError={e => (e.currentTarget.style.display = 'none')} />
              <CardContent className="p-3">
                <Badge variant="outline" className="mb-1">{item.category}</Badge>
                <p className="text-xs line-clamp-2 mb-1">{item.title}</p>
                <p className="font-bold">¥{item.price}</p>
                <div className="flex flex-wrap gap-1 mt-2">
                  {item.tags
                    ? Object.values(item.tags).flat().map((t: string) => (
                        <Badge key={t} variant="secondary" className="text-xs">{t}</Badge>
                      ))
                    : <span className="text-xs text-muted-foreground">未打标</span>}
                </div>
                <div className="flex gap-2 mt-3">
                  <Button variant="outline" size="sm" className="flex-1"
                    onClick={() => handleTagOne(item.id)}>打标</Button>
                  <Button variant="outline" size="sm" className="flex-1 text-destructive border-destructive"
                    onClick={() => handleDelete(item.id)}>删除</Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  )
}
```

**Step 2: 验证编译**

```bash
cd /Users/zee/code/fitgaent/frontend && npm run build 2>&1 | grep -E "error|warning|✓"
```
Expected: 无 error

**Step 3: Commit**

```bash
cd /Users/zee/code/fitgaent && git add frontend/src/pages/PoolPage.tsx
git commit -m "feat: pool page with search, import, tag-all progress"
```

---

## Task 9: 前端「任务日志」页面（JobsPage）

**Files:**
- Modify: `frontend/src/pages/JobsPage.tsx`

**Step 1: 实现 `JobsPage.tsx`**

```typescript
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, JobLog, JobStats } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

const JOB_TYPE_LABELS: Record<string, string> = {
  taobao_search: '淘宝搜索',
  ollama_tag: 'Ollama 打标',
  claude_select: 'Claude 选品',
  gemini_select: 'Gemini 选品',
}

const STATUS_VARIANT: Record<string, 'default' | 'secondary' | 'destructive'> = {
  done: 'default',
  error: 'destructive',
  running: 'secondary',
}

function formatDuration(ms: number | null) {
  if (ms === null) return '-'
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

function formatCost(usd: number | null) {
  if (usd === null || usd === 0) return '-'
  if (usd < 0.001) return `$${(usd * 1000).toFixed(3)}m`
  return `$${usd.toFixed(4)}`
}

export default function JobsPage() {
  const [filterType, setFilterType] = useState('')

  const { data: jobs = [], isLoading } = useQuery({
    queryKey: ['jobs', filterType],
    queryFn: () => api.jobs.list({ job_type: filterType || undefined, limit: 200 }),
    refetchInterval: 5000,  // 每 5 秒自动刷新
  })

  const { data: stats = [] } = useQuery({
    queryKey: ['job-stats'],
    queryFn: () => api.jobs.stats(),
    refetchInterval: 10000,
  })

  // 统计卡片
  const totalCost = stats.reduce((s, r) => s + r.total_cost_usd, 0)
  const totalCalls = stats.reduce((s, r) => s + r.count, 0)

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">任务日志</h1>

      {/* 统计卡片 */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="pt-4">
            <p className="text-sm text-muted-foreground">总调用次数</p>
            <p className="text-2xl font-bold">{totalCalls}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            <p className="text-sm text-muted-foreground">累计 AI 费用</p>
            <p className="text-2xl font-bold">${totalCost.toFixed(4)}</p>
          </CardContent>
        </Card>
        {stats.filter(s => ['claude_select', 'gemini_select'].includes(s.job_type)).map(s => (
          <Card key={s.job_type}>
            <CardContent className="pt-4">
              <p className="text-sm text-muted-foreground">{JOB_TYPE_LABELS[s.job_type] || s.job_type}</p>
              <p className="text-2xl font-bold">{s.count} 次</p>
              <p className="text-sm text-muted-foreground">${s.total_cost_usd.toFixed(4)} total</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* 过滤 + 日志表 */}
      <Card>
        <CardHeader>
          <div className="flex justify-between items-center">
            <CardTitle>调用记录</CardTitle>
            <Select value={filterType} onValueChange={setFilterType}>
              <SelectTrigger className="w-36"><SelectValue placeholder="全部类型" /></SelectTrigger>
              <SelectContent>
                <SelectItem value="">全部类型</SelectItem>
                {Object.entries(JOB_TYPE_LABELS).map(([k, v]) => (
                  <SelectItem key={k} value={k}>{v}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="text-muted-foreground text-sm">加载中...</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>类型</TableHead>
                  <TableHead>状态</TableHead>
                  <TableHead>摘要</TableHead>
                  <TableHead>耗时</TableHead>
                  <TableHead>Tokens</TableHead>
                  <TableHead>费用</TableHead>
                  <TableHead>时间</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {jobs.map((j: JobLog) => (
                  <TableRow key={j.id}>
                    <TableCell>
                      <Badge variant="outline">{JOB_TYPE_LABELS[j.job_type] || j.job_type}</Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={STATUS_VARIANT[j.status] || 'secondary'}>{j.status}</Badge>
                    </TableCell>
                    <TableCell className="max-w-xs truncate text-sm">{j.summary || '-'}</TableCell>
                    <TableCell className="text-sm">{formatDuration(j.duration_ms)}</TableCell>
                    <TableCell className="text-sm">
                      {j.input_tokens ? `${j.input_tokens}+${j.output_tokens}` : '-'}
                    </TableCell>
                    <TableCell className="text-sm font-mono">{formatCost(j.cost_usd)}</TableCell>
                    <TableCell className="text-xs text-muted-foreground">
                      {j.created_at ? new Date(j.created_at).toLocaleString('zh-CN') : '-'}
                    </TableCell>
                  </TableRow>
                ))}
                {jobs.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={7} className="text-center text-muted-foreground">暂无记录</TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
```

**Step 2: 验证编译**

```bash
cd /Users/zee/code/fitgaent/frontend && npm run build 2>&1 | grep -E "error|✓"
```

**Step 3: Commit**

```bash
cd /Users/zee/code/fitgaent && git add frontend/src/pages/JobsPage.tsx
git commit -m "feat: jobs page with stats cards and auto-refreshing log table"
```

---

## Task 10: 前端「选品」和「历史」页面

**Files:**
- Modify: `frontend/src/pages/SelectPage.tsx`
- Modify: `frontend/src/pages/HistoryPage.tsx`

**Step 1: 实现 `SelectPage.tsx`**

```typescript
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

export default function SelectPage() {
  const [form, setForm] = useState({
    theme: '', style: '简约', budget: 500, season: '春季', body_type: '梨形', provider: 'claude',
  })
  const [result, setResult] = useState<any>(null)

  const { mutate, isPending, error } = useMutation({
    mutationFn: () => api.select.run(form),
    onSuccess: (data) => setResult(data),
  })

  const set = (k: string) => (v: string) => setForm(f => ({ ...f, [k]: v }))

  return (
    <div className="space-y-6 max-w-2xl">
      <h1 className="text-2xl font-bold">AI 选品</h1>
      <Card>
        <CardContent className="pt-4 space-y-4">
          <div>
            <label className="text-sm font-medium mb-1 block">穿搭主题</label>
            <Input value={form.theme} onChange={e => setForm(f => ({ ...f, theme: e.target.value }))}
              placeholder="梨形春季通勤穿搭" />
          </div>
          <div className="grid grid-cols-2 gap-4">
            {[
              { label: '风格', key: 'style', opts: ['简约', '休闲', '复古', '甜美', '街头', '优雅', '运动'] },
              { label: '季节', key: 'season', opts: ['春季', '夏季', '秋季', '冬季'] },
              { label: '身型', key: 'body_type', opts: ['梨形', '苹果形', '沙漏形', '直筒形'] },
              { label: 'AI 模型', key: 'provider', opts: ['claude', 'gemini'] },
            ].map(({ label, key, opts }) => (
              <div key={key}>
                <label className="text-sm font-medium mb-1 block">{label}</label>
                <Select value={(form as any)[key]} onValueChange={set(key)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>{opts.map(o => <SelectItem key={o} value={o}>{o}</SelectItem>)}</SelectContent>
                </Select>
              </div>
            ))}
          </div>
          <div>
            <label className="text-sm font-medium mb-1 block">预算（元）</label>
            <Input type="number" value={form.budget}
              onChange={e => setForm(f => ({ ...f, budget: parseInt(e.target.value) || 500 }))} />
          </div>
          <Button onClick={() => mutate()} disabled={isPending || !form.theme} className="w-full">
            {isPending ? '选品中...' : '开始选品'}
          </Button>
          {error && <p className="text-destructive text-sm">{(error as Error).message}</p>}
        </CardContent>
      </Card>

      {result && (
        <Card>
          <CardHeader>
            <CardTitle>{result.theme}</CardTitle>
            <p className="text-sm text-muted-foreground">{result.styling_note}</p>
          </CardHeader>
          <CardContent className="space-y-3">
            {result.items?.map((it: any, i: number) => (
              <div key={i} className="flex gap-3 border rounded p-3">
                <img src={it.image_url || it.pict_url} className="w-20 h-20 object-cover rounded"
                  onError={e => (e.currentTarget.style.display = 'none')} />
                <div className="flex-1">
                  <p className="font-medium text-sm">{it.title}</p>
                  <p className="text-xs text-muted-foreground mt-1">{it.reason}</p>
                  <div className="flex justify-between mt-2">
                    <span className="font-bold">¥{it.price}</span>
                    <a href={it.affiliate_url || it.coupon_click_url}
                      className="text-xs text-blue-500" target="_blank" rel="noreferrer">购买链接</a>
                  </div>
                </div>
              </div>
            ))}
            <p className="text-sm text-right text-muted-foreground">合计 ¥{result.total_price}</p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
```

**Step 2: 实现 `HistoryPage.tsx`**

```typescript
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

export default function HistoryPage() {
  const { data: sessions = [], isLoading } = useQuery({
    queryKey: ['sessions'],
    queryFn: api.sessions.list,
  })

  if (isLoading) return <div className="text-muted-foreground">加载中...</div>

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">历史记录</h1>
      {sessions.length === 0 && <p className="text-muted-foreground">暂无记录</p>}
      {sessions.map((s: any) => (
        <Card key={s.id}>
          <CardHeader>
            <div className="flex justify-between">
              <CardTitle className="text-base">{s.theme}</CardTitle>
              <span className="text-sm text-muted-foreground">
                {new Date(s.created_at).toLocaleString('zh-CN')}
              </span>
            </div>
            <div className="flex gap-2 mt-1">
              <Badge variant="outline">{s.body_type}</Badge>
              <Badge variant="outline">{s.season}</Badge>
              <Badge variant="outline">{s.style}</Badge>
              <span className="text-sm">预算 ¥{s.budget}</span>
            </div>
          </CardHeader>
          {s.styling_note && (
            <CardContent>
              <p className="text-sm text-muted-foreground">{s.styling_note}</p>
            </CardContent>
          )}
        </Card>
      ))}
    </div>
  )
}
```

**Step 3: 验证编译**

```bash
cd /Users/zee/code/fitgaent/frontend && npm run build 2>&1 | grep -E "error|✓"
```

**Step 4: Commit**

```bash
cd /Users/zee/code/fitgaent && git add frontend/src/pages/SelectPage.tsx frontend/src/pages/HistoryPage.tsx
git commit -m "feat: select and history pages"
```

---

## Task 11: 系统功能测试（全量验收）

**Step 1: 运行全量 pytest**

```bash
cd /Users/zee/code/fitgaent && python -m pytest tests/ -v --tb=short 2>&1
```
Expected: **全部 PASS**（目标 45+ tests）

**Step 2: 前端构建**

```bash
cd /Users/zee/code/fitgaent/frontend && npm run build
```
Expected: 无 error，`static/dist/` 目录生成

**Step 3: 启动后端服务**

```bash
cd /Users/zee/code/fitgaent && uvicorn main:app --reload --port 8000
```

**Step 4: 启动前端开发服务器（新终端）**

```bash
cd /Users/zee/code/fitgaent/frontend && npm run dev
```
打开 http://localhost:5173

**Step 5: 功能测试清单**

| # | 测试项 | 预期结果 |
|---|--------|---------|
| 1 | 打开首页 → 自动跳转 `/pool` | 选品库页面正常渲染 |
| 2 | 选品库：搜索"梨形 上衣 显瘦" | 返回商品列表，任务日志新增 `taobao_search` 记录 |
| 3 | 导入 3 件上装，2 件下装 | 候选品池显示新商品 |
| 4 | 一键打标（需 Ollama 运行） | 进度条实时更新，任务日志记录 `ollama_tag` |
| 5 | 任务日志页 | 表格显示搜索+打标记录，统计卡片正确 |
| 6 | 选品页：填写主题→选品 | 返回搭配结果，任务日志新增 `claude_select` 含 token 数和费用 |
| 7 | 任务日志：费用统计 | 累计费用正确显示 |
| 8 | 历史页 | 刚才的选品 session 出现 |
| 9 | 生产模式：`npm run build` → 访问 `http://localhost:8000` | 显示 React 应用（从 static/dist） |

**Step 6: 最终 Commit**

```bash
cd /Users/zee/code/fitgaent && git add .
git commit -m "feat: complete react frontend rebuild + job logging system - all tests passing"
```
