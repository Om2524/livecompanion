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

import { BrowserFrame } from "@/components/BrowserFrame";
import { Captions } from "@/components/Captions";
import { ControlBar } from "@/components/ControlBar";
import { FillerPill } from "@/components/FillerPill";
import { PromptPanel } from "@/components/PromptPanel";
import { ReasoningStrip } from "@/components/ReasoningStrip";
import { StepChecklist } from "@/components/StepChecklist";

export default function StagePage() {
  const params = useParams<{ sessionId: string }>();
  const sessionId = params.sessionId;

  const store = useSessionStore();
  const [hydrated, setHydrated] = useState(false);
  const loopRunningRef = useRef(false);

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
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId]);

  // The run loop: kicks off the first action after hydration, then continues
  // whenever the user provides input or a tool completes
  useEffect(() => {
    if (!hydrated || !sessionId) return;
    runLoop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hydrated]);

  // Watch for pending utterances from the input
  useEffect(() => {
    if (!hydrated) return;
    if (store.busy) return;
    if (store.paused) return;
    if (store.pendingUtterance) {
      runLoop();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [store.pendingUtterance, store.busy, store.paused, hydrated]);

  async function runLoop() {
    if (loopRunningRef.current) return;
    loopRunningRef.current = true;
    store.setBusy(true);
    store.setError(null);

    try {
      while (true) {
        if (store.paused) break;

        // If there's a pending utterance OR no current action, fetch next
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
          break; // wait for user input
        }

        if (action.kind === "narration_only") {
          store.pushCaption("trainer", action.speech || "(narration)");
          break; // simple narration: wait for next tick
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
          continue; // loop back for next action
        }

        if (action.kind === "browser_handoff") {
          store.pushCaption(
            "trainer",
            `${action.filler || "Your turn."} ${action.learner_task || ""}`
          );
          break; // wait for user
        }

        if (action.kind === "feedback") {
          store.pushCaption("trainer", action.ask || "Feedback");
          break;
        }

        if (action.kind === "deliver_artifact") {
          store.pushCaption("trainer", "Template delivered.");
          break;
        }

        // Unknown kind — break to avoid infinite loop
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
        {/* Left: workflow + reasoning */}
        <aside className="col-span-3 flex flex-col gap-4 overflow-y-auto scrollbar-thin">
          <StepChecklist
            skillId={store.skillId}
            currentStepId={store.currentAction?.step_id || null}
          />
          <ReasoningStrip narration={store.narration} />
          <FillerPill text={store.fillerText} principle={store.fillerPrinciple} />
        </aside>

        {/* Center: browser */}
        <main className="col-span-6 overflow-hidden">
          <BrowserFrame
            liveUrl={store.browserLiveUrl}
            inProgress={store.toolInProgress}
            progressText={store.toolProgressText}
            lastScreenshot={store.lastScreenshot}
          />
        </main>

        {/* Right: prompt panel + controls + captions */}
        <aside className="col-span-3 flex flex-col gap-4 overflow-y-auto scrollbar-thin">
          <PromptPanel
            task={store.currentAction?.task || null}
            expectedOutput={store.currentAction?.expected_output || null}
          />
          <ControlBar />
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