"use client";

import { create } from "zustand";
import type { Event, NextActionResponse, Narration } from "./types";

export type ControlCommand =
  | "pause"
  | "resume"
  | "repeat"
  | "slower"
  | "let_me_try"
  | "show_template"
  | "skip";

interface SessionStore {
  // Session
  sessionId: string | null;
  browserLiveUrl: string | null;
  skillId: string | null;
  userGoal: string | null;

  // Current action
  currentAction: NextActionResponse | null;
  lastResult: any | null;

  // Visible reasoning
  narration: Narration | null;
  fillerText: string | null;
  fillerPrinciple: string | null;

  // Browser state
  toolInProgress: boolean;
  toolProgressText: string | null;
  lastScreenshot: string | null;
  browserEvents: Array<{ summary: string; screenshot_url?: string | null }>;

  // Captions
  captions: Array<{ role: "user" | "trainer" | "system"; text: string; ts: number }>;

  // Controls
  paused: boolean;
  pendingUtterance: string;
  controlQueue: ControlCommand[];

  // Status
  busy: boolean;
  error: string | null;

  // Step history
  stepHistory: Array<{ step_id: string; phase: string; mode: string; kind: string; ts: number }>;

  // Actions
  setSession: (data: Partial<SessionStore>) => void;
  setAction: (action: NextActionResponse) => void;
  setFiller: (text: string | null, principle: string | null) => void;
  setNarration: (n: Narration | null) => void;
  setToolInProgress: (b: boolean, text?: string | null) => void;
  pushBrowserEvent: (e: { summary: string; screenshot_url?: string | null }) => void;
  pushCaption: (role: "user" | "trainer" | "system", text: string) => void;
  setBusy: (b: boolean) => void;
  setError: (e: string | null) => void;
  setLastResult: (r: any) => void;
  setLastScreenshot: (url: string | null) => void;
  setPaused: (p: boolean) => void;
  setPendingUtterance: (t: string) => void;
  enqueueControl: (c: ControlCommand) => void;
  consumeControl: () => ControlCommand | undefined;
  recordStep: (s: { step_id: string; phase: string; mode: string; kind: string }) => void;
}

export const useSessionStore = create<SessionStore>((set, get) => ({
  sessionId: null,
  browserLiveUrl: null,
  skillId: null,
  userGoal: null,
  currentAction: null,
  lastResult: null,
  narration: null,
  fillerText: null,
  fillerPrinciple: null,
  toolInProgress: false,
  toolProgressText: null,
  lastScreenshot: null,
  browserEvents: [],
  captions: [],
  paused: false,
  pendingUtterance: "",
  controlQueue: [],
  busy: false,
  error: null,
  stepHistory: [],

  setSession: (data) => set((s) => ({ ...s, ...data })),
  setAction: (action) =>
    set({
      currentAction: action,
      narration: action.narration,
      fillerText: action.filler || null,
      fillerPrinciple: action.filler_principle || null,
    }),
  setFiller: (text, principle) => set({ fillerText: text, fillerPrinciple: principle }),
  setNarration: (n) => set({ narration: n }),
  setToolInProgress: (b, text = null) =>
    set({ toolInProgress: b, toolProgressText: text }),
  pushBrowserEvent: (e) =>
    set((s) => ({
      browserEvents: [...s.browserEvents.slice(-20), e],
      lastScreenshot: e.screenshot_url || s.lastScreenshot,
    })),
  pushCaption: (role, text) =>
    set((s) => ({
      captions: [
        ...s.captions.slice(-50),
        { role, text, ts: Date.now() },
      ],
    })),
  setBusy: (b) => set({ busy: b }),
  setError: (e) => set({ error: e }),
  setLastResult: (r) => set({ lastResult: r }),
  setLastScreenshot: (url) => set({ lastScreenshot: url }),
  setPaused: (p) => set({ paused: p }),
  setPendingUtterance: (t) => set({ pendingUtterance: t }),
  enqueueControl: (c) =>
    set((s) => ({ controlQueue: [...s.controlQueue, c] })),
  consumeControl: () => {
    const q = get().controlQueue;
    if (q.length === 0) return undefined;
    const [head, ...rest] = q;
    set({ controlQueue: rest });
    return head;
  },
  recordStep: (s) =>
    set((st) => ({
      stepHistory: [
        ...st.stepHistory.slice(-50),
        { ...s, ts: Date.now() },
      ],
    })),
}));