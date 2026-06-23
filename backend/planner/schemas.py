"""Pydantic models for the planner service.

These are the contracts between the Realtime agent, the BrowserUse worker,
and the human-facing frontend. They encode the full shape of one decision
in a training session.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


# ---------- Shared types ----------


StepMode = Literal["trainer_demonstrates", "user_tries", "trainer_corrects"]
Phase = Literal[
    "diagnose",
    "explain",
    "demonstrate",
    "ask",
    "user_tries",
    "correct",
    "summarize",
]
ToolName = Literal[
    "chatgpt",
    "claude",
    "gemini",
    "perplexity",
    "google_search",
    "youtube",
    "google_slides",
    "google_docs",
    "canva",
    "generic",
]


class Narration(BaseModel):
    """The 5-field visible reasoning shown on the Trainer Stage."""

    goal: str = Field(..., description="What we're trying to achieve")
    choice: Optional[str] = Field(
        None, description="Why this tool/action over alternatives"
    )
    principle: str = Field(..., description="What the learner should remember")
    action: str = Field(..., description="What the trainer is doing on screen")
    checkpoint: str = Field(..., description="What good output should look like")


class SessionState(BaseModel):
    """Snapshot of the running training session."""

    session_id: str
    skill_id: Optional[str] = None
    current_step_id: Optional[str] = None
    collected_inputs: Dict[str, Any] = Field(default_factory=dict)
    history: List[Dict[str, Any]] = Field(default_factory=list)


class LearnerContext(BaseModel):
    """Persistent learner profile fed into planner calls."""

    level: Literal["beginner", "intermediate", "advanced"] = "beginner"
    prior_sessions: int = 0
    strengths: List[str] = Field(default_factory=list)
    recurring_mistakes: List[str] = Field(default_factory=list)


# ---------- /extract-intent ----------


class ExtractIntentRequest(BaseModel):
    user_utterance: str
    session_context: Optional[LearnerContext] = None


class ExtractIntentResponse(BaseModel):
    stated_goal: str
    likely_actual_goal: str
    ambiguities: List[str]
    missing_inputs: List[str]
    matched_skill_id: Optional[str] = None


# ---------- /build-workflow ----------


class BuildWorkflowRequest(BaseModel):
    goal: str
    context: Dict[str, Any] = Field(default_factory=dict)
    allowed_tools: List[ToolName] = Field(default_factory=list)
    learner: Optional[LearnerContext] = None


class WorkflowStep(BaseModel):
    id: str
    phase: Phase
    mode: StepMode
    kind: Literal[
        "ask_user",
        "narration_only",
        "browser_action",
        "browser_handoff",
        "feedback",
        "deliver_artifact",
        "replan",
    ]
    description: Optional[str] = None


class BuildWorkflowResponse(BaseModel):
    skill_id: str
    skill_version: str
    entry_step: str
    steps: Dict[str, WorkflowStep]


# ---------- /next-action ----------


class NextActionRequest(BaseModel):
    session: SessionState
    learner: Optional[LearnerContext] = None
    user_utterance: Optional[str] = None
    last_action_result: Optional[Dict[str, Any]] = None


class NextActionResponse(BaseModel):
    step_id: str
    phase: Phase
    mode: StepMode
    kind: str

    # For browser_action
    tool: Optional[ToolName] = None
    task: Optional[str] = None
    expected_output: Optional[str] = None
    model: Optional[str] = None

    # For ask_user
    ask: Optional[str] = None

    # For narration_only
    speech: Optional[str] = None

    # For browser_handoff
    handoff_context: Optional[Dict[str, Any]] = None
    learner_task: Optional[str] = None

    # Universal: visible reasoning
    narration: Narration
    filler: Optional[str] = None
    filler_principle: Optional[str] = None

    # Lifecycle
    transitions: List[Dict[str, Any]] = Field(default_factory=list)
    next_step_id: Optional[str] = None  # planner's recommendation; runtime may override


# ---------- /build-prompt ----------


class BuildPromptRequest(BaseModel):
    framework: Literal["RTCO", "RISEN", "CO-STAR", "custom"] = "RTCO"
    role: str
    task: str
    context: Dict[str, Any] = Field(default_factory=dict)
    output_format: str
    constraints: List[str] = Field(default_factory=list)
    tool: ToolName = "chatgpt"
    tool_specific_guidance: Optional[str] = None


class BuildPromptResponse(BaseModel):
    framework: str
    drafted_prompt: str
    principle_being_taught: str
    common_mistake_to_avoid: str


# ---------- /evaluate ----------


class EvaluateRequest(BaseModel):
    step_id: str
    tool: ToolName
    task: str
    expected_outcome: str
    result: Dict[str, Any]
    learner_attempt: bool = False


class EvaluateResponse(BaseModel):
    passed: bool
    failure_mode: Optional[str] = None
    feedback_for_learner: str
    next_step: Optional[str] = None
    refined_action: Optional[NextActionResponse] = None


# ---------- /replan ----------


class ReplanRequest(BaseModel):
    session: SessionState
    learner: Optional[LearnerContext] = None
    trigger: Literal[
        "tool_error",
        "result_quality_low",
        "user_correction",
        "user_question",
        "tool_blocked",
        "tool_hallucination",
        "user_silent",
    ]
    context_update: Dict[str, Any] = Field(default_factory=dict)


class ReplanResponse(BaseModel):
    action: NextActionResponse
    explanation: str


# ---------- /build-workflow helpers (skill loading) ----------


class SkillManifest(BaseModel):
    """Loaded from skills/<skill_id>/workflow.json."""

    skill_id: str
    version: str
    trigger: Dict[str, Any]
    entry_step: str
    steps: Dict[str, WorkflowStep]
    prompts_dir: Optional[str] = None
    failure_modes: Optional[Dict[str, Any]] = None