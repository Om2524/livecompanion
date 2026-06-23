"use client";

interface Props {
  text: string | null;
  principle: string | null;
}

export function FillerPill({ text, principle }: Props) {
  if (!text) return null;

  return (
    <div className="panel animate-fade-in">
      <div className="panel-body">
        <div className="flex items-start gap-3">
          <div className="flex-shrink-0 mt-0.5">
            <div className="flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
              <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" style={{ animationDelay: "0.2s" }} />
              <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" style={{ animationDelay: "0.4s" }} />
            </div>
          </div>
          <div className="flex-1 text-sm text-slate-200">{text}</div>
        </div>
        {principle && (
          <div className="mt-2 pt-2 border-t border-bg-600 text-xs text-muted-400">
            <span className="font-mono text-violet-300">PRINCIPLE</span> · {principle}
          </div>
        )}
      </div>
    </div>
  );
}