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
