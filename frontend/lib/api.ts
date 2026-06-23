"use client";

const API_BASE =
  typeof window !== "undefined" && window.location.port === "3000"
    ? "/api"
    : "http://127.0.0.1:8000";

export async function fetchNextAction(
  sessionId: string,
  userUtterance?: string,
  lastResult?: any
) {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}/next-action`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_utterance: userUtterance,
      last_action_result: lastResult,
    }),
  });
  if (!res.ok) throw new Error(`next-action failed: ${res.status}`);
  return res.json();
}

export async function fetchEvaluate(
  sessionId: string,
  payload: {
    step_id: string;
    tool: string;
    task: string;
    expected_outcome: string;
    result: any;
    learner_attempt?: boolean;
  }
) {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`evaluate failed: ${res.status}`);
  return res.json();
}

export async function streamBrowserStep(
  sessionId: string,
  payload: { step_id: string; task: string; expected_output: string; tool: string },
  onEvent: (e: any) => void
): Promise<{ output: string; error: string | null; events: any[] }> {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}/browser-step`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`browser-step failed: ${res.status}`);
  const reader = res.body?.getReader();
  if (!reader) return { output: "", error: "no reader", events: [] };
  const decoder = new TextDecoder();
  const events: any[] = [];
  let output = "";
  let error: string | null = null;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    const chunk = decoder.decode(value);
    for (const line of chunk.split("\n")) {
      if (!line.trim()) continue;
      try {
        const evt = JSON.parse(line);
        events.push(evt);
        onEvent(evt);
        if (evt.type === "task_complete") {
          output = evt.output || "";
          error = evt.error || null;
        }
      } catch {
        // skip malformed lines
      }
    }
  }
  return { output, error, events };
}

export async function endSession(sessionId: string) {
  await fetch(`${API_BASE}/sessions/${sessionId}/end`, { method: "POST" });
}