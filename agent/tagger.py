import json
import httpx
from typing import Dict, List

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:7b"

EMPTY_TAGS: Dict[str, List] = {"style": [], "body_type": [], "season": [], "keywords": []}

STYLES = ["简约", "休闲", "复古", "甜美", "街头", "优雅", "运动"]
BODY_TYPES = ["梨形", "苹果形", "沙漏形", "直筒形"]
SEASONS = ["春季", "夏季", "秋季", "冬季"]

TAG_PROMPT = """你是一个服装商品分析专家。分析以下商品，输出JSON格式标签，不要输出其他任何内容。

商品标题：{title}
价格：{price}元
类目：{category}

输出格式（严格JSON，只选择列表中存在的值）：
{{
  "style": {styles},
  "body_type": {body_types},
  "season": {seasons},
  "keywords": ["最多3个描述关键词"]
}}"""


async def call_ollama(prompt: str) -> dict:
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "")
        start = raw.find("{")
        end = raw.rfind("}") + 1
        return json.loads(raw[start:end])


async def tag_product(title: str, price: float, category: str) -> dict:
    prompt = TAG_PROMPT.format(
        title=title, price=price, category=category,
        styles=json.dumps(STYLES, ensure_ascii=False),
        body_types=json.dumps(BODY_TYPES, ensure_ascii=False),
        seasons=json.dumps(SEASONS, ensure_ascii=False),
    )
    try:
        result = await call_ollama(prompt)
        return {
            "style": result.get("style", []),
            "body_type": result.get("body_type", []),
            "season": result.get("season", []),
            "keywords": result.get("keywords", []),
        }
    except Exception:
        return dict(EMPTY_TAGS)
