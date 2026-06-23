"""Local audio loop for Week 1.

Captures mic input and plays speaker output. Wired up after we verify the
planner + worker loop. Week 2 swaps this for the WebRTC bridge.
"""

from __future__ import annotations

import logging
from typing import AsyncIterator, Optional


logger = logging.getLogger(__name__)


class LocalAudioLoop:
    """Stub for Week 1. Real implementation uses sounddevice."""

    def __init__(self) -> None:
        self._active = False

    async def start(self) -> None:
        logger.info("LocalAudioLoop.start() — full impl in next iteration")
        self._active = True

    async def stop(self) -> None:
        self._active = False

    async def capture_mic(self) -> AsyncIterator[bytes]:
        if not self._active:
            return
        # Yield silence chunks for now
        while self._active:
            yield b"\x00" * 1024