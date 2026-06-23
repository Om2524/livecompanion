"""/next-action endpoint.

The most-frequently-called endpoint. Given current session state, returns
the next action to take: a browser action (with task for BrowserUse), an
ask_user, a narration_only, a browser_handoff, a feedback, or a deliver_artifact.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import call_fast_json
from .skill_library import get_library


# Jinja env for prompt template rendering
_PROMPTS_ROOT = Path(__file__).resolve().parent.parent / "skills"
_jinja_env = Environment(
    loader=FileSystemLoader(str(_PROMPTS_ROOT)),
    autoescape=select_autoescape(disabled_extensions=("txt",), default=False),
    trim_blocks=True,
    lstrip_blocks=True,
)


SYSTEM = """You are the next-action selector for a live AI trainer.

Given the current session state, learner profile, and last action result,
return the JSON for the next action to take.

The action must include:
- step_id: current workflow step id
- phase: one of diagnose | explain | demonstrate | ask | user_tries | correct | summarize
- mode: one of trainer_demonstrates | user_tries | trainer_corrects
- kind: one of ask_user | narration_only | browser_action | browser_handoff | feedback | deliver_artifact | replan
- narration: { goal, choice, principle, action, checkpoint } — ALWAYS present, all 5 fields

Plus action-specific fields:
- For browser_action: tool, task (natural-language task for the browser agent),
  expected_output, model
- For ask_user: ask (the question to speak)
- For narration_only: speech (what to say)
- For browser_handoff: handoff_context, learner_task
- For feedback: feedback (what to say about the learner's attempt)
- For deliver_artifact: artifact_type, template

Also include:
- filler: short narration to speak IMMEDIATELY while the action runs (for browser_action)
- filler_principle: short principle related to the filler (for browser_action)
- transitions: list of {when, next_step_id} describing how this step can end

The natural-language task for browser_action should:
- Specify the destination URL
- Specify what to type (include full prompt in ===BEGIN PROMPT=== markers)
- Specify what to do after submitting (wait for response, return as text)
- Include STOP conditions: CAPTCHA_DETECTED, LOGIN_REQUIRED, SITE_UNAVAILABLE, FORMAT_MISMATCH

Return JSON only, no prose, no markdown fencing."""


def _render_prompt_template(skill_id: str, template_name: str, slots: Dict[str, Any]) -> str:
    """Render a prompt template from skills/<skill>/prompts/<name>.txt with Jinja."""
    template_path = f"{skill_id}/prompts/{template_name}.txt"
    try:
        tmpl = _jinja_env.get_template(template_path)
        return tmpl.render(**slots)
    except Exception as e:
        return f"[TEMPLATE_ERROR: {e}]"


async def next_action(
    session: Dict[str, Any],
    learner: Dict[str, Any] | None,
    user_utterance: Optional[str],
    last_action_result: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    library = get_library()
    skill_id = session.get("skill_id")
    manifest = library.get_skill(skill_id) if skill_id else None

    # Render prompt templates if the workflow step references one
    rendered_prompts: Dict[str, str] = {}
    workflow_steps = []
    if manifest:
        for sid, step in manifest.steps.items():
            workflow_steps.append({
                "id": step.id,
                "phase": step.phase,
                "mode": step.mode,
                "kind": step.kind,
                "description": step.description,
            })

    # The model decides which template to use; we just make them available
    available_templates = {}
    if skill_id:
        for name, _ in (library._prompt_templates.get(skill_id, {}) or {}).items():
            available_templates[name] = f"(Jinja template at skills/{skill_id}/prompts/{name}.txt)"

    user = f"""Session state: {json.dumps(session, default=str)}
Learner: {learner or {}}
User just said: {user_utterance or "(no new utterance)"}
Last action result: {last_action_result or "(none)"}

Skill workflow steps ({skill_id}):
{json.dumps(workflow_steps, indent=2)}

Available prompt templates for this skill:
{json.dumps(available_templates, indent=2)}

Session inputs collected so far: {session.get('collected_inputs', {})}

Return the next-action JSON now. Use full, specific values for all narration fields."""

    return await call_fast_json(SYSTEM, user)


def render_template(skill_id: str, template_name: str, slots: Dict[str, Any]) -> str:
    """Public helper to render a template by skill id and template name."""
    return _render_prompt_template(skill_id, template_name, slots)