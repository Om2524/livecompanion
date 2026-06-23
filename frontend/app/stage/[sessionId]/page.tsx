"use client";

import { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";

import { useSessionStore } from "@/lib/store";
import {
  fetchEvaluate,
  fetchNextAction,
  streamBrowserStep,
  endSession as endSessionApi,
} from "@/lib/api";
import {
  connectRealtime,
  sendUserText,
  type RealtimeConnection,
} from "@/lib/realtime";

import { BrowserFrame } from "@/components/BrowserFrame";
import { Captions } from "@/components/Captions";
import { ControlBar } from "@/components/ControlBar";
import { FillerPill } from "@/components/FillerPill";
import { PromptPanel } from "@/components/PromptPanel";
import { ReasoningStrip } from "@/components/ReasoningStrip";
import { StepChecklist } from "@/components/StepChecklist";

// Voice commands detected in the user transcript
const VOICE_COMMANDS: Record<string, string> = {
  "pause": "pause",
  "stop": "pause",
  "hold on": "pause",
  "wait": "pause",
  "repeat": "repeat",
  "say that again": "repeat",
  "again": "repeat",
  "slower": "slower",
  "slow down": "slower",
  "let me try": "let_me_try",
  "my turn": "let_me_try",
  "show template": "show_template",
  "template": "show_template",
  "skip": "skip",
  "next": "skip",
};

function detectVoiceCommand(text: string): string | null {
  const lower = text.toLowerCase().trim();
  // Look for an exact phrase match first
  for (const [phrase, cmd] of Object.entries(VOICE_COMMANDS)) {
    if (lower === phrase || lower.endsWith(` ${phrase}`) || lower.startsWith(`${phrase} `) || lower.includes(` ${phrase} `)) {
      return cmd;
    }
  }
  return null;
}

export default function StagePage() {
  const params = useParams<{ sessionId: string }>();
  const sessionId = params.sessionId;

  const store = useSessionStore();
  const [hydrated, setHydrated] = useState(false);
  const [realtimeState, setRealtimeState] = useState<
    "idle" | "connecting" | "connected" | "disconnected" | "error"
  >("idle");
  const loopRunningRef = useRef(false);
  const realtimeRef = useRef<RealtimeConnection | null>(null);
  const lastAgentTextRef = useRef<string>("");

  // Hydrate session metadata once
  useEffect(() => {
    if (!sessionId) return;
    (async () => {
      try {
        const res = await fetch(`/api/sessions/${sessionId}`);
        if (!res.ok) throw new Error(`fetch failed ${res.status}`);
        const data = await res.json();
        store.setSession({
          sessionId: data.session_id,
          skillId: data.skill_id,
          browserLiveUrl: data.browser_live_url,
          userGoal: data.user_goal,
        });
        store.pushCaption(
          "system",
          `Session started — goal: ${data.user_goal || "(none)"}`
        );
        setHydrated(true);
      } catch (e: any) {
        store.setError(e.message);
      }
    })();
    return () => {
      endSessionApi(sessionId).catch(() => {});
      realtimeRef.current?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId]);

  // After hydration, try to connect Realtime. This is non-fatal — if it
  // fails (e.g. running locally without a meeting) we fall back to the
  // existing text-only run loop.
  useEffect(() => {
    if (!hydrated || !sessionId) return;
    if (realtimeRef.current) return;

    (async () => {
      setRealtimeState("connecting");
      try {
        const conn = await connectRealtime(sessionId, "alloy", {
          onConnectionStateChange: (s) => {
            if (s === "connected") setRealtimeState("connected");
            else if (s === "disconnected" || s === "failed" || s === "closed")
              setRealtimeState("disconnected");
          },
          onAgentTranscript: (text, isFinal) => {
            if (isFinal) {
              if (text && text !== lastAgentTextRef.current) {
                store.pushCaption("trainer", text);
                lastAgentTextRef.current = text;
              }
            }
          },
          onUserTranscript: (text, isFinal) => {
            if (!isFinal) return;
            const cmd = detectVoiceCommand(text);
            if (cmd) {
              store.pushCaption("user", `[voice: ${cmd}]`);
              if (cmd === "pause") {
                store.setPaused(true);
                store.pushCaption("system", "User paused the session");
              } else if (cmd === "repeat") {
                store.pushCaption(
                  "system",
                  `Repeat requested: ${lastAgentTextRef.current}`
                );
              } else if (cmd === "slower") {
                store.pushCaption("system", "Slower pace requested");
              } else if (cmd === "let_me_try") {
                store.pushCaption(
                  "system",
                  "Hand-off to learner requested"
                );
              } else if (cmd === "show_template") {
                store.pushCaption("system", "Template requested");
              } else if (cmd === "skip") {
                store.pushCaption("system", "Skip requested");
              }
              store.enqueueControl(cmd as any);
            } else if (text) {
              store.setPendingUtterance(text);
              store.pushCaption("user", text);
            }
          },
          onToolCall: async (name, args) => {
            // Route planner tool calls through the backend
            const sid = args.session_id || sessionId;
            if (name === "next_action") {
              const r = await fetch(`/api/sessions/${sid}/next-action`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(args),
              });
              return r.json();
            }
            if (name === "evaluate_result") {
              const r = await fetch(`/api/sessions/${sid}/evaluate`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(args),
              });
              return r.json();
            }
            if (name === "extract_intent") {
              const r = await fetch("/api/planner/extract-intent", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(args),
              });
              return r.json();
            }
            if (name === "replan") {
              const r = await fetch("/api/planner/replan", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(args),
              });
              return r.json();
            }
            if (name === "list_skills") {
              const r = await fetch("/api/planner/skills");
              return r.json();
            }
            return { error: `Unknown tool: ${name}` };
          },
          onError: (err) => {
            store.pushCaption("system", `Realtime error: ${err.message}`);
            setRealtimeState("error");
          },
        });
        realtimeRef.current = conn;
        // Stash data channel reference for the routeToolCall fallback
        (conn as any).__dataChannel = conn.dataChannel;
        store.pushCaption("system", "Voice channel connected (alloy)");
      } catch (e: any) {
        // Non-fatal — fall back to text-only run loop
        store.pushCaption(
          "system",
          `Voice channel unavailable (${e.message}). Using text mode.`
        );
        setRealtimeState("disconnected");
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hydrated]);

  // Watch for pending utterances from the input — drives the run loop
  useEffect(() => {
    if (!hydrated) return;
    if (store.busy) return;
    if (store.paused) return;
    if (store.pendingUtterance) {
      runLoop();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [store.pendingUtterance, store.busy, store.paused, hydrated]);

  // Drive the run loop on first hydration (no utterance needed)
  useEffect(() => {
    if (!hydrated || !sessionId) return;
    runLoop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hydrated]);

  async function runLoop() {
    if (loopRunningRef.current) return;
    loopRunningRef.current = true;
    store.setBusy(true);
    store.setError(null);

    try {
      while (true) {
        if (store.paused) break;

        const pending = store.pendingUtterance;
        if (pending) store.setPendingUtterance("");

        const utterance = pending || undefined;
        const lastResult = store.lastResult || undefined;
        if (lastResult) store.setLastResult(null);

        const action = await fetchNextAction(sessionId, utterance, lastResult);
        store.setAction(action);
        store.recordStep({
          step_id: action.step_id,
          phase: action.phase,
          mode: action.mode,
          kind: action.kind,
        });

        if (action.kind === "ask_user") {
          store.pushCaption("trainer", action.ask || "(no question text)");
          break;
        }

        if (action.kind === "narration_only") {
          store.pushCaption("trainer", action.speech || "(narration)");
          break;
        }

        if (action.kind === "browser_action") {
          store.pushCaption("trainer", action.filler || "Running browser action…");
          store.setToolInProgress(true, action.tool || "browser");
          let browserOutput = "";
          let browserError: string | null = null;
          try {
            const result = await streamBrowserStep(
              sessionId,
              {
                step_id: action.step_id,
                task: action.task || "",
                expected_output: action.expected_output || "",
                tool: action.tool || "generic",
              },
              (evt) => {
                if (evt.summary) {
                  store.pushBrowserEvent({
                    summary: evt.summary,
                    screenshot_url: evt.screenshot_url,
                  });
                }
              }
            );
            browserOutput = result.output;
            browserError = result.error;
          } catch (e: any) {
            browserError = e.message;
            store.pushCaption("system", `Browser step failed: ${e.message}`);
          }
          store.setToolInProgress(false);

          if (browserError) {
            store.pushCaption("system", `Browser error: ${browserError}`);
            store.setLastResult({ error: browserError });
            continue;
          }

          store.pushCaption(
            "system",
            `Browser completed. Output preview: ${browserOutput.slice(0, 200)}${
              browserOutput.length > 200 ? "…" : ""
            }`
          );

          const evalResult = await fetchEvaluate(sessionId, {
            step_id: action.step_id,
            tool: action.tool || "generic",
            task: action.task || "",
            expected_outcome: action.expected_output || "",
            result: { output: browserOutput },
          });
          store.pushCaption(
            "system",
            `Evaluation: ${evalResult.passed ? "passed" : "failed"} — ${evalResult.feedback_for_learner}`
          );
          store.setLastResult({
            browser_output: browserOutput,
            evaluation: evalResult,
          });
          continue;
        }

        if (action.kind === "browser_handoff") {
          store.pushCaption(
            "trainer",
            `${action.filler || "Your turn."} ${action.learner_task || ""}`
          );
          break;
        }

        if (action.kind === "feedback") {
          store.pushCaption("trainer", action.ask || "Feedback");
          break;
        }

        if (action.kind === "deliver_artifact") {
          store.pushCaption("trainer", "Template delivered.");
          break;
        }

        break;
      }
    } catch (e: any) {
      store.setError(e.message || "Loop failed");
      store.pushCaption("system", `Error: ${e.message}`);
    } finally {
      store.setBusy(false);
      loopRunningRef.current = false;
    }
  }

  function sendTextToRealtime() {
    const text = store.pendingUtterance.trim();
    if (!text) return;
    if (realtimeRef.current) {
      sendUserText(realtimeRef.current.dataChannel, text);
      store.setPendingUtterance("");
    }
  }

  const realtimeIndicatorColor =
    realtimeState === "connected"
      ? "bg-emerald-400"
      : realtimeState === "connecting"
      ? "bg-amber-400 animate-pulse"
      : realtimeState === "error"
      ? "bg-rose-400"
      : "bg-muted-500";

  return (
    <div className="h-screen flex flex-col">
      {/* Top bar */}
      <header className="flex items-center justify-between px-6 py-3 border-b border-bg-600 bg-bg-800">
        <div className="flex items-center gap-3">
          <a
            href="/"
            className="text-muted-400 hover:text-slate-100 text-sm transition-colors"
          >
            ← Home
          </a>
          <span className="text-bg-600">/</span>
          <span className="text-sm text-slate-200 font-medium">
            Training session
          </span>
          <span className="font-mono text-xs text-muted-500">
            {sessionId?.slice(0, 8)}
          </span>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="flex items-center gap-1.5" title={`Voice channel: ${realtimeState}`}>
            <span className={`w-1.5 h-1.5 rounded-full ${realtimeIndicatorColor}`} />
            <span className="text-muted-400">
              {realtimeState === "connected" ? "Voice on" : realtimeState}
            </span>
          </span>
          <span className="text-muted-500">
            Skill:{" "}
            <span className="font-mono text-slate-300">
              {store.skillId || "(matching)"}
            </span>
          </span>
          <span className="flex items-center gap-1.5">
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                store.busy ? "bg-amber-400 animate-pulse" : "bg-emerald-400"
              }`}
            />
            <span className="text-muted-400">
              {store.busy ? "Working" : "Listening"}
            </span>
          </span>
        </div>
      </header>

      {/* 3-column stage */}
      <div className="flex-1 grid grid-cols-12 gap-4 p-4 overflow-hidden">
        <aside className="col-span-3 flex flex-col gap-4 overflow-y-auto scrollbar-thin">
          <StepChecklist
            skillId={store.skillId}
            currentStepId={store.currentAction?.step_id || null}
          />
          <ReasoningStrip narration={store.narration} />
          <FillerPill text={store.fillerText} principle={store.fillerPrinciple} />
        </aside>

        <main className="col-span-6 overflow-hidden">
          <BrowserFrame
            liveUrl={store.browserLiveUrl}
            inProgress={store.toolInProgress}
            progressText={store.toolProgressText}
            lastScreenshot={store.lastScreenshot}
          />
        </main>

        <aside className="col-span-3 flex flex-col gap-4 overflow-y-auto scrollbar-thin">
          <PromptPanel
            task={store.currentAction?.task || null}
            expectedOutput={store.currentAction?.expected_output || null}
          />
          <ControlBar onSendVoice={sendTextToRealtime} />
          <Captions />
        </aside>
      </div>

      {store.error && (
        <div className="absolute bottom-4 left-1/2 -translate-x-1/2 bg-rose-500/15 border border-rose-500/30 text-rose-200 px-4 py-2 rounded-lg text-sm">
          {store.error}
        </div>
      )}
    </div>
  );
}