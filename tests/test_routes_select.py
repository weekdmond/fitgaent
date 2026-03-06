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
async def test_select_returns_result():
    mock_db = AsyncMock()
    mock_db.__aenter__ = AsyncMock(return_value=mock_db)
    mock_db.__aexit__ = AsyncMock(return_value=False)
    mock_db.flush = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    async def override_get_db():
        yield mock_db

    from database import get_db
    from main import app
    app.dependency_overrides[get_db] = override_get_db

    try:
        with patch("routers.select.get_client") as mock_tb, \
             patch("routers.select.select_outfit", return_value=MOCK_RESULT):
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
    finally:
        app.dependency_overrides.clear()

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
