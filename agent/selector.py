import json
import os
import anthropic
from pathlib import Path
from typing import Dict, List, Any

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "selector" / "v1.0.md"


def _load_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def select_outfit(
    candidates: Dict[str, List[Dict[str, Any]]],
    theme: str,
    style: str,
    budget: int,
    season: str,
    body_type: str,
) -> Dict[str, Any]:
    prompt_template = _load_prompt()
    candidates_json = json.dumps(candidates, ensure_ascii=False, indent=2)

    prompt = prompt_template.format(
        theme=theme,
        body_type=body_type,
        style=style,
        season=season,
        budget=budget,
        candidates_json=candidates_json,
    )

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )

    text = message.content[0].text
    # Strip markdown code fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove opening fence line (```json or ```)
        lines = lines[1:]
        # Remove closing fence line if present (handles trailing whitespace/newlines)
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)

    try:
        return json.loads(text.strip())
    except json.JSONDecodeError as e:
        raise ValueError(f"Claude returned invalid JSON: {e}\nRaw response:\n{text}") from e
