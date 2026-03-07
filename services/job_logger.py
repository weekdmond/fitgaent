import time
from contextlib import asynccontextmanager
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from models.job_log import JobLog

# Price per million tokens (USD) - update as needed
PRICE_PER_M = {
    "claude_select": {"input": 3.0, "output": 15.0},   # claude-sonnet-4-6
    "gemini_select": {"input": 0.15, "output": 0.60},  # gemini-2.5-flash
}


@asynccontextmanager
async def log_job(db: AsyncSession, job_type: str, summary: str = ""):
    """
    Async context manager that logs a job to job_log table.
    Automatically records duration. Calculates cost for LLM job types.
    On exception: records status=error, re-raises.

    Usage:
        async with log_job(db, "claude_select", "选品：梨形") as entry:
            entry.input_tokens = response.usage.input_tokens
            entry.output_tokens = response.usage.output_tokens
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
