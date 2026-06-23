"use client";

import { useEffect, useState } from "react";
import { useSessionStore } from "@/lib/store";

interface Props {
  skillId: string | null;
  currentStepId: string | null;
}

export function StepChecklist({ skillId, currentStepId }: Props) {
  const [steps, setSteps] = useState<Array<{ id: string; description: string; phase: string; mode: string }>>([]);
  const history = useSessionStore((s) => s.stepHistory);

  useEffect(() => {
    if (!skillId) return;
    fetch(`/api/planner/skills/${skillId}`)
      .then((r) => r.json())
      .then((data) => {
        const list = Object.values(data.steps).map((s: any) => ({
          id: s.id,
          description: s.description,
          phase: s.phase,
          mode: s.mode,
        }));
        setSteps(list);
      })
      .catch(() => {});
  }, [skillId]);

  if (!skillId) return null;

  const visited = new Set(history.map((h) => h.step_id));

  return (
    <div className="panel">
      <div className="panel-header">Workflow</div>
      <div className="panel-body space-y-1 max-h-96 overflow-y-auto scrollbar-thin">
        {steps.map((s) => {
          const isCurrent = s.id === currentStepId;
          const isDone = visited.has(s.id) && !isCurrent;
          return (
            <div
              key={s.id}
              className={`flex items-start gap-2 text-xs px-2 py-1.5 rounded-md transition-colors ${
                isCurrent
                  ? "bg-accent-500/15 text-slate-100 border border-accent-500/30"
                  : isDone
                  ? "text-muted-500"
                  : "text-muted-400"
              }`}
            >
              <span className="mt-0.5 flex-shrink-0 w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-mono">
                {isDone ? "✓" : isCurrent ? "●" : "○"}
              </span>
              <div className="flex-1 min-w-0">
                <div className="font-medium">{s.id}</div>
                {s.description && (
                  <div className="text-[11px] opacity-70 leading-snug mt-0.5">
                    {s.description}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}