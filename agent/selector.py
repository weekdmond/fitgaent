import json
import os
import anthropic
from google import genai
from pathlib import Path
from typing import Dict, List, Any

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "selector" / "v1.0.md"

PROVIDERS = ("claude", "gemini")


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _strip_fences(text: str) -> str:
    if text.startswith("```"):
        lines = text.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)
    return text


def _call_claude(prompt: str) -> str:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text


def _call_gemini(prompt: str) -> str:
    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    return response.text


def select_outfit(
    candidates: Dict[str, List[Dict[str, Any]]],
    theme: str,
    style: str,
    budget: int,
    season: str,
    body_type: str,
    provider: str = "claude",
) -> Dict[str, Any]:
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider '{provider}'. Choose from: {PROVIDERS}")

    prompt_template = _load_prompt()
    prompt = prompt_template.format(
        theme=theme,
        body_type=body_type,
        style=style,
        season=season,
        budget=budget,
        candidates_json=json.dumps(candidates, ensure_ascii=False, indent=2),
    )

    text = _call_claude(prompt) if provider == "claude" else _call_gemini(prompt)
    text = _strip_fences(text)

    try:
        return json.loads(text.strip())
    except json.JSONDecodeError as e:
        raise ValueError(f"{provider} returned invalid JSON: {e}\nRaw response:\n{text}") from e
