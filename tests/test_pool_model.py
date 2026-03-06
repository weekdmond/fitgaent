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
