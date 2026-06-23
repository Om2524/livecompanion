"use client";

import { useState } from "react";
import { useSessionStore, type ControlCommand } from "@/lib/store";

const CONTROLS: Array<{ cmd: ControlCommand; label: string; emoji: string }> = [
  { cmd: "pause", label: "Pause", emoji: "⏸" },
  { cmd: "resume", label: "Resume", emoji: "▶" },
  { cmd: "repeat", label: "Repeat", emoji: "↻" },
  { cmd: "slower", label: "Slower", emoji: "🐢" },
  { cmd: "let_me_try", label: "Let me try", emoji: "✋" },
  { cmd: "show_template", label: "Show template", emoji: "📄" },
  { cmd: "skip", label: "Skip", emoji: "⏭" },
];

interface ControlBarProps {
  onSendVoice?: () => void;
}

export function ControlBar({ onSendVoice }: ControlBarProps = {}) {
  const [text, setText] = useState("");
  const paused = useSessionStore((s) => s.paused);
  const busy = useSessionStore((s) => s.busy);
  const setPaused = useSessionStore((s) => s.setPaused);
  const enqueueControl = useSessionStore((s) => s.enqueueControl);
  const setPendingUtterance = useSessionStore((s) => s.setPendingUtterance);
  const pushCaption = useSessionStore((s) => s.pushCaption);

  function click(cmd: ControlCommand) {
    if (cmd === "pause") {
      setPaused(true);
      pushCaption("system", "User paused the session");
    } else if (cmd === "resume") {
      setPaused(false);
      pushCaption("system", "User resumed the session");
    } else {
      enqueueControl(cmd);
      pushCaption("user", `[control: ${cmd}]`);
    }
  }

  function sendText() {
    const t = text.trim();
    if (!t) return;
    if (onSendVoice) {
      // Voice channel connected — push directly to Realtime
      onSendVoice();
    } else {
      setPendingUtterance(t);
      pushCaption("user", t);
    }
    setText("");
  }

  return (
    <div className="panel">
      <div className="panel-header flex items-center justify-between">
        <span>Your turn</span>
        {paused && (
          <span className="text-amber-300 normal-case tracking-normal text-xs font-medium">
            ⏸ Paused
          </span>
        )}
      </div>
      <div className="panel-body space-y-3">
        <div className="flex flex-wrap gap-2">
          {CONTROLS.map((c) => (
            <button
              key={c.cmd}
              onClick={() => click(c.cmd)}
              disabled={busy && c.cmd !== "pause" && c.cmd !== "resume"}
              className="btn-ghost text-xs px-2.5 py-1.5 flex items-center gap-1.5"
            >
              <span>{c.emoji}</span>
              {c.label}
            </button>
          ))}
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") sendText();
            }}
            placeholder="Type a response or question…"
            className="flex-1 bg-bg-900 border border-bg-600 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-accent-500 transition-colors"
          />
          <button
            onClick={sendText}
            disabled={!text.trim()}
            className="btn-primary"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}