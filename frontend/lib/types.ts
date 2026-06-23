// Shared types matching backend/planner/schemas.py

export type Phase =
  | "diagnose"
  | "explain"
  | "demonstrate"
  | "ask"
  | "user_tries"
  | "correct"
  | "summarize";

export type Mode =
  | "trainer_demonstrates"
  | "user_tries"
  | "trainer_corrects";

export type Kind =
  | "ask_user"
  | "narration_only"
  | "browser_action"
  | "browser_handoff"
  | "feedback"
  | "deliver_artifact"
  | "replan";

export interface Narration {
  goal: string;
  choice: string | null;
  principle: string;
  action: string;
  checkpoint: string;
}

export interface NextActionResponse {
  step_id: string;
  phase: Phase;
  mode: Mode;
  kind: Kind;
  tool?: string | null;
  task?: string | null;
  expected_output?: string | null;
  model?: string | null;
  ask?: string | null;
  speech?: string | null;
  handoff_context?: Record<string, any> | null;
  learner_task?: string | null;
  narration: Narration;
  filler?: string | null;
  filler_principle?: string | null;
  transitions: Array<{ when: string; next_step_id?: string }>;
  next_step_id?: string | null;
}

export interface SessionState {
  session_id: string;
  skill_id: string | null;
  browser_live_url: string | null;
  status: string;
  user_goal: string | null;
}

export type Event =
  | { type: "user_input"; text: string }
  | { type: "assistant_text"; text: string }
  | { type: "tool_call"; name: string; args: any }
  | { type: "tool_result"; name: string; result: any }
  | { type: "browser_event"; summary: string; screenshot_url?: string | null }
  | { type: "task_complete"; output: string; events: any[]; error: string | null }
  | { type: "error"; message: string };