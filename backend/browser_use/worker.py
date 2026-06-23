"""BrowserUse Cloud worker.

Thin wrapper around the browser-use-sdk that exposes the operations the
planner needs: create_session, run_task (with streaming), stop_session,
get_recording_url.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable, Dict, List, Optional

from browser_use_sdk.v3 import AsyncBrowserUse

from config import get_settings


logger = logging.getLogger(__name__)


@dataclass
class BrowserSession:
    session_id: str
    live_url: str
    cdp_url: Optional[str] = None


@dataclass
class TaskEvent:
    """One event streamed from BrowserUse during a task."""

    role: str
    type: str
    summary: str
    data: Optional[Dict[str, Any]] = None
    screenshot_url: Optional[str] = None


@dataclass
class TaskResult:
    output: str
    llm_cost_usd: Optional[float] = None
    duration_seconds: Optional[float] = None
    events: List[TaskEvent] = field(default_factory=list)
    recording_url: Optional[str] = None
    error: Optional[str] = None


class BrowserUseWorker:
    def __init__(self) -> None:
        settings = get_settings()
        self._settings = settings
        self._client = AsyncBrowserUse(api_key=settings.browser_use_api_key)

    async def create_session(
        self,
        proxy_country_code: Optional[str] = None,
        enable_recording: bool = False,
    ) -> BrowserSession:
        kwargs: Dict[str, Any] = {}
        if proxy_country_code is not None:
            kwargs["proxy_country_code"] = proxy_country_code
        if enable_recording:
            kwargs["enable_recording"] = True

        session = await self._client.sessions.create(**kwargs)
        return BrowserSession(
            session_id=session.id,
            live_url=session.live_url,
            cdp_url=getattr(session, "cdp_url", None),
        )

    async def run_task(
        self,
        session_id: str,
        task: str,
        structured_output_schema: Optional[Any] = None,
        event_callback: Optional[Callable[[TaskEvent], Any]] = None,
    ) -> TaskResult:
        """Run a task in the given session, streaming events to the callback.

        The callback is invoked synchronously per event; if it's async, the
        caller should handle that.
        """
        kwargs: Dict[str, Any] = {
            "task": task,
            "session_id": session_id,
            "model": self._settings.browser_use_model,
        }
        if structured_output_schema is not None:
            kwargs["output_schema"] = structured_output_schema

        events: List[TaskEvent] = []
        try:
            run = self._client.run(**kwargs)
            async for msg in run:
                event = TaskEvent(
                    role=getattr(msg, "role", "assistant"),
                    type=getattr(msg, "type", "message"),
                    summary=getattr(msg, "summary", ""),
                    data=getattr(msg, "data", None),
                    screenshot_url=getattr(msg, "screenshot_url", None),
                )
                events.append(event)
                if event_callback is not None:
                    res = event_callback(event)
                    if asyncio.iscoroutine(res):
                        await res

            result = run.result
            output = result.output if hasattr(result, "output") else str(result)

            recording_url: Optional[str] = None
            try:
                recs = await self._client.sessions.wait_for_recording(session_id)
                if recs:
                    recording_url = recs[0]
            except Exception as e:
                logger.debug("No recording available: %s", e)

            return TaskResult(
                output=output if isinstance(output, str) else json.dumps(output, default=str),
                llm_cost_usd=getattr(result, "llm_cost_usd", None),
                duration_seconds=getattr(result, "duration_seconds", None),
                events=events,
                recording_url=recording_url,
            )
        except Exception as e:
            logger.exception("BrowserUse task failed")
            return TaskResult(
                output="",
                events=events,
                error=str(e),
            )

    async def stop_session(self, session_id: str) -> None:
        try:
            await self._client.sessions.stop(session_id)
        except Exception as e:
            logger.warning("Failed to stop session %s: %s", session_id, e)


_worker: Optional[BrowserUseWorker] = None


def get_worker() -> BrowserUseWorker:
    global _worker
    if _worker is None:
        _worker = BrowserUseWorker()
    return _worker