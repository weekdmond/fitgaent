import pytest
from decimal import Decimal
from sqlalchemy import select
from models.job_log import JobLog
from services.job_logger import log_job, PRICE_PER_M


@pytest.mark.asyncio
async def test_log_job_writes_done_record(db_session):
    async with log_job(db_session, "ollama_tag", "打标：白色衬衫") as entry:
        pass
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
