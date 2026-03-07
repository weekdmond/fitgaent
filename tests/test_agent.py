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


def test_parse_keywords_fallback_body_type():
    result = parse_keywords("theme", "简约", "春季", "未知体型")
    assert set(result.keys()) == {"上装", "下装", "鞋子", "配件"}


def test_parse_keywords_handles_none_style():
    result = parse_keywords("theme", None, "春季", "梨形")
    assert set(result.keys()) == {"上装", "下装", "鞋子", "配件"}
    for v in result.values():
        assert isinstance(v, str)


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
        mock_message = MagicMock(
            content=[MagicMock(text=mock_text)],
        )
        mock_message.usage.input_tokens = 100
        mock_message.usage.output_tokens = 50
        mock_client.messages.create.return_value = mock_message
        result, usage = select_outfit(
            candidates=candidates,
            theme="梨形身材春季通勤穿搭",
            style="简约",
            budget=500,
            season="春季",
            body_type="梨形",
        )

    assert "items" in result
    assert result["total_price"] == 336
    assert usage["input_tokens"] == 100
    assert usage["output_tokens"] == 50
