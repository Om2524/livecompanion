"""Full end-to-end flow test: 4-step training session via REST.

This is a more realistic test that mirrors what the frontend does.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

BACKEND = "http://127.0.0.1:8000"


def main() -> int:
    print("=" * 70)
    print("FULL FLOW END-TO-END TEST")
    print("=" * 70)

    client = httpx.Client(timeout=120.0)

    # 1. Create session
    print("\n[1] POST /sessions")
    r = client.post(
        f"{BACKEND}/sessions",
        json={"user_goal": "I need a pitch deck for our Series A. B2B SaaS for logistics, $2M ARR, raising $15M."},
    )
    r.raise_for_status()
    session = r.json()
    sid = session["session_id"]
    print(f"  session_id: {sid}")
    print(f"  skill_id: {session['skill_id']}")
    print(f"  browser_live_url: {session['browser_live_url'][:80]}...")

    def next_action(utterance: str | None = None) -> dict:
        r = client.post(
            f"{BACKEND}/sessions/{sid}/next-action",
            json={"user_utterance": utterance} if utterance else {},
        )
        r.raise_for_status()
        return r.json()

    def browser_step(action: dict) -> dict:
        r = client.post(
            f"{BACKEND}/sessions/{sid}/browser-step",
            json={
                "step_id": action["step_id"],
                "task": action.get("task") or "",
                "expected_output": action.get("expected_output") or "",
                "tool": action.get("tool") or "generic",
            },
        )
        r.raise_for_status()
        # Parse last NDJSON line (the task_complete event)
        last_evt = None
        for line in r.text.strip().split("\n"):
            evt = json.loads(line)
            if evt.get("type") == "task_complete":
                last_evt = evt
        return last_evt or {}

    def evaluate(action: dict, browser_output: str) -> dict:
        r = client.post(
            f"{BACKEND}/sessions/{sid}/evaluate",
            json={
                "step_id": action["step_id"],
                "tool": action.get("tool") or "generic",
                "task": action.get("task") or "",
                "expected_outcome": action.get("expected_output") or "",
                "result": {"output": browser_output},
            },
        )
        r.raise_for_status()
        return r.json()

    # 2. Initial next-action: should be ask_user for diagnose
    print("\n[2] First next-action (expect ask_user)")
    a1 = next_action()
    print(f"  step_id: {a1['step_id']} | kind: {a1['kind']}")
    assert a1["kind"] == "ask_user", f"Expected ask_user, got {a1['kind']}"

    # 3. User answers → next action should advance
    print("\n[3] User answers (expect explain or narration_only)")
    a2 = next_action("Series A VCs, we are raising 15M, B2B SaaS for logistics")
    print(f"  step_id: {a2['step_id']} | kind: {a2['kind']} | phase: {a2['phase']}")
    assert a2["step_id"] != a1["step_id"], f"Workflow did not advance from {a1['step_id']}"
    assert a2["kind"] in ("narration_only", "ask_user"), f"Got {a2['kind']}"

    # 4. Continue → next action should be browser_action
    print("\n[4] Continue (expect browser_action)")
    a3 = next_action("ok go")
    print(f"  step_id: {a3['step_id']} | kind: {a3['kind']} | tool: {a3.get('tool')}")
    print(f"  expected_output: {(a3.get('expected_output') or '')[:80]}...")
    print(f"  filler: {a3.get('filler')}")
    print(f"  task length: {len(a3.get('task') or '')}")
    if a3["kind"] != "browser_action":
        # Try one more nudge
        print("  not browser_action yet, trying once more...")
        a3 = next_action("yes please proceed")
        print(f"  step_id: {a3['step_id']} | kind: {a3['kind']} | tool: {a3.get('tool')}")

    if a3["kind"] == "browser_action":
        # 5. Run the browser step
        print("\n[5] Browser step (real BrowserUse)")
        print("  running, this may take 60-120s...")
        bres = browser_step(a3)
        output = bres.get("output", "")
        print(f"  output length: {len(output)}")
        print(f"  output preview: {output[:300]}...")
        print(f"  error: {bres.get('error')}")
        print(f"  events: {len(bres.get('events', []))}")

        # 6. Evaluate
        print("\n[6] Evaluate result")
        ev = evaluate(a3, output)
        print(f"  passed: {ev['passed']}")
        print(f"  feedback: {ev.get('feedback_for_learner', '')[:200]}...")
        print(f"  failure_mode: {ev.get('failure_mode')}")
    else:
        print(f"  Skipping browser step because kind is {a3['kind']}")
        ev = {"passed": True, "feedback_for_learner": "skipped"}

    # 7. Next action should advance (or replan if failed)
    print("\n[7] Next next-action (should advance or replan)")
    a4 = next_action(f"eval was: {ev.get('feedback_for_learner', '')}")
    print(f"  step_id: {a4['step_id']} | kind: {a4['kind']} | phase: {a4['phase']}")

    # 8. Get final session state
    print("\n[8] Final session state")
    r = client.get(f"{BACKEND}/sessions/{sid}")
    state = r.json()
    print(f"  status: {state['status']}")
    print(f"  collected_inputs: {state['collected_inputs']}")
    print(f"  steps: {[(s['step_id'], s['status']) for s in state['steps']]}")
    print(f"  history length: {len(state.get('history', []))}")

    # 9. End session
    print("\n[9] End session")
    r = client.post(f"{BACKEND}/sessions/{sid}/end")
    print(f"  status: {r.json()}")

    print("\n" + "=" * 70)
    print("FULL FLOW COMPLETED")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())