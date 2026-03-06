from typing import Dict

# MVP: hardcoded keyword templates per body type
TEMPLATES: Dict[str, Dict[str, str]] = {
    "梨形": {
        "上装": "{season} 梨形身材 上衣 显瘦 {style}",
        "下装": "梨形 阔腿裤 高腰 {season} {style}",
        "鞋子": "{style} 小白鞋 女 {season}",
        "配件": "{style} 包包 通勤 女",
    },
    "苹果形": {
        "上装": "{season} 苹果形 上衣 遮肚 {style}",
        "下装": "苹果形 直筒裤 {season} {style}",
        "鞋子": "{style} 女鞋 {season}",
        "配件": "{style} 包包 女",
    },
}
DEFAULT_TEMPLATE: Dict[str, str] = {
    "上装": "{season} 女 上衣 显瘦 {style}",
    "下装": "{season} 女 裤子 {style}",
    "鞋子": "{style} 女鞋 {season}",
    "配件": "{style} 包包 女",
}


def parse_keywords(theme: str, style: str, season: str, body_type: str) -> Dict[str, str]:
    style = style or ""
    season = season or ""
    theme = theme or ""
    template = TEMPLATES.get(body_type, DEFAULT_TEMPLATE)
    return {
        cat: kw.format(season=season, style=style, theme=theme)
        for cat, kw in template.items()
    }
