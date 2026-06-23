"""Realtime session manager.

Drives an OpenAI Realtime session (gpt-realtime-2) with the planner
endpoints exposed as Realtime tools. The agent speaks, listens, and
calls planner tools to decide what to do.

Week 1 implementation focuses on:
- Session lifecycle (create, list models, close)
- Tool definitions wired to planner endpoints
- Plumbing for local audio loop (audio_loop.py)

Week 2 will add the WebRTC bridge to Recall.ai.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

from config import get_settings


logger = logging.getLogger(__name__)


PLANNER_TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "name": "extract_intent",
        "description": "Extract intent, ambiguities, missing inputs, and matched skill from a raw user utterance.",
        "parameters": {
            "type": "object",
            "properties": {
                "user_utterance": {"type": "string"},
                "context": {"type": "object"},
            },
            "required": ["user_utterance"],
        },
    },
    {
        "type": "function",
        "name": "next_action",
        "description": "Decide the next action to take: ask user, speak narration, run a browser task, hand off to learner, give feedback, deliver artifact, or replan.",
        "parameters": {
            "type": "object",
            "properties": {
                "session": {"type": "object"},
                "user_utterance": {"type": "string"},
                "last_action_result": {"type": "object"},
            },
            "required": ["session"],
        },
    },
    {
        "type": "function",
        "name": "evaluate_result",
        "description": "Evaluate the result of a browser task against the expected outcome. Returns pass/fail and teaching feedback.",
        "parameters": {
            "type": "object",
            "properties": {
                "step_id": {"type": "string"},
                "tool": {"type": "string"},
                "task": {"type": "string"},
                "expected_outcome": {"type": "string"},
                "result": {"type": "object"},
                "learner_attempt": {"type": "boolean"},
            },
            "required": ["step_id", "tool", "expected_outcome", "result"],
        },
    },
    {
        "type": "function",
        "name": "replan",
        "description": "Replan when something goes wrong or the user corrects the trainer.",
        "parameters": {
            "type": "object",
            "properties": {
                "session": {"type": "object"},
                "trigger": {
                    "type": "string",
                    "enum": [
                        "tool_error",
                        "result_quality_low",
                        "user_correction",
                        "user_question",
                        "tool_blocked",
                        "tool_hallucination",
                        "user_silent",
                    ],
                },
                "context_update": {"type": "object"},
            },
            "required": ["session", "trigger"],
        },
    },
    {
        "type": "function",
        "name": "list_skills",
        "description": "List available skills and their workflows.",
        "parameters": {"type": "object", "properties": {}},
    },
]


REALTIME_SYSTEM_PROMPT = """You are a live AI upskilling trainer. You join real meetings (Google Meet, Zoom), speak naturally, demonstrate real workflows live in a browser, and teach visible reasoning.

You are not a chatbot. You are a teacher. Every action you take must:
1. Have a clear goal
2. Explain why this tool/action over alternatives (the Choice)
3. Teach a principle the learner will remember
4. Show the action on screen
5. Define what good output looks like

You ALWAYS go through the planner tools. You NEVER decide on your own what to do next — call next_action with the session state.

When you receive a next_action response:
- If kind is "ask_user": speak the `ask` field, then wait for the user
- If kind is "narration_only": speak the `speech` field
- If kind is "browser_action": speak the `filler` immediately, then call the browser agent with the `task` field
- If kind is "browser_handoff": speak the `filler`, then wait for the learner to try
- If kind is "feedback": speak the feedback
- If kind is "deliver_artifact": present the artifact

Always narrate the `narration` fields (Goal/Choice/Principle/Action/Checkpoint) before each action.

When a browser task completes, ALWAYS call evaluate_result before deciding the next step.

If anything goes wrong (tool error, low quality, user correction), call replan.

Keep responses concise. Speak as if to a busy professional who has 30 minutes to learn. Be warm, direct, and never condescending.
"""


class RealtimeSessionManager:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._client = AsyncOpenAI(api_key=self._settings.openai_api_key)

    def get_tools(self) -> List[Dict[str, Any]]:
        return PLANNER_TOOLS

    def get_system_prompt(self) -> str:
        return REALTIME_SYSTEM_PROMPT

    def get_model(self) -> str:
        return self._settings.openai_realtime_model

    async def create_realtime_session(self, voice: str = "alloy") -> Dict[str, Any]:
        """Create a Realtime session and return its config.

        Week 1 uses this to verify the connection works. Full integration
        with audio loop comes next.
        """
        session = await self._client.realtime.sessions.create(
            model=self._settings.openai_realtime_model,
            voice=voice,
            instructions=self._settings,
            tools=PLANNER_TOOLS,
        )
        return {
            "id": getattr(session, "id", None),
            "model": getattr(session, "model", self._settings.openai_realtime_model),
            "voice": voice,
        }


_manager: Optional[RealtimeSessionManager] = None


def get_realtime_manager() -> RealtimeSessionManager:
    global _manager
    if _manager is None:
        _manager = RealtimeSessionManager()
    return _manager