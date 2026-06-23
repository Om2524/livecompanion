"""Session runner: orchestrates planner + BrowserUse worker for a session.

This is the runtime that the Realtime session manager will drive. Each
training session creates a BrowserUse session, and each next-action call
either asks the user a question, speaks narration, runs a browser task,
or hands off to the learner.
"""

from __future__ import annotations

import logging
from typing import Any, AsyncIterator, Dict, Optional

from browser_use import BrowserUseWorker, TaskEvent, get_worker
from session.store import Session, get_store

from planner import action_selector, intent_extractor, prompt_builder, replanner, result_evaluator
from planner.skill_library import get_library
from planner.models import call_fast_json


logger = logging.getLogger(__name__)


class SessionRunner:
    def __init__(self) -> None:
        self._store = get_store()
        self._worker: BrowserUseWorker = get_worker()
        self._library = get_library()

    async def _extract_user_answer(
        self,
        step_id: str,
        collects: Dict[str, str],
        user_utterance: str,
    ) -> Dict[str, Any]:
        """Use the LLM to extract structured answers from a free-form user utterance."""
        if not collects:
            return {}
        system = """You extract structured answers from a free-form user utterance.

Given a set of fields to collect, return a JSON object with each field name and the extracted value.
- Use the user's own words when possible
- If the user didn't address a field, set it to null
- Keep values concise (1-2 sentences max per field)
- Return JSON only, no prose, no markdown fencing."""

        fields_desc = "\n".join(f"- {k}: {v}" for k, v in collects.items())
        user = f"""Step: {step_id}
Fields to extract:
{fields_desc}

User said: {user_utterance}

Return the JSON now."""

        try:
            return await call_fast_json(system, user)
        except Exception as e:
            logger.exception("Failed to extract user answer")
            return {}

    async def start_session(self, user_goal: str) -> Session:
        session = self._store.create()
        session.user_goal = user_goal

        # Extract intent
        intent = await intent_extractor.extract_intent(user_goal, {})
        matched_skill = intent.get("matched_skill_id")
        if matched_skill and self._library.get_skill(matched_skill):
            session.skill_id = matched_skill

        # Open browser session
        try:
            bs = await self._worker.create_session(enable_recording=False)
            session.browser_session_id = bs.session_id
            session.browser_live_url = bs.live_url
        except Exception as e:
            logger.exception("Failed to create BrowserUse session")
            session.browser_live_url = None
            session.history.append({"event": "browser_session_failed", "error": str(e)})

        self._store.update(session)
        return session

    async def next_action(
        self,
        session_id: str,
        user_utterance: Optional[str],
        last_action_result: Optional[Dict[str, Any]],
        learner_profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        session = self._store.get(session_id)
        if session is None:
            raise ValueError(f"Unknown session: {session_id}")

        # If we just completed an ask_user step and the user has answered,
        # extract the answer into collected_inputs.
        last_completed_step = None
        for s in reversed(session.steps):
            if s.status == "in_progress":
                last_completed_step = s
                break

        if (
            last_completed_step
            and user_utterance
            and last_completed_step.step_id
        ):
            manifest = self._library.get_skill(session.skill_id) if session.skill_id else None
            if manifest:
                step_def = manifest.steps.get(last_completed_step.step_id)
                if step_def and step_def.kind == "ask_user":
                    # Read the collects map from workflow.json directly (extra field)
                    raw_workflow = self._library.get_skill(session.skill_id)
                    if raw_workflow:
                        # Load raw workflow.json to access the extra 'collects' field
                        import json
                        from pathlib import Path

                        wf_path = (
                            Path(__file__).resolve().parent.parent
                            / "skills"
                            / session.skill_id
                            / "workflow.json"
                        )
                        if wf_path.exists():
                            with wf_path.open("r", encoding="utf-8") as f:
                                raw = json.load(f)
                            step_raw = raw.get("steps", {}).get(last_completed_step.step_id, {})
                            collects = step_raw.get("collects", {})
                            if collects:
                                extracted = await self._extract_user_answer(
                                    last_completed_step.step_id,
                                    collects,
                                    user_utterance,
                                )
                                for k, v in extracted.items():
                                    if v is not None:
                                        session.collected_inputs[k] = v

        # Mark last step as completed
        if last_completed_step is not None:
            from datetime import datetime

            last_completed_step.ended_at = datetime.utcnow()
            last_completed_step.status = "completed"

        action = await action_selector.next_action(
            session=session.to_dict(),
            learner=learner_profile,
            user_utterance=user_utterance,
            last_action_result=last_action_result,
        )

        # Record the step
        from datetime import datetime
        from session.store import StepRecord

        session.steps.append(
            StepRecord(
                step_id=action.get("step_id", "unknown"),
                phase=action.get("phase", "unknown"),
                mode=action.get("mode", "unknown"),
                started_at=datetime.utcnow(),
            )
        )
        # Track history for the frontend
        session.history.append(
            {
                "ts": datetime.utcnow().isoformat(),
                "step_id": action.get("step_id"),
                "kind": action.get("kind"),
                "phase": action.get("phase"),
                "user_utterance": user_utterance,
                "result_passed": (
                    (last_action_result or {}).get("evaluation", {}).get("passed")
                    if last_action_result
                    else None
                ),
            }
        )
        session.current_step_id = action.get("step_id")
        self._store.update(session)
        return action

    async def run_browser_step(
        self,
        session_id: str,
        step_id: str,
        task: str,
        expected_output: str,
        tool: str,
    ) -> AsyncIterator[Dict[str, Any]]:
        """Execute a browser_action step, yielding events + final result."""
        session = self._store.get(session_id)
        if session is None:
            raise ValueError(f"Unknown session: {session_id}")
        if session.browser_session_id is None:
            yield {"type": "error", "message": "No browser session attached"}
            return

        def sync_callback(event: TaskEvent) -> None:
            # Yield needs async; we just collect and let the iterator handle it
            pass

        result = await self._worker.run_task(
            session_id=session.browser_session_id,
            task=task,
            event_callback=sync_callback,
        )

        yield {
            "type": "task_complete",
            "step_id": step_id,
            "tool": tool,
            "expected_output": expected_output,
            "output": result.output,
            "events": [
                {
                    "role": e.role,
                    "type": e.type,
                    "summary": e.summary,
                    "screenshot_url": e.screenshot_url,
                }
                for e in result.events
            ],
            "recording_url": result.recording_url,
            "error": result.error,
        }

    async def evaluate_step(
        self,
        step_id: str,
        tool: str,
        task: str,
        expected_outcome: str,
        result: Dict[str, Any],
        learner_attempt: bool = False,
    ) -> Dict[str, Any]:
        return await result_evaluator.evaluate(
            step_id=step_id,
            tool=tool,
            task=task,
            expected_outcome=expected_outcome,
            result=result,
            learner_attempt=learner_attempt,
        )

    async def end_session(self, session_id: str) -> None:
        session = self._store.get(session_id)
        if session is None:
            return
        if session.browser_session_id:
            await self._worker.stop_session(session.browser_session_id)
        session.status = "ended"
        self._store.update(session)


_runner = SessionRunner()


def get_runner() -> SessionRunner:
    return _runner