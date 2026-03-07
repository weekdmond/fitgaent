import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock, AsyncMock
from main import app


MOCK_RESULT = {
    "theme": "梨形身材春季通勤穿搭",
    "total_price": 336,
    "color_palette": ["米白", "卡其"],
    "styling_note": "经典搭配",
    "items": [
        {"category": "上装", "item_id": "1", "title": "衬衫", "price": 89,
         "image_url": "http://a.jpg", "affiliate_url": "http://link1",
         "commission": 8.9, "reason": "适合梨形"},
    ],
}


@pytest.mark.asyncio
async def test_select_returns_result(client, db_session):
    from models.product_pool import ProductPool
    from decimal import Decimal

    # Pre-insert pool items so the endpoint finds candidates
    for cat in ["上装", "下装", "鞋子"]:
        db_session.add(ProductPool(
            taobao_item_id=f"item_{cat}",
            title=f"测试{cat}",
            price=Decimal("89.0"),
            category=cat,
            commission_rate="10",
            commission="8.9",
            tags={},
        ))
    await db_session.commit()

    mock_usage = {"input_tokens": 100, "output_tokens": 50}
    with patch("routers.select.select_outfit", return_value=(MOCK_RESULT, mock_usage)):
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
    assert "session_id" in data  # key present (value may be None in mock env)


@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_select_from_pool(client, db_session):
    from models.product_pool import ProductPool
    from decimal import Decimal
    # Pre-insert tagged candidate items
    for cat in ["上装", "下装", "鞋子"]:
        db_session.add(ProductPool(
            taobao_item_id=f"pool_{cat}",
            title=f"测试{cat}商品",
            price=Decimal("99.0"),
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
    mock_usage = {"input_tokens": 100, "output_tokens": 50}
    with patch("routers.select.select_outfit", return_value=(mock_result, mock_usage)):
        resp = await client.post("/api/select", json={
            "theme": "梨形春季简约穿搭", "budget": 500,
            "style": "简约", "season": "春季", "body_type": "梨形", "provider": "claude"
        })
    assert resp.status_code == 200
    assert "session_id" in resp.json()
