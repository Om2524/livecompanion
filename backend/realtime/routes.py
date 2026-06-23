"""HTTP routes for Realtime SDP exchange and config."""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from config import get_settings
from .token import RealtimeError, exchange_sdp
from .session_manager import (
    PLANNER_TOOLS,
    REALTIME_SYSTEM_PROMPT,
    RealtimeSessionManager,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/realtime", tags=["realtime"])


class SDPRequest(BaseModel):
    sdp: str
    session_id: str
    voice: str = "alloy"


@router.post("/sdp")
async def exchange_sdp_route(req: SDPRequest) -> Dict[str, Any]:
    """Exchange an SDP offer from the browser for an SDP answer from OpenAI.

    This is the unified interface: the browser sends its WebRTC SDP offer
    here, we forward it to OpenAI along with session configuration, and
    return OpenAI's SDP answer.
    """
    settings = get_settings()
    try:
        answer_sdp = await exchange_sdp(
            api_key=settings.openai_api_key,
            sdp_offer=req.sdp,
            model=settings.openai_realtime_model,
            voice=req.voice,
            instructions=REALTIME_SYSTEM_PROMPT,
            tools=PLANNER_TOOLS,
        )
    except RealtimeError as e:
        logger.error("Realtime SDP exchange failed: %s", e)
        raise HTTPException(status_code=502, detail=str(e))

    return {
        "type": "answer",
        "sdp": answer_sdp,
        "session_id": req.session_id,
        "model": settings.openai_realtime_model,
        "voice": req.voice,
    }


@router.get("/config")
async def realtime_config() -> Dict[str, Any]:
    mgr = RealtimeSessionManager()
    return {
        "model": mgr.get_model(),
        "voice": "alloy",
        "system_prompt": mgr.get_system_prompt(),
        "tools": mgr.get_tools(),
    }