import pytest
from unittest.mock import AsyncMock, patch
from agent.tagger import tag_product


@pytest.mark.asyncio
async def test_tag_product_returns_dict():
    mock_resp = {
        "style": ["简约"],
        "body_type": ["梨形", "沙漏形"],
        "season": ["春季", "夏季"],
        "keywords": ["显瘦", "百搭"]
    }
    with patch("agent.tagger.call_ollama", new_callable=AsyncMock) as mock_ollama:
        mock_ollama.return_value = mock_resp
        result = await tag_product("白色V领雪纺衬衫显瘦款", price=89.0, category="上装")
    assert "style" in result
    assert "body_type" in result
    assert "season" in result
    assert isinstance(result["style"], list)


@pytest.mark.asyncio
async def test_tag_product_handles_ollama_failure():
    with patch("agent.tagger.call_ollama", new_callable=AsyncMock) as mock_ollama:
        mock_ollama.side_effect = Exception("Connection refused")
        result = await tag_product("商品标题", price=100.0, category="上装")
    assert result == {"style": [], "body_type": [], "season": [], "keywords": []}
