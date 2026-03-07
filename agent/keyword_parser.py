from typing import Dict

# MVP: hardcoded keyword templates per body type
# Keep keywords to ≤3 words to ensure Taobao API returns results
TEMPLATES: Dict[str, Dict[str, str]] = {
    "梨形": {
        "上装": "梨形 上衣 显瘦",
        "下装": "梨形 阔腿裤 高腰",
        "鞋子": "小白鞋 女",
        "配件": "包包 通勤 女",
    },
    "苹果形": {
        "上装": "苹果形 上衣 遮肚",
        "下装": "直筒裤 显瘦 女",
        "鞋子": "女鞋 百搭",
        "配件": "包包 女",
    },
}
DEFAULT_TEMPLATE: Dict[str, str] = {
    "上装": "女 上衣 显瘦",
    "下装": "女 裤子 显瘦",
    "鞋子": "女鞋 百搭",
    "配件": "包包 女",
}


def parse_keywords(theme: str, style: str, season: str, body_type: str) -> Dict[str, str]:
    style = style or ""
    season = season or ""
    theme = theme or ""
    template = TEMPLATES.get(body_type, DEFAULT_TEMPLATE)
    return {cat: kw for cat, kw in template.items()}
