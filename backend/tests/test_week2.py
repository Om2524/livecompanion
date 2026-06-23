"""End-to-end test of Week 2 flows:

1. Create a session (no meeting)
2. Verify SDP endpoint exists and validates input
3. Verify /sessions/start-with-meeting validates meeting URL
4. Verify /sessions/webhook/recall accepts bot events
5. Verify Recall.ai create_bot succeeds against the real API
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx

BACKEND = "http://127.0.0.1:8000"
FRONTEND = "http://127.0.0.1:3001"


def main() -> int:
    print("=" * 70)
    print("WEEK 2 END-TO-END TEST")
    print("=" * 70)

    client = httpx.Client(timeout=60.0)

    # 1. Verify Recall.ai API works directly (real API)
    print("\n[1] Recall.ai: create_bot against real API (ap-northeast-1)")
    from recall import get_client, RecallError

    async def test_recall():
        rc = get_client()
        try:
            bot = await rc.create_bot(
                meeting_url="https://meet.google.com/abc-defg-hij",
                bot_name="Live Companion Week 2 Test",
                webpage_url="https://example.com",
                metadata={"test": "week2_smoke"},
            )
            print(f"  OK: bot_id={bot.bot_id} status={bot.status}")
            # Note: stop_bot may fail if the bot already tried to join the
            # fake meeting URL — Recall.ai returns 405 in that case. That's
            # expected for our test; not a failure.
            try:
                await rc.stop_bot(bot.bot_id)
            except RecallError as e:
                print(f"  stop_bot skipped: {str(e)[:80]}")
            return True
        except RecallError as e:
            print(f"  FAIL: {e}")
            return False
        finally:
            await rc.aclose()

    import asyncio
    recall_ok = asyncio.run(test_recall())
    assert recall_ok, "Recall.ai API smoke failed"

    # 2. /realtime/sdp validates input
    print("\n[2] /realtime/sdp rejects invalid SDP")
    r = client.post(
        f"{BACKEND}/realtime/sdp",
        json={"sdp": "not-a-valid-sdp", "session_id": "test", "voice": "alloy"},
    )
    print(f"  status: {r.status_code}")
    assert r.status_code == 502, f"Expected 502 from OpenAI rejection, got {r.status_code}"
    body = r.json()
    print(f"  detail: {body['detail'][:120]}...")

    # 3. /realtime/config exposes tools
    print("\n[3] /realtime/config exposes Realtime tools")
    r = client.get(f"{BACKEND}/realtime/config")
    cfg = r.json()
    tool_names = {t["name"] for t in cfg["tools"]}
    print(f"  model: {cfg['model']}")
    print(f"  voice: {cfg['voice']}")
    print(f"  tools: {tool_names}")
    assert tool_names == {"extract_intent", "next_action", "evaluate_result", "replan", "list_skills"}

    # 4. /sessions/start-with-meeting validates meeting URL
    print("\n[4] /sessions/start-with-meeting rejects bad URL")
    r = client.post(
        f"{BACKEND}/sessions/start-with-meeting",
        json={
            "meeting_url": "https://example.com/not-a-meeting",
            "user_goal": "test",
        },
    )
    print(f"  status: {r.status_code}")
    assert r.status_code == 400

    # 5. /sessions/start-with-meeting needs PUBLIC_TRAINER_STAGE_URL
    print("\n[5] /sessions/start-with-meeting rejects when PUBLIC_TRAINER_STAGE_URL not set")
    r = client.post(
        f"{BACKEND}/sessions/start-with-meeting",
        json={
            "meeting_url": "https://meet.google.com/abc-defg-hij",
            "user_goal": "test",
        },
    )
    print(f"  status: {r.status_code}")
    assert r.status_code == 503
    body = r.json()
    print(f"  detail: {body['detail'][:120]}...")

    # 6. /sessions/webhook/recall accepts bot events
    print("\n[6] /sessions/webhook/recall accepts bot status events")
    r = client.post(
        f"{BACKEND}/sessions/webhook/recall",
        json={
            "event": "bot.call_ended",
            "data": {
                "bot": {"id": "test-bot-id"},
                "created_at": "2026-06-23T12:00:00Z",
                "sub_code": None,
            },
        },
    )
    print(f"  status: {r.status_code}")
    print(f"  body: {r.json()}")
    assert r.status_code == 200

    # 7. Stage page reachable via frontend
    print("\n[7] Stage page reachable via frontend rewrite")
    r = client.post(
        f"{FRONTEND}/api/sessions",
        json={"user_goal": "Week 2 smoke test"},
    )
    r.raise_for_status()
    data = r.json()
    print(f"  session_id: {data['session_id']}")
    sid = data["session_id"]
    r = client.get(f"{FRONTEND}/stage/{sid}")
    print(f"  stage page HTTP: {r.status_code}, size: {len(r.text)} bytes")

    # 8. End the session
    print("\n[8] End session")
    r = client.post(f"{BACKEND}/sessions/{sid}/end")
    print(f"  status: {r.status_code}")
    print(f"  body: {r.json()}")

    print("\n" + "=" * 70)
    print("WEEK 2 END-TO-END TEST PASSED")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.exit(main())