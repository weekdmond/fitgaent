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
