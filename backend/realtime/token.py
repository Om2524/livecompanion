"""OpenAI Realtime API client (unified interface).

We use the unified interface rather than ephemeral tokens because:
- Server controls session config (tools, instructions, voice)
- No token expiry race conditions
- Browser just exchanges SDP via our backend

Flow:
  Browser                     Backend                    OpenAI
     │── POST /realtime/sdp ──▶│                           │
     │    (body: SDP offer)    │── POST /v1/realtime/calls▶│
     │                         │   (multipart: SDP +      │
     │                         │    session config JSON)   │
     │                         │◀────── SDP answer ──────│
     │◀──── SDP answer ───────│                           │
     │── setRemoteDescription()                          │
     │── WebRTC peer connection established               │
     │                                                       │
     │   audio + data channel events flow over WebRTC        │
```

OpenAI Realtime endpoints (per https://platform.openai.com/docs/guides/realtime-webrtc):
- POST https://api.openai.com/v1/realtime/calls — unified interface, SDP exchange
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import httpx


logger = logging.getLogger(__name__)


OPENAI_REALTIME_CALLS_URL = "https://api.openai.com/v1/realtime/calls"


async def exchange_sdp(
    api_key: str,
    sdp_offer: str,
    *,
    model: str,
    voice: str = "alloy",
    instructions: Optional[str] = None,
    tools: Optional[list] = None,
    safety_identifier: Optional[str] = None,
) -> str:
    """Exchange a WebRTC SDP offer for an SDP answer via OpenAI's unified interface.

    The browser creates a peer connection, generates an SDP offer with
    `createOffer()`, then sends that SDP to this endpoint. We forward it
    to OpenAI along with session configuration and return OpenAI's SDP
    answer to the browser.

    Returns the SDP answer string. The browser calls
    `setRemoteDescription({ type: "answer", sdp })` to complete the
    peer connection setup.

    Audio is then exchanged directly between the browser and OpenAI over
    the WebRTC peer connection. Tool/function calls flow over the data
    channel.
    """
    session_config: Dict[str, Any] = {
        "type": "realtime",
        "model": model,
        "audio": {
            "output": {"voice": voice},
        },
    }
    if instructions is not None:
        session_config["instructions"] = instructions
    if tools is not None:
        session_config["tools"] = tools

    headers: Dict[str, str] = {
        "Authorization": f"Bearer {api_key}",
    }
    if safety_identifier is not None:
        headers["OpenAI-Safety-Identifier"] = safety_identifier

    form_data = {
        "sdp": (None, sdp_offer, "application/sdp"),
        "session": (None, _json_dumps(session_config), "application/json"),
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            OPENAI_REALTIME_CALLS_URL,
            headers=headers,
            files=form_data,
        )

    if resp.status_code >= 400:
        raise RealtimeError(
            f"OpenAI Realtime SDP exchange failed: {resp.status_code} {resp.text}"
        )

    answer_sdp = resp.text
    logger.info(
        "OpenAI Realtime SDP exchange OK for model=%s (answer length=%d)",
        model,
        len(answer_sdp),
    )
    return answer_sdp


def _json_dumps(obj: Any) -> str:
    import json

    return json.dumps(obj)


class RealtimeError(RuntimeError):
    pass