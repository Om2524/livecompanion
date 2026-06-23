"""Live end-to-end smoke test against real OpenAI + BrowserUse APIs.

Run with:
    cd backend && source venv/bin/activate
    python tests/test_live.py

This test exercises:
1. OpenAI /extract-intent
2. OpenAI /next-action (twice: ask, then browser_action)
3. BrowserUse session create + run_task
4. OpenAI /evaluate

If any step fails, the error is printed and we exit with code 1.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))


async def main() -> int:
    print("=" * 60)
    print("LIVE END-TO-END TEST")
    print("=" * 60)

    # 1. extract-intent
    print("\n[1/5] /planner/extract-intent (real OpenAI)")
    from planner import intent_extractor

    intent = await intent_extractor.extract_intent(
        "I need to make a pitch deck for our Series A. We're a B2B SaaS doing $2M ARR.",
        {},
    )
    print(f"  stated_goal: {intent.get('stated_goal')}")
    print(f"  matched_skill: {intent.get('matched_skill_id')}")
    print(f"  missing_inputs: {intent.get('missing_inputs')}")
    assert intent.get("matched_skill_id") == "pitch_deck_investor", (
        f"Expected pitch_deck_investor, got {intent.get('matched_skill_id')}"
    )

    # 2. next-action (initial: should be ask_user)
    print("\n[2/5] /planner/next-action (initial: ask_user)")
    from planner import action_selector

    session_state = {
        "session_id": "live-test",
        "skill_id": "pitch_deck_investor",
        "current_step_id": "diagnose_audience",
        "collected_inputs": {},
        "history": [],
    }
    action1 = await action_selector.next_action(
        session=session_state,
        learner=None,
        user_utterance="I need a pitch deck",
        last_action_result=None,
    )
    print(f"  step_id: {action1['step_id']}")
    print(f"  kind: {action1['kind']}")
    print(f"  ask: {action1.get('ask')}")
    assert action1["kind"] == "ask_user", f"Expected ask_user, got {action1['kind']}"

    # 3. next-action (after user answers: should be narration_only or browser_action)
    print("\n[3/5] /planner/next-action (after answer: explain)")
    action2 = await action_selector.next_action(
        session=session_state,
        learner=None,
        user_utterance="Series A funds, $15M round, we have early traction",
        last_action_result={
            "user_input": "Series A funds, $15M round",
            "audience": "Series A VCs",
            "stage": "Series A",
        },
    )
    print(f"  step_id: {action2['step_id']}")
    print(f"  kind: {action2['kind']}")
    print(f"  phase: {action2['phase']}")
    assert action2["kind"] in ("narration_only", "browser_action", "ask_user"), (
        f"Unexpected kind: {action2['kind']}"
    )

    # 4. BrowserUse: create session + run a real task
    print("\n[4/5] BrowserUse: create session + run small task")
    from browser_use import get_worker

    worker = get_worker()
    print("  Creating browser session...")
    bs = await worker.create_session()
    print(f"  live_url: {bs.live_url[:80]}...")
    print(f"  session_id: {bs.session_id}")

    small_task = """Your task: Verify the BrowserUse connection.

Steps:
1. Navigate to https://example.com
2. Wait for the page to load
3. Return the page title as plain text

If anything fails, STOP and report the error code (CAPTCHA_DETECTED, LOGIN_REQUIRED, SITE_UNAVAILABLE, FORMAT_MISMATCH). Otherwise return just the page title."""

    print("  Running task (this may take 30-90s)...")
    result = await worker.run_task(bs.session_id, small_task)
    print(f"  output: {result.output[:200]}")
    print(f"  events count: {len(result.events)}")
    print(f"  error: {result.error}")
    print(f"  cost: ${result.llm_cost_usd}")
    assert not result.error, f"BrowserUse task failed: {result.error}"
    assert "example" in result.output.lower() or "domain" in result.output.lower(), (
        f"Expected example.com title, got: {result.output}"
    )

    # 5. evaluate
    print("\n[5/5] /planner/evaluate (real OpenAI)")
    from planner import result_evaluator

    eval_result = await result_evaluator.evaluate(
        step_id="verify_connection",
        tool="generic",
        task=small_task,
        expected_outcome="page title text",
        result={"output": result.output},
    )
    print(f"  passed: {eval_result['passed']}")
    print(f"  feedback: {eval_result.get('feedback_for_learner')}")
    assert eval_result["passed"], f"Evaluation should pass: {eval_result}"

    # Cleanup
    print("\n[cleanup] stopping browser session")
    await worker.stop_session(bs.session_id)

    print("\n" + "=" * 60)
    print("ALL LIVE TESTS PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))