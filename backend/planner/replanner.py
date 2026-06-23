"""/replan endpoint.

Called when something went wrong or the user corrected us. Returns the
next action with explanation of why we're changing course.
"""

from __future__ import annotations

from typing import Any, Dict

from .models import call_strong_json


SYSTEM = """You are a replanner for a live AI trainer.

Given the current session state, what triggered the replan, and any context
update, return:
- explanation: 1-2 sentence narration explaining to the learner why we're
  changing course (frame failure as a teaching moment)
- action: the next NextActionResponse-shaped action to take

The action should follow the same shape as /next-action output. Be specific
about what tool, what task, and what the narration says.

Return JSON only with: explanation, action."""


async def replan(
    session: Dict[str, Any],
    learner: Dict[str, Any] | None,
    trigger: str,
    context_update: Dict[str, Any],
) -> Dict[str, Any]:
    user = f"""Session: {session}
Learner: {learner or {}}
Trigger: {trigger}
Context update: {context_update}

Produce the replan JSON now."""

    return await call_strong_json(SYSTEM, user)