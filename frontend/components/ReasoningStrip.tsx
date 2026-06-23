"use client";

import type { Narration } from "@/lib/types";

interface Props {
  narration: Narration | null;
}

export function ReasoningStrip({ narration }: Props) {
  if (!narration) {
    return (
      <div className="panel">
        <div className="panel-header">Visible reasoning</div>
        <div className="panel-body text-sm text-muted-500">
          Waiting for the trainer&apos;s first action…
        </div>
      </div>
    );
  }

  const fields: Array<{ key: keyof Narration; label: string; pill: string; emoji: string }> = [
    { key: "goal", label: "Goal", pill: "pill-goal", emoji: "🎯" },
    { key: "choice", label: "Choice", pill: "pill-choice", emoji: "🔧" },
    { key: "principle", label: "Principle", pill: "pill-principle", emoji: "💡" },
    { key: "action", label: "Action", pill: "pill-action", emoji: "⚡" },
    { key: "checkpoint", label: "Checkpoint", pill: "pill-checkpoint", emoji: "✅" },
  ];

  return (
    <div className="panel">
      <div className="panel-header">Visible reasoning</div>
      <div className="panel-body space-y-2">
        {fields.map(({ key, label, pill, emoji }) => {
          const value = narration[key];
          if (!value && key === "choice") return null;
          if (!value) return null;
          return (
            <div key={key} className="flex items-start gap-3 text-sm">
              <span className={pill}>
                <span className="text-xs">{emoji}</span>
                {label}
              </span>
              <span className="text-slate-200 flex-1">{value}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}