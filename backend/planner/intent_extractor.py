"""/extract-intent endpoint.

Given a raw user utterance, decide:
- what the user literally said
- what they probably actually want
- what's ambiguous
- what's missing before we can start
- which skill (if any) matches
"""

from __future__ import annotations

from .models import call_fast_json
from .skill_library import get_library


SYSTEM = """You are the intent extractor for a live AI trainer.

Given a user utterance, return JSON with exactly these fields:
- stated_goal: the literal request
- likely_actual_goal: what the user probably actually wants beneath the literal request
- ambiguities: list of unclear things in the request (empty if clear)
- missing_inputs: list of information we need before we can teach effectively (e.g. audience, level, context)
- matched_skill_id: skill id if obvious, else null

Available skills will be listed in the user message. Pick from those ids only.

Respond with JSON only, no prose, no markdown fencing."""


async def extract_intent(utterance: str, context: dict) -> dict:
    library = get_library()
    skills_list = "\n".join(f"- {sid}" for sid in library.list_skills())

    user = f"""User utterance: {utterance}

Session context: {context}

Available skills:
{skills_list or "(none registered)"}

Return the JSON now."""

    return await call_fast_json(SYSTEM, user)