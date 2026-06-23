"""Planner service FastAPI router.

Exposes 6 endpoints:
- POST /planner/extract-intent
- POST /planner/build-workflow
- POST /planner/next-action
- POST /planner/build-prompt
- POST /planner/evaluate
- POST /planner/replan
- GET  /planner/skills (list)
- GET  /planner/skills/{skill_id} (manifest)
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException

from . import (
    action_selector,
    intent_extractor,
    prompt_builder,
    replanner,
    result_evaluator,
    workflow_builder,
)
from .schemas import (
    BuildPromptRequest,
    BuildPromptResponse,
    BuildWorkflowRequest,
    BuildWorkflowResponse,
    EvaluateRequest,
    EvaluateResponse,
    ExtractIntentRequest,
    ExtractIntentResponse,
    NextActionRequest,
    NextActionResponse,
    ReplanRequest,
    ReplanResponse,
)
from .skill_library import get_library


router = APIRouter(prefix="/planner", tags=["planner"])


@router.get("/skills")
async def list_skills() -> Dict[str, Any]:
    library = get_library()
    return {
        "skills": [
            {
                "skill_id": sid,
                "version": library.get_skill(sid).version if library.get_skill(sid) else "0",
                "trigger": library.get_skill(sid).trigger if library.get_skill(sid) else {},
                "step_count": len(library.get_skill(sid).steps) if library.get_skill(sid) else 0,
            }
            for sid in library.list_skills()
        ]
    }


@router.get("/skills/{skill_id}")
async def get_skill(skill_id: str) -> Dict[str, Any]:
    library = get_library()
    manifest = library.get_skill(skill_id)
    if manifest is None:
        raise HTTPException(status_code=404, detail=f"Unknown skill: {skill_id}")
    return manifest.model_dump()


@router.post("/extract-intent")
async def extract_intent(req: ExtractIntentRequest) -> Dict[str, Any]:
    ctx = req.session_context.model_dump() if req.session_context else {}
    return await intent_extractor.extract_intent(req.user_utterance, ctx)


@router.post("/build-workflow")
async def build_workflow(req: BuildWorkflowRequest) -> Dict[str, Any]:
    return await workflow_builder.build_workflow(
        skill_id="",  # determined from goal inside workflow_builder in future
        goal=req.goal,
        context=req.context,
        allowed_tools=req.allowed_tools,
    )


@router.post("/next-action")
async def next_action(req: NextActionRequest) -> Dict[str, Any]:
    return await action_selector.next_action(
        session=req.session.model_dump(),
        learner=req.learner.model_dump() if req.learner else None,
        user_utterance=req.user_utterance,
        last_action_result=req.last_action_result,
    )


@router.post("/build-prompt")
async def build_prompt(req: BuildPromptRequest) -> Dict[str, Any]:
    return await prompt_builder.build_prompt(
        framework=req.framework,
        role=req.role,
        task=req.task,
        context=req.context,
        output_format=req.output_format,
        constraints=req.constraints,
        tool=req.tool,
    )


@router.post("/evaluate")
async def evaluate(req: EvaluateRequest) -> Dict[str, Any]:
    return await result_evaluator.evaluate(
        step_id=req.step_id,
        tool=req.tool,
        task=req.task,
        expected_outcome=req.expected_outcome,
        result=req.result,
        learner_attempt=req.learner_attempt,
    )


@router.post("/replan")
async def replan(req: ReplanRequest) -> Dict[str, Any]:
    return await replanner.replan(
        session=req.session.model_dump(),
        learner=req.learner.model_dump() if req.learner else None,
        trigger=req.trigger,
        context_update=req.context_update,
    )