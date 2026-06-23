# Live Companion

A Live AI Upskilling Trainer that joins Google Meet / Zoom meetings, speaks naturally, demonstrates real workflows live in a browser, and teaches visible reasoning.

## Architecture

5 layers:

1. **Meeting Media Layer** — Recall.ai bot joins Meet/Zoom, streams the Trainer Stage as its camera feed, bridges audio through a LiveKit room.
2. **Realtime Voice Trainer** — OpenAI Realtime (`gpt-realtime-2`) handles turn-taking, narration, and conversation.
3. **Training Orchestrator** — A Planner Service (FastAPI) with 6 endpoints that decompose goals, select tools, construct prompts, evaluate results, and replan on failure.
4. **BrowserUse Worker** — Thin wrapper around BrowserUse Cloud that hands it natural-language tasks per planner decision.
5. **Visual Stage** — Next.js page streamed by Recall.ai: browser iframe, prompt panel, step checklist, 5-field reasoning strip, captions, filler pill, control bar.

## Week 1 scope

Local prototype, no meeting integration:

- Backend: planner service, BrowserUse worker, Realtime session manager, hand-authored skills
- Frontend: Trainer Stage with all 7 components
- Audio: local mic/speakers (Recall.ai bridge is Week 2)
- 2 skills: `pitch_deck_investor`, `market_research_v1`

## Setup

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys
uvicorn app:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## API keys required

- `OPENAI_API_KEY` — Realtime + standard API
- `BROWSER_USE_API_KEY` — starts with `bu_`
- `RECALL_API_KEY` — for Week 2

## Project structure

```
backend/
  app.py                    # FastAPI entry
  config.py                 # Settings via pydantic-settings
  planner/
    service.py              # 6 endpoints
    schemas.py              # Pydantic models
    workflow_builder.py
    action_selector.py
    result_evaluator.py
    prompt_builder.py
    replanner.py
    intent_extractor.py
    models.py               # OpenAI client wrappers
    cache.py
  skills/
    pitch_deck_investor/
    market_research_v1/
  realtime/
    session_manager.py
    tool_definitions.py
    audio_loop.py
  browser_use/
    worker.py
  session/
    store.py
    models.py

frontend/
  app/
    stage/[sessionId]/page.tsx
  components/
    StageFrame.tsx
    BrowserFrame.tsx
    PromptPanel.tsx
    StepChecklist.tsx
    ReasoningStrip.tsx
    Captions.tsx
    FillerPill.tsx
    ControlBar.tsx
  lib/
    websocket.ts
    types.ts
```

## Models

- **Realtime**: `gpt-realtime-2`
- **Planner (workflow/replan)**: `gpt-4.1`
- **Planner (inline)**: `gpt-4.1-mini`
- **BrowserUse Agent**: `gpt-5.4-mini`