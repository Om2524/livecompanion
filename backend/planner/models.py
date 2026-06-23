"""OpenAI client wrappers used by the planner endpoints.

Two model tiers:
- Strong (gpt-4.1): build-workflow, replan
- Fast (gpt-4.1-mini): extract-intent, next-action, build-prompt, evaluate
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from openai import AsyncOpenAI

from config import get_settings


_settings = get_settings()
_client = AsyncOpenAI(api_key=_settings.openai_api_key)


async def call_strong(
    system: str,
    user: str,
    *,
    response_format: Optional[Dict[str, Any]] = None,
    temperature: float = 0.3,
) -> str:
    """Call the strong reasoning model. Returns the raw text response."""
    kwargs: Dict[str, Any] = {
        "model": _settings.openai_planner_strong_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
    }
    if response_format is not None:
        kwargs["response_format"] = response_format
    resp = await _client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content or ""


async def call_fast(
    system: str,
    user: str,
    *,
    response_format: Optional[Dict[str, Any]] = None,
    temperature: float = 0.3,
) -> str:
    """Call the fast model. Returns the raw text response."""
    kwargs: Dict[str, Any] = {
        "model": _settings.openai_planner_fast_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
    }
    if response_format is not None:
        kwargs["response_format"] = response_format
    resp = await _client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content or ""


async def call_fast_json(
    system: str,
    user: str,
    *,
    temperature: float = 0.3,
) -> Dict[str, Any]:
    """Call the fast model with JSON response format enforced."""
    text = await call_fast(
        system,
        user,
        response_format={"type": "json_object"},
        temperature=temperature,
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Model returned invalid JSON: {e}\n\nText:\n{text}") from e


async def call_strong_json(
    system: str,
    user: str,
    *,
    temperature: float = 0.3,
) -> Dict[str, Any]:
    """Call the strong model with JSON response format enforced."""
    text = await call_strong(
        system,
        user,
        response_format={"type": "json_object"},
        temperature=temperature,
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Model returned invalid JSON: {e}\n\nText:\n{text}") from e