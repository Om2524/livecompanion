"""Session HTTP routes."""

from __future__ import annotations

from typing import Any, AsyncIterator, Dict, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from recall import RecallError, get_client as get_recall_client

from .runner import get_runner
from .store import get_store
from config import get_settings


router = APIRouter(prefix="/sessions", tags=["sessions"])


class StartWithMeetingRequest(BaseModel):
    meeting_url: str
    user_goal: str
    level: str = "beginner"
    duration_minutes: int = 30
    allowed_tools: list[str] = []


@router.post("/start-with-meeting")
async def start_with_meeting(req: StartWithMeetingRequest) -> Dict[str, Any]:
    """Create a session AND a Recall.ai bot that joins the meeting.

    Atomic from the caller's perspective — if bot creation fails,
    the session is rolled back.
    """
    settings = get_settings()
    runner = get_runner()

    # Validate meeting URL format
    meeting_url = req.meeting_url.strip()
    if not (
        "meet.google.com" in meeting_url
        or "zoom.us" in meeting_url
        or "teams.microsoft.com" in meeting_url
        or "webex.com" in meeting_url
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "meeting_url must be a Google Meet, Zoom, Teams, or Webex URL. "
                f"Got: {meeting_url}"
            ),
        )

    # Validate public Trainer Stage URL is configured
    public_url = settings.public_trainer_stage_url
    if not public_url:
        raise HTTPException(
            status_code=503,
            detail=(
                "PUBLIC_TRAINER_STAGE_URL is not configured. "
                "Deploy the frontend (or run ngrok) and set the URL in backend/.env "
                "before starting a meeting session."
            ),
        )

    # Step 1: create session (this also creates a BrowserUse session)
    session = await runner.start_session(req.user_goal)

    # Step 2: create Recall.ai bot
    recall = get_recall_client()
    try:
        bot = await recall.create_bot(
            meeting_url=meeting_url,
            bot_name=settings.bot_name,
            webpage_url=public_url,
            metadata={
                "session_id": session.session_id,
                "user_goal": req.user_goal,
                "level": req.level,
            },
        )
    except RecallError as e:
        # Roll back the session so we don't leave a stale BrowserUse session
        await runner.end_session(session.session_id)
        raise HTTPException(status_code=502, detail=f"Recall.ai bot creation failed: {e}")

    # Step 3: stash bot_id on the session
    session.collected_inputs["meeting_url"] = meeting_url
    session.collected_inputs["level"] = req.level
    session.collected_inputs["duration_minutes"] = req.duration_minutes
    session.collected_inputs["recall_bot_id"] = bot.bot_id
    self_ref = get_store()
    self_ref.update(session)

    return {
        "session_id": session.session_id,
        "skill_id": session.skill_id,
        "browser_live_url": session.browser_live_url,
        "status": session.status,
        "bot": {
            "bot_id": bot.bot_id,
            "status": bot.status,
            "meeting_url": bot.meeting_url,
        },
        "public_trainer_stage_url": public_url,
    }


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
    store = get_store()
    session = store.get(session_id)
    # Stop Recall.ai bot if there is one
    if session and session.collected_inputs.get("recall_bot_id"):
        try:
            await get_recall_client().stop_bot(
                session.collected_inputs["recall_bot_id"]
            )
        except RecallError as e:
            # Log but don't fail — we still want to end the local session
            import logging
            logging.getLogger(__name__).warning(
                "Failed to stop Recall.ai bot: %s", e
            )
    await runner.end_session(session_id)
    return {"status": "ended"}


@router.post("/webhook/recall")
async def recall_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Receive bot status change events from Recall.ai.

    Configured in the Recall.ai webhook dashboard. Recall signs requests;
    we accept any payload for Week 2 (verification deferred to Week 3+).
    """
    import logging
    logger = logging.getLogger(__name__)

    event = payload.get("event", "")
    bot_data = payload.get("data", {}).get("bot", {})
    bot_id = bot_data.get("id")
    sub_code = payload.get("data", {}).get("sub_code")

    logger.info(
        "Recall.ai webhook: event=%s bot_id=%s sub_code=%s",
        event,
        bot_id,
        sub_code,
    )

    # Find session by bot_id and update state
    if bot_id:
        store = get_store()
        for s in store.all():
            if s.collected_inputs.get("recall_bot_id") == bot_id:
                s.history.append(
                    {
                        "event": "recall_webhook",
                        "recall_event": event,
                        "sub_code": sub_code,
                        "ts": payload.get("data", {}).get("created_at"),
                    }
                )
                if event in ("bot.removed", "bot.leave_detected", "bot.call_ended"):
                    s.status = "ended"
                store.update(s)
                break

    return {"received": True}