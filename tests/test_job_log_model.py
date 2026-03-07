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
