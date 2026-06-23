"use client";

interface Props {
  task: string | null;
  expectedOutput: string | null;
}

export function PromptPanel({ task, expectedOutput }: Props) {
  if (!task) return null;

  // Try to extract the typed prompt from the ===BEGIN PROMPT=== marker
  let promptText = task;
  const beginMatch = task.match(/===BEGIN PROMPT===\s*([\s\S]*?)\s*===END PROMPT===/);
  if (beginMatch) {
    promptText = beginMatch[1].trim();
  }

  return (
    <div className="panel">
      <div className="panel-header">Prompt being built</div>
      <div className="panel-body space-y-3">
        <pre className="text-xs font-mono text-slate-200 whitespace-pre-wrap break-words bg-bg-900 border border-bg-600 rounded-lg p-3 max-h-64 overflow-y-auto scrollbar-thin leading-relaxed">
          {promptText}
        </pre>
        {expectedOutput && (
          <div>
            <div className="text-[10px] uppercase tracking-wider text-muted-500 font-semibold mb-1">
              Expected output
            </div>
            <div className="text-xs text-muted-400">{expectedOutput}</div>
          </div>
        )}
      </div>
    </div>
  );
}