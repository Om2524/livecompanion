"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

const PRESETS = [
  {
    label: "Pitch deck (Series A)",
    goal:
      "I need to make a pitch deck for our Series A. We're a B2B SaaS for logistics, doing $2M ARR, growing 15% MoM, and we're raising $15M.",
  },
  {
    label: "Market research (AI note-takers)",
    goal:
      "Help me understand the competitive landscape for AI note-takers in sales — tools like Gong, Chorus, Otter. We're considering entering this space.",
  },
  {
    label: "Better ChatGPT prompting",
    goal: "I want to learn how to use ChatGPT better for market research.",
  },
  {
    label: "Build an investor deck",
    goal: "Teach me how to build a 12-slide investor deck from scratch.",
  },
];

export default function HomePage() {
  const router = useRouter();
  const [goal, setGoal] = useState("");
  const [meetingUrl, setMeetingUrl] = useState("");
  const [level, setLevel] = useState("beginner");
  const [duration, setDuration] = useState(30);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function startLocal() {
    if (!goal.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_goal: goal }),
      });
      if (!res.ok) throw new Error(`Backend returned ${res.status}`);
      const data = await res.json();
      router.push(`/stage/${data.session_id}`);
    } catch (e: any) {
      setError(e.message || "Failed to start session");
      setBusy(false);
    }
  }

  async function startInMeeting() {
    if (!goal.trim() || !meetingUrl.trim()) {
      setError("Need both a goal and a meeting URL");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/sessions/start-with-meeting", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          meeting_url: meetingUrl,
          user_goal: goal,
          level,
          duration_minutes: duration,
        }),
      });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(`Backend returned ${res.status}: ${text}`);
      }
      const data = await res.json();
      router.push(`/stage/${data.session_id}`);
    } catch (e: any) {
      setError(e.message || "Failed to start meeting session");
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-2xl">
        <div className="text-center mb-10">
          <div className="inline-flex items-center gap-2 mb-4">
            <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse-slow" />
            <span className="text-xs font-mono text-emerald-300 uppercase tracking-widest">
              Live AI Trainer
            </span>
          </div>
          <h1 className="text-4xl font-bold tracking-tight">
            What do you want to learn?
          </h1>
          <p className="mt-3 text-muted-400">
            Describe a workflow. I&apos;ll join your meeting, demonstrate it live
            in a browser, and teach the thinking behind every action.
          </p>
        </div>

        <div className="panel">
          <div className="panel-body space-y-4">
            <div>
              <label className="block text-xs font-medium text-muted-400 uppercase tracking-wider mb-2">
                Learning goal
              </label>
              <textarea
                className="w-full bg-bg-900 border border-bg-600 rounded-lg p-4 text-sm resize-none focus:outline-none focus:border-accent-500 transition-colors"
                rows={3}
                placeholder="e.g. Help me make a pitch deck for our Series A..."
                value={goal}
                onChange={(e) => setGoal(e.target.value)}
                disabled={busy}
              />
            </div>

            <div>
              <div className="text-xs text-muted-500 mb-2 font-medium uppercase tracking-wider">
                Or try a preset
              </div>
              <div className="flex flex-wrap gap-2">
                {PRESETS.map((p) => (
                  <button
                    key={p.label}
                    onClick={() => setGoal(p.goal)}
                    disabled={busy}
                    className="text-xs text-left px-3 py-2 rounded-lg bg-bg-700 hover:bg-bg-600 border border-bg-600 text-muted-400 hover:text-slate-100 transition-colors disabled:opacity-40"
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>

            <details className="border border-bg-600 rounded-lg overflow-hidden">
              <summary className="px-4 py-3 cursor-pointer text-sm font-medium text-slate-200 hover:bg-bg-700 transition-colors">
                📅 Run inside a live Google Meet / Zoom meeting
              </summary>
              <div className="px-4 py-4 space-y-3 bg-bg-900 border-t border-bg-600">
                <div>
                  <label className="block text-xs font-medium text-muted-400 uppercase tracking-wider mb-1">
                    Meeting URL
                  </label>
                  <input
                    type="text"
                    className="w-full bg-bg-700 border border-bg-600 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-accent-500 transition-colors"
                    placeholder="https://meet.google.com/abc-defg-hij"
                    value={meetingUrl}
                    onChange={(e) => setMeetingUrl(e.target.value)}
                    disabled={busy}
                  />
                  <p className="mt-1 text-[11px] text-muted-500">
                    The bot joins as a guest, streams the Trainer Stage, and
                    speaks using the alloy voice.
                  </p>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-muted-400 uppercase tracking-wider mb-1">
                      Level
                    </label>
                    <select
                      value={level}
                      onChange={(e) => setLevel(e.target.value)}
                      disabled={busy}
                      className="w-full bg-bg-700 border border-bg-600 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-accent-500 transition-colors"
                    >
                      <option value="beginner">Beginner</option>
                      <option value="intermediate">Intermediate</option>
                      <option value="advanced">Advanced</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-muted-400 uppercase tracking-wider mb-1">
                      Duration (min)
                    </label>
                    <input
                      type="number"
                      min={5}
                      max={120}
                      value={duration}
                      onChange={(e) => setDuration(parseInt(e.target.value) || 30)}
                      disabled={busy}
                      className="w-full bg-bg-700 border border-bg-600 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-accent-500 transition-colors"
                    />
                  </div>
                </div>
              </div>
            </details>

            {error && (
              <div className="text-sm text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg px-3 py-2 whitespace-pre-wrap">
                {error}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3 pt-2">
              <button
                onClick={startLocal}
                disabled={busy || !goal.trim()}
                className="btn-ghost border border-bg-600"
              >
                Start local →
              </button>
              <button
                onClick={startInMeeting}
                disabled={busy || !goal.trim() || !meetingUrl.trim()}
                className="btn-primary"
              >
                {busy ? "Starting…" : "Join meeting →"}
              </button>
            </div>
          </div>
        </div>

        <p className="text-center text-xs text-muted-500 mt-6">
          Backend: <span className="font-mono">127.0.0.1:8000</span> · Voice:{" "}
          <span className="font-mono">alloy</span> · Meeting:{" "}
          <span className="font-mono">Recall.ai (ap-northeast-1)</span>
        </p>
      </div>
    </main>
  );
}