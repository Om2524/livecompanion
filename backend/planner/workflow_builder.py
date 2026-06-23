"""/build-workflow endpoint.

Given a goal + context + skill, customize the skill's workflow.json for this
specific session by filling any session-level slots. For Week 1 this is a
light pass — most workflows come pre-customized from the skill author.
"""

from __future__ import annotations

from typing import Any, Dict

from .models import call_strong_json
from .skill_library import get_library


SYSTEM = """You are a workflow customizer for a live AI trainer.

Given a goal, context, and a hand-authored skill workflow, return a customized
workflow JSON. For Week 1, the customization is minimal:
- Confirm the entry_step is appropriate
- Confirm allowed_tools align with the goal
- Suggest any adjustments to step descriptions (e.g. wording the opening question
  to match the user's specific context)
- Do NOT add or remove steps; do NOT change phase/mode/kind

Return JSON with exactly these fields:
- entry_step: string
- skill_version: string (the version of the source skill)
- adjustments: list of {step_id, change, reason}
- ready: boolean (true if no changes needed)
"""


async def build_workflow(
    skill_id: str, goal: str, context: Dict[str, Any], allowed_tools: list
) -> Dict[str, Any]:
    library = get_library()
    manifest = library.get_skill(skill_id)
    if manifest is None:
        return {
            "error": f"Unknown skill: {skill_id}",
            "available_skills": library.list_skills(),
        }

    user = f"""Goal: {goal}
Context: {context}
Allowed tools: {allowed_tools}

Skill: {manifest.skill_id} v{manifest.version}
Entry step: {manifest.entry_step}
Steps: {[s.id for s in manifest.steps.values()]}
Trigger: {manifest.trigger}

Return the customized workflow JSON now."""

    return await call_strong_json(SYSTEM, user)