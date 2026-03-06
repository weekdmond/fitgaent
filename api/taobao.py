import os
from dotenv import load_dotenv
from topsdk.client import TopApiClient
from topsdk.ability370.request.taobao_tbk_dg_material_temporary_optional_request import (
    TaobaoTbkDgMaterialTemporaryOptionalRequest,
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
        req = TaobaoTbkDgMaterialTemporaryOptionalRequest(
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
            return resp["tbk_dg_material_temporary_optional_response"]["result"]["result_list"]["map_data"]
        except Exception:
            return []


def get_client() -> TaobaoClient:
    return TaobaoClient(
        app_key=os.getenv("APP_KEY", ""),
        app_secret=os.getenv("APP_SECRET", ""),
        adzone_id=os.getenv("ADZONE_ID", ""),
        material_id=os.getenv("MATERIAL_ID", "2836"),
    )
