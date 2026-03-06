from unittest.mock import patch, MagicMock
from api.taobao import TaobaoClient, sign


def test_sign_is_uppercase_md5():
    result = sign({"a": "1", "b": "2"}, "secret")
    assert result == result.upper()
    assert len(result) == 32


def test_sign_includes_secret_wrapping():
    import hashlib
    params = {"a": "1"}
    secret = "S"
    expected = hashlib.md5(("S" + "a1" + "S").encode()).hexdigest().upper()
    assert sign(params, secret) == expected


def test_search_items_returns_list():
    client = TaobaoClient("key", "secret", "adzone")
    mock_response = {
        "tbk_dg_item_get_response": {
            "result": {
                "result_list": {
                    "map_data": [
                        {
                            "item_id": "123",
                            "title": "Test Shirt",
                            "pict_url": "http://img.jpg",
                            "zk_final_price": "99.00",
                            "volume": 1000,
                            "url": "http://affiliate.link",
                            "commission_rate": "10.00",
                            "commission": "9.90",
                        }
                    ]
                }
            }
        }
    }
    with patch("api.taobao.requests.get") as mock_get:
        mock_get.return_value = MagicMock(json=lambda: mock_response, status_code=200)
        items = client.search_items("梨形 上衣 显瘦", page_size=20)
    assert len(items) == 1
    assert items[0]["item_id"] == "123"
    assert items[0]["volume"] == 1000
