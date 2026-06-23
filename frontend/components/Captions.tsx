"use client";

import { useEffect, useRef } from "react";
import { useSessionStore } from "@/lib/store";

export function Captions() {
  const captions = useSessionStore((s) => s.captions);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [captions]);

  return (
    <div className="panel">
      <div className="panel-header flex items-center justify-between">
        <span>Captions</span>
        <span className="text-[10px] text-muted-500 normal-case tracking-normal font-normal">
          {captions.length} messages
        </span>
      </div>
      <div
        ref={scrollRef}
        className="panel-body max-h-48 overflow-y-auto scrollbar-thin space-y-1.5"
      >
        {captions.length === 0 && (
          <div className="text-xs text-muted-500">No captions yet…</div>
        )}
        {captions.map((c, i) => (
          <div key={i} className="text-xs leading-relaxed">
            <span
              className={`font-mono text-[10px] uppercase mr-2 ${
                c.role === "user"
                  ? "text-sky-400"
                  : c.role === "trainer"
                  ? "text-emerald-400"
                  : "text-muted-500"
              }`}
            >
              {c.role}
            </span>
            <span className="text-slate-200">{c.text}</span>
          </div>
        ))}
      </div>
    </div>
  );
}