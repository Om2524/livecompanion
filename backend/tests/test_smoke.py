"""Smoke tests for the planner service. Mocks OpenAI to avoid API calls."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app import app  # noqa: E402


client = TestClient(app)


def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["service"] == "live-companion-backend"


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_list_skills():
    r = client.get("/planner/skills")
    assert r.status_code == 200
    skills = r.json()["skills"]
    skill_ids = {s["skill_id"] for s in skills}
    assert "pitch_deck_investor" in skill_ids
    assert "market_research_v1" in skill_ids


def test_get_skill():
    r = client.get("/planner/skills/pitch_deck_investor")
    assert r.status_code == 200
    data = r.json()
    assert data["skill_id"] == "pitch_deck_investor"
    assert "diagnose_audience" in data["steps"]
    assert "deliver_template" in data["steps"]


def test_get_unknown_skill():
    r = client.get("/planner/skills/does_not_exist")
    assert r.status_code == 404


def test_realtime_config():
    r = client.get("/realtime/config")
    assert r.status_code == 200
    cfg = r.json()
    assert cfg["model"] == "gpt-realtime-2"
    tool_names = {t["name"] for t in cfg["tools"]}
    assert "next_action" in tool_names
    assert "evaluate_result" in tool_names
    assert "extract_intent" in tool_names
    assert "replan" in tool_names


@pytest.mark.asyncio
async def test_extract_intent_with_mock():
    from planner import intent_extractor

    fake_response = {
        "stated_goal": "make a pitch deck",
        "likely_actual_goal": "raise funding",
        "ambiguities": ["audience"],
        "missing_inputs": ["stage", "company"],
        "matched_skill_id": "pitch_deck_investor",
    }

    with patch.object(
        intent_extractor, "call_fast_json", new=AsyncMock(return_value=fake_response)
    ):
        result = await intent_extractor.extract_intent(
            "make me a pitch deck", {}
        )
    assert result["matched_skill_id"] == "pitch_deck_investor"
    assert "stage" in result["missing_inputs"]


@pytest.mark.asyncio
async def test_next_action_with_mock():
    from planner import action_selector

    fake_response = {
        "step_id": "diagnose_audience",
        "phase": "diagnose",
        "mode": "trainer_demonstrates",
        "kind": "ask_user",
        "ask": "Who is this deck for?",
        "narration": {
            "goal": "Know the audience before we touch slides",
            "choice": None,
            "principle": "Audience determines everything downstream",
            "action": "Asking the user who the deck is for",
            "checkpoint": "We expect an audience answer before proceeding",
        },
        "filler": None,
        "filler_principle": None,
        "transitions": [{"when": "user_answers", "next_step_id": "explain_mental_model"}],
    }

    with patch.object(
        action_selector, "call_fast_json", new=AsyncMock(return_value=fake_response)
    ):
        result = await action_selector.next_action(
            session={"session_id": "test", "skill_id": "pitch_deck_investor"},
            learner=None,
            user_utterance="I want a pitch deck",
            last_action_result=None,
        )
    assert result["kind"] == "ask_user"
    assert "deck" in result["ask"].lower()
    assert "principle" in result["narration"]


def test_skill_library_loads_templates():
    from planner.skill_library import get_library

    library = get_library()
    pd = library.get_skill("pitch_deck_investor")
    assert pd is not None
    templates = library.get_prompt_template("pitch_deck_investor", "narrative_arc")
    assert templates is not None
    assert "{{" in templates or "{company_description" in templates or "BEGIN PROMPT" in templates


def test_session_create_and_get():
    r = client.post("/sessions", json={"user_goal": "make me a pitch deck"})
    assert r.status_code == 200
    data = r.json()
    sid = data["session_id"]
    assert data["status"] == "active"

    r2 = client.get(f"/sessions/{sid}")
    assert r2.status_code == 200
    assert r2.json()["session_id"] == sid


def test_session_not_found():
    r = client.get("/sessions/nonexistent-id")
    assert r.status_code == 404


def test_session_end():
    r = client.post("/sessions", json={"user_goal": "test"})
    sid = r.json()["session_id"]
    r2 = client.post(f"/sessions/{sid}/end")
    assert r2.status_code == 200
    assert r2.json()["status"] == "ended"