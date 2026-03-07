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


@pytest.mark.asyncio
async def test_tag_all_returns_immediately(client):
    """tag-all should return immediately without blocking"""
    from unittest.mock import patch, AsyncMock
    with patch("routers.pool.tag_product", new_callable=AsyncMock) as mock_tag:
        mock_tag.return_value = {"style": [], "body_type": [], "season": [], "keywords": []}
        resp = await client.post("/api/pool/tag-all")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "task_id" in data


@pytest.mark.asyncio
async def test_tag_progress_returns_status(client):
    resp = await client.get("/api/pool/tag-progress")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "total" in data
    assert "done" in data
