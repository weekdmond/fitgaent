import hashlib
import time
import requests
import os
from dotenv import load_dotenv

load_dotenv()

TAOBAO_API_URL = "https://eco.taobao.com/router/rest"


def sign(params: dict, app_secret: str) -> str:
    sorted_params = sorted(params.items())
    param_str = "".join(f"{k}{v}" for k, v in sorted_params)
    sign_str = app_secret + param_str + app_secret
    return hashlib.md5(sign_str.encode("utf-8")).hexdigest().upper()


class TaobaoClient:
    def __init__(self, app_key: str, app_secret: str, adzone_id: str, material_id: str = "2836"):
        self.app_key = app_key
        self.app_secret = app_secret
        self.adzone_id = adzone_id
        self.material_id = material_id

    def _base_params(self, method: str) -> dict:
        return {
            "app_key": self.app_key,
            "session": "",
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "format": "json",
            "v": "2.0",
            "sign_method": "md5",
            "method": method,
        }

    def search_items(self, keyword: str, cat: str = "", page_size: int = 20, page_no: int = 1) -> list:
        params = self._base_params("taobao.tbk.dg.item.get")
        params.update({
            "q": keyword,
            "sort": "tk_total_sell_num_d30_desc",
            "page_size": str(page_size),
            "page_no": str(page_no),
            "material_id": self.material_id,
            "adzone_id": self.adzone_id,
        })
        if cat:
            params["cat"] = cat
        params["sign"] = sign(params, self.app_secret)

        try:
            resp = requests.get(TAOBAO_API_URL, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            items = data["tbk_dg_item_get_response"]["result"]["result_list"]["map_data"]
            return items
        except (KeyError, TypeError, ValueError, requests.RequestException):
            return []


def get_client() -> TaobaoClient:
    return TaobaoClient(
        app_key=os.getenv("APP_KEY", ""),
        app_secret=os.getenv("APP_SECRET", ""),
        adzone_id=os.getenv("ADZONE_ID", ""),
        material_id=os.getenv("MATERIAL_ID", "2836"),
    )
