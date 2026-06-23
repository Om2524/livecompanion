"""Session HTTP routes."""

from __future__ import annotations

from typing import Any, AsyncIterator, Dict, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from .runner import get_runner
from .store import get_store


router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("")
async def create_session(payload: Dict[str, Any]) -> Dict[str, Any]:
    runner = get_runner()
    user_goal = payload.get("user_goal", "")
    if not user_goal:
        raise HTTPException(status_code=400, detail="user_goal is required")
    session = await runner.start_session(user_goal)
    return {
        "session_id": session.session_id,
        "skill_id": session.skill_id,
        "browser_live_url": session.browser_live_url,
        "status": session.status,
    }


@router.get("/{session_id}")
async def get_session(session_id: str) -> Dict[str, Any]:
    store = get_store()
    session = store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session.to_dict()


@router.post("/{session_id}/next-action")
async def next_action(session_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    runner = get_runner()
    try:
        action = await runner.next_action(
            session_id=session_id,
            user_utterance=payload.get("user_utterance"),
            last_action_result=payload.get("last_action_result"),
            learner_profile=payload.get("learner_profile"),
        )
        return action
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{session_id}/browser-step")
async def browser_step(session_id: str, payload: Dict[str, Any]) -> StreamingResponse:
    runner = get_runner()

    async def event_generator() -> AsyncIterator[bytes]:
        try:
            async for evt in runner.run_browser_step(
                session_id=session_id,
                step_id=payload["step_id"],
                task=payload["task"],
                expected_output=payload.get("expected_output", ""),
                tool=payload.get("tool", "generic"),
            ):
                import json

                yield (json.dumps(evt, default=str) + "\n").encode()
        except ValueError as e:
            import json

            yield (json.dumps({"type": "error", "message": str(e)}) + "\n").encode()

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")


@router.post("/{session_id}/evaluate")
async def evaluate_step(session_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    runner = get_runner()
    return await runner.evaluate_step(
        step_id=payload["step_id"],
        tool=payload["tool"],
        task=payload["task"],
        expected_outcome=payload.get("expected_outcome", ""),
        result=payload.get("result", {}),
        learner_attempt=payload.get("learner_attempt", False),
    )


@router.post("/{session_id}/end")
async def end_session(session_id: str) -> Dict[str, Any]:
    runner = get_runner()
    await runner.end_session(session_id)
    return {"status": "ended"}