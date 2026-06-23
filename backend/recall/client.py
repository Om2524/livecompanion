"""Recall.ai REST API client.

Wraps the subset of Recall.ai endpoints we need:
- POST /api/v1/bot/                          create a bot
- GET  /api/v1/bot/{bot_id}/                get bot status
- DELETE /api/v1/bot/{bot_id}/              make bot leave
- POST /api/v1/bot/{bot_id}/send_chat_message/  send a chat message

Auth: Authorization: <RECALL_API_KEY> header.

Recall uses region-based base URLs. We default to us-east-1 since that's
the default region in their docs.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx


logger = logging.getLogger(__name__)


DEFAULT_BASE_URL = "https://ap-northeast-1.recall.ai"


@dataclass
class Bot:
    bot_id: str
    meeting_url: str
    status: str
    bot_name: Optional[str] = None
    join_at: Optional[str] = None
    created_at: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)


class RecallClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers={
                "Authorization": api_key,
                "Content-Type": "application/json",
            },
            timeout=timeout,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "RecallClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()

    async def create_bot(
        self,
        meeting_url: str,
        bot_name: str,
        webpage_url: str,
        *,
        variant: str = "web_4_core",
        join_at: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Bot:
        """Create a bot that joins a meeting and streams our Trainer Stage URL
        as its camera feed.

        variant "web_4_core" gives 4× CPU and 7× RAM vs the default — needed
        to keep the live BrowserUse iframe + audio + video pipeline smooth.
        """
        payload: Dict[str, Any] = {
            "meeting_url": meeting_url,
            "bot_name": bot_name,
            "output_media": {
                "camera": {
                    "kind": "webpage",
                    "config": {
                        "url": webpage_url,
                    },
                },
            },
            "variant": {
                "google_meet": variant,
                "zoom": variant,
                "microsoft_teams": variant,
                "webex": variant,
            },
            "recording_config": {
                "include_bot_in_recording": {"audio": True},
            },
        }
        if join_at is not None:
            payload["join_at"] = join_at.isoformat() + "Z"
        if metadata is not None:
            payload["metadata"] = metadata

        logger.info(
            "Creating Recall.ai bot: meeting=%s bot_name=%s webpage=%s",
            meeting_url,
            bot_name,
            webpage_url,
        )

        resp = await self._client.post("/api/v1/bot/", json=payload)
        if resp.status_code >= 400:
            raise RecallError(
                f"Recall.ai create_bot failed: {resp.status_code} {resp.text}"
            )
        data = resp.json()
        return _parse_bot(data)

    async def get_bot(self, bot_id: str) -> Bot:
        resp = await self._client.get(f"/api/v1/bot/{bot_id}/")
        if resp.status_code >= 400:
            raise RecallError(
                f"Recall.ai get_bot failed: {resp.status_code} {resp.text}"
            )
        return _parse_bot(resp.json())

    async def stop_bot(self, bot_id: str) -> None:
        """Make the bot leave the call."""
        resp = await self._client.delete(f"/api/v1/bot/{bot_id}/")
        if resp.status_code >= 400 and resp.status_code != 404:
            raise RecallError(
                f"Recall.ai stop_bot failed: {resp.status_code} {resp.text}"
            )

    async def send_chat_message(self, bot_id: str, message: str) -> None:
        """Send a message to the meeting chat from the bot."""
        resp = await self._client.post(
            f"/api/v1/bot/{bot_id}/send_chat_message/",
            json={"message": message},
        )
        if resp.status_code >= 400:
            raise RecallError(
                f"Recall.ai send_chat_message failed: {resp.status_code} {resp.text}"
            )


class RecallError(RuntimeError):
    pass


def _parse_bot(data: Dict[str, Any]) -> Bot:
    return Bot(
        bot_id=str(data.get("id") or data.get("bot_id")),
        meeting_url=data.get("meeting_url", ""),
        status=data.get("status", "unknown"),
        bot_name=data.get("bot_name"),
        join_at=data.get("join_at"),
        created_at=data.get("created_at"),
        raw=data,
    )


_client: Optional[RecallClient] = None


def get_client() -> RecallClient:
    global _client
    if _client is None:
        from config import get_settings

        settings = get_settings()
        _client = RecallClient(
            api_key=settings.recall_api_key,
            base_url=settings.recall_base_url,
        )
    return _client