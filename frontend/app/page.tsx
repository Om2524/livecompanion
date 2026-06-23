"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

const PRESETS = [
  "I need to make a pitch deck for our Series A. We're a B2B SaaS doing $2M ARR, growing 15% MoM, and we're raising $15M.",
  "Help me understand the competitive landscape for AI note-takers in sales — tools like Gong, Chorus, Otter. We're considering entering this space.",
  "I want to learn how to use ChatGPT better for market research.",
  "Teach me how to build a 12-slide investor deck from scratch.",
];

export default function HomePage() {
  const router = useRouter();
  const [goal, setGoal] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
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
            Describe a workflow. I&apos;ll join, demonstrate it live in a browser,
            and teach you the thinking behind every action.
          </p>
        </div>

        <div className="panel">
          <div className="panel-body space-y-4">
            <textarea
              className="w-full bg-bg-900 border border-bg-600 rounded-lg p-4 text-sm resize-none focus:outline-none focus:border-accent-500 transition-colors"
              rows={4}
              placeholder="e.g. Help me make a pitch deck for our Series A..."
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              disabled={busy}
            />

            <div>
              <div className="text-xs text-muted-500 mb-2 font-medium uppercase tracking-wider">
                Or try a preset
              </div>
              <div className="flex flex-wrap gap-2">
                {PRESETS.map((p) => (
                  <button
                    key={p}
                    onClick={() => setGoal(p)}
                    disabled={busy}
                    className="text-xs text-left px-3 py-2 rounded-lg bg-bg-700 hover:bg-bg-600 border border-bg-600 text-muted-400 hover:text-slate-100 transition-colors disabled:opacity-40"
                  >
                    {p.length > 80 ? p.slice(0, 80) + "…" : p}
                  </button>
                ))}
              </div>
            </div>

            {error && (
              <div className="text-sm text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg px-3 py-2">
                {error}
              </div>
            )}

            <button
              onClick={start}
              disabled={busy || !goal.trim()}
              className="btn-primary w-full"
            >
              {busy ? "Starting session…" : "Start training →"}
            </button>
          </div>
        </div>

        <p className="text-center text-xs text-muted-500 mt-6">
          Backend: <span className="font-mono">127.0.0.1:8000</span> · Audio:{" "}
          <span className="font-mono">local mic (Week 1)</span> · Meeting:{" "}
          <span className="font-mono">disabled (Week 2)</span>
        </p>
      </div>
    </main>
  );
}