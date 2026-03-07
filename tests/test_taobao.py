from unittest.mock import patch, MagicMock
from api.taobao import TaobaoClient, get_client
from topsdk.client import TopException

NEW_API_NAME = "taobao.tbk.dg.material.optional.upgrade"

def _mock_resp(items):
    return {"result_list": items}


def test_client_init_converts_ids():
    client = TaobaoClient("key", "secret", "12345", "2836")
    assert client.adzone_id == 12345
    assert client.material_id == 2836


def test_get_client_uses_env(monkeypatch):
    monkeypatch.setenv("APP_KEY", "k")
    monkeypatch.setenv("APP_SECRET", "s")
    monkeypatch.setenv("ADZONE_ID", "99")
    monkeypatch.setenv("MATERIAL_ID", "100")
    client = get_client()
    assert client.adzone_id == 99
    assert client.material_id == 100


def test_search_items_returns_list():
    client = TaobaoClient("key", "secret", "12345")
    raw_item = {
        "item_id": "123",
        "item_basic_info": {"title": "Test Shirt", "pict_url": "http://img.jpg", "tk_total_sales": "1000", "volume": 0},
        "price_promotion_info": {"zk_final_price": "99.00"},
        "publish_info": {"click_url": "http://s.click.taobao.com/t123", "income_rate": "10"},
        "presale_info": {},
        "scope_info": {},
    }
    with patch.object(client._client, "execute", return_value=_mock_resp([raw_item])):
        items = client.search_items("梨形 上衣 显瘦", page_size=20)
    assert len(items) == 1
    assert items[0]["item_id"] == "123"
    assert items[0]["volume"] == 1000
    assert items[0]["zk_final_price"] == "99.00"


def test_search_items_with_cat():
    client = TaobaoClient("key", "secret", "12345")
    raw_item = {"item_id": "456", "item_basic_info": {"title": "", "pict_url": "", "tk_total_sales": "0", "volume": 0},
                "price_promotion_info": {"zk_final_price": "0"}, "publish_info": {"click_url": "", "income_rate": "0"},
                "presale_info": {}, "scope_info": {}}
    with patch.object(client._client, "execute", return_value=_mock_resp([raw_item])) as mock_exec:
        items = client.search_items(cat="50010850")
    assert len(items) == 1
    req_dict = mock_exec.call_args[0][1]
    assert req_dict["cat"] == "50010850"
    assert "q" not in req_dict


def test_search_items_passes_correct_api_name():
    client = TaobaoClient("key", "secret", "12345")
    with patch.object(client._client, "execute", return_value=_mock_resp([])) as mock_exec:
        client.search_items("test")
    assert mock_exec.call_args[0][0] == NEW_API_NAME


def test_search_items_returns_empty_on_exception():
    client = TaobaoClient("key", "secret", "12345")
    with patch.object(client._client, "execute", side_effect=TopException()):
        items = client.search_items("test")
    assert items == []


def test_search_items_returns_empty_on_key_error():
    client = TaobaoClient("key", "secret", "12345")
    with patch.object(client._client, "execute", return_value={"unexpected": "data"}):
        items = client.search_items("test")
    assert items == []


def test_search_items_pagination():
    client = TaobaoClient("key", "secret", "12345")
    raw_item = {"item_id": "789", "item_basic_info": {"title": "", "pict_url": "", "tk_total_sales": "0", "volume": 0},
                "price_promotion_info": {"zk_final_price": "0"}, "publish_info": {"click_url": "", "income_rate": "0"},
                "presale_info": {}, "scope_info": {}}
    with patch.object(client._client, "execute", return_value=_mock_resp([raw_item])) as mock_exec:
        client.search_items("test", page_size=10, page_no=3)
    req_dict = mock_exec.call_args[0][1]
    assert req_dict["page_size"] == "10"
    assert req_dict["page_no"] == "3"


def test_search_items_sort_default():
    client = TaobaoClient("key", "secret", "12345")
    with patch.object(client._client, "execute", return_value=_mock_resp([])) as mock_exec:
        client.search_items("test")
    req_dict = mock_exec.call_args[0][1]
    assert req_dict["sort"] == "total_sales_des"
