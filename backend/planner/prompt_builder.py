"""/build-prompt endpoint.

Constructs a tool-optimized prompt using a chosen framework (RTCO, RISEN,
CO-STAR). The principle being taught is returned alongside so the trainer
can narrate it.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .models import call_fast_json


SYSTEM = """You are a prompt engineer for a live AI trainer.

Given a Role, Task, Context, Output format, Constraints, and the target tool,
draft a complete prompt using the chosen framework. The prompt will be typed
into the tool by a browser automation agent, so it must:
- Be self-contained (the agent cannot ask follow-ups)
- Be unambiguous about output format (always specify schema)
- Include explicit stop conditions for errors (CAPTCHA, login, etc.)
- Use the tool's natural language (e.g. ChatGPT likes structured roles;
  Perplexity likes query+source preferences; Google search wants keywords)

Also return:
- principle_being_taught: a 1-sentence principle the learner should remember
- common_mistake_to_avoid: a 1-sentence mistake to call out

Return JSON only with: drafted_prompt, principle_being_taught,
common_mistake_to_avoid."""


TOOL_GUIDANCE = {
    "chatgpt": "OpenAI ChatGPT: prefers role+context, good at structured output if you specify the schema. Use markdown or JSON format.",
    "claude": "Anthropic Claude: prefers detailed context with examples, responds well to XML tags for structure.",
    "gemini": "Google Gemini: good for current events and grounded answers. Specify source preference.",
    "perplexity": "Perplexity: search-oriented. Lead with the question, specify time range, ask for source citations.",
    "google_search": "Google Search: prefer keyword-style queries. Use operators (quotes, site:) when needed.",
    "youtube": "YouTube: prefer video title + topic for discovery. No login required for viewing.",
    "google_slides": "Google Slides: structural actions (create slide, add text) — not a prompt tool. Skip prompt generation.",
    "google_docs": "Google Docs: text insertion. Skip prompt generation.",
    "canva": "Canva: visual editor. Skip prompt generation.",
    "generic": "Generic web destination. Be explicit about the destination URL and what to do there.",
}


async def build_prompt(
    framework: str,
    role: str,
    task: str,
    context: Dict[str, Any],
    output_format: str,
    constraints: List[str],
    tool: str,
) -> Dict[str, Any]:
    tool_guidance = TOOL_GUIDANCE.get(tool, TOOL_GUIDANCE["generic"])

    user = f"""Framework: {framework}
Tool: {tool} ({tool_guidance})

Role: {role}
Task: {task}
Context: {context}
Output format: {output_format}
Constraints: {constraints}

Return the JSON now."""

    return await call_fast_json(SYSTEM, user)