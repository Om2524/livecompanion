"""/evaluate endpoint.

Given a BrowserUse task result, decide if it passed, what to tell the
learner, and what to do next.
"""

from __future__ import annotations

from typing import Any, Dict

from .models import call_fast_json


SYSTEM = """You are a result evaluator for a live AI trainer.

Given a step's expected outcome and the actual BrowserUse task result,
decide:
- passed: boolean
- failure_mode: short tag if failed (e.g. "missing_output_format",
  "wrong_topic", "rate_limited", "truncated")
- feedback_for_learner: 1-3 sentence narration the trainer should speak
  to the learner about what just happened and what to learn from it
- next_step: id of the next workflow step (or null if you recommend
  replanning)

Be honest. If the output is mediocre, mark passed=false and explain why.
Frame feedback as a teaching moment.

RECOVERY ACCEPTANCE: If the browser agent encountered an obstacle
(login wall, CAPTCHA, site down) AND produced a strong fallback that
still meets the underlying intent of the task, mark passed=true and
note the recovery in feedback_for_learner. The agent showing
adaptability is itself a teachable moment.

Return JSON only with: passed, failure_mode, feedback_for_learner, next_step."""


async def evaluate(
    step_id: str,
    tool: str,
    task: str,
    expected_outcome: str,
    result: Dict[str, Any],
    learner_attempt: bool = False,
) -> Dict[str, Any]:
    user = f"""Step: {step_id}
Tool: {tool}
Task sent to browser agent:
{task}

Expected outcome: {expected_outcome}

Actual result:
{result}

Learner attempt: {learner_attempt}

Evaluate now."""

    return await call_fast_json(SYSTEM, user)