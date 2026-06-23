"""In-memory session store for Week 1.

Real B2B version will use Postgres + Redis. For now, sessions live in
process memory; we accept that restarts wipe state.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class StepRecord:
    step_id: str
    phase: str
    mode: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str = "in_progress"
    events: List[Dict[str, Any]] = field(default_factory=list)
    result: Optional[Dict[str, Any]] = None


@dataclass
class Session:
    session_id: str
    skill_id: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    user_goal: Optional[str] = None
    collected_inputs: Dict[str, Any] = field(default_factory=dict)
    browser_session_id: Optional[str] = None
    browser_live_url: Optional[str] = None
    steps: List[StepRecord] = field(default_factory=list)
    history: List[Dict[str, Any]] = field(default_factory=list)
    status: str = "active"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "skill_id": self.skill_id,
            "created_at": self.created_at.isoformat(),
            "user_goal": self.user_goal,
            "collected_inputs": self.collected_inputs,
            "browser_session_id": self.browser_session_id,
            "browser_live_url": self.browser_live_url,
            "steps": [
                {
                    "step_id": s.step_id,
                    "phase": s.phase,
                    "mode": s.mode,
                    "status": s.status,
                    "started_at": s.started_at.isoformat(),
                    "ended_at": s.ended_at.isoformat() if s.ended_at else None,
                }
                for s in self.steps
            ],
            "status": self.status,
        }


class SessionStore:
    def __init__(self) -> None:
        self._sessions: Dict[str, Session] = {}

    def create(self) -> Session:
        sid = str(uuid.uuid4())
        session = Session(session_id=sid)
        self._sessions[sid] = session
        return session

    def get(self, session_id: str) -> Optional[Session]:
        return self._sessions.get(session_id)

    def update(self, session: Session) -> None:
        self._sessions[session.session_id] = session

    def delete(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def all(self) -> List[Session]:
        return list(self._sessions.values())


_store = SessionStore()


def get_store() -> SessionStore:
    return _store