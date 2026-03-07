import os
from dotenv import load_dotenv
from topsdk.client import TopApiClient
from topsdk.defaultability.request.taobao_tbk_dg_material_optional_upgrade_request import (
    TaobaoTbkDgMaterialOptionalUpgradeRequest,
)

load_dotenv(override=True)

TAOBAO_GATEWAY = "https://eco.taobao.com/router/rest"


class TaobaoClient:
    def __init__(self, app_key: str, app_secret: str, adzone_id: str, material_id: str = "2836"):
        self.adzone_id = int(adzone_id)
        self.material_id = int(material_id)
        self._client = TopApiClient(
            appkey=app_key,
            app_sercet=app_secret,
            top_gateway_url=TAOBAO_GATEWAY,
        )

    def search_items(self, keyword: str = "", cat: str = "", page_size: int = 20, page_no: int = 1) -> list:
        req = TaobaoTbkDgMaterialOptionalUpgradeRequest(
            adzone_id=self.adzone_id,
            material_id=self.material_id,
            page_size=page_size,
            page_no=page_no,
            sort="total_sales_des",
            q=keyword if keyword else None,
            cat=cat if cat else None,
        )
        try:
            resp = self._client.execute(req.get_api_name(), req.to_dict(), req.get_file_param_dict())
            raw_items = resp.get("result_list", [])
            return [self._normalize(item) for item in raw_items]
        except Exception:
            return []

    def _normalize(self, item: dict) -> dict:
        basic = item.get("item_basic_info", {})
        price_info = item.get("price_promotion_info", {})
        publish = item.get("publish_info", {})

        price_str = price_info.get("zk_final_price", "0") or "0"
        income_rate_str = publish.get("income_rate", "0") or "0"
        try:
            commission = round(float(price_str) * float(income_rate_str) / 100, 2)
        except (ValueError, TypeError):
            commission = 0.0

        # tk_total_sales is capped at "1000" by the API; use it as volume proxy
        tk_sales = basic.get("tk_total_sales", "0") or "0"
        try:
            volume = int(tk_sales)
        except (ValueError, TypeError):
            volume = 0

        return {
            "item_id": str(item.get("item_id", "")),
            "title": basic.get("title", ""),
            "zk_final_price": price_str,
            "pict_url": basic.get("pict_url", ""),
            "volume": volume,
            "coupon_click_url": publish.get("click_url", ""),
            "commission_rate": income_rate_str,
            "commission": str(commission),
        }


def get_client() -> TaobaoClient:
    return TaobaoClient(
        app_key=os.getenv("APP_KEY", ""),
        app_secret=os.getenv("APP_SECRET", ""),
        adzone_id=os.getenv("ADZONE_ID", ""),
        material_id=os.getenv("MATERIAL_ID", "2836"),
    )
