"""In-memory cache for planner outputs.

Common workflows (e.g. "create investor pitch deck for a SaaS startup") get
cached so we don't re-call the strong model for every session.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Optional


class PlannerCache:
    def __init__(self) -> None:
        self._workflows: Dict[str, Dict[str, Any]] = {}
        self._prompts: Dict[str, str] = {}
        self._evaluations: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _key(parts: Dict[str, Any]) -> str:
        canonical = json.dumps(parts, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()

    def get_workflow(self, skill_id: str, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        key = self._key({"skill_id": skill_id, "context": context})
        return self._workflows.get(key)

    def set_workflow(
        self, skill_id: str, context: Dict[str, Any], workflow: Dict[str, Any]
    ) -> None:
        key = self._key({"skill_id": skill_id, "context": context})
        self._workflows[key] = workflow

    def get_prompt(self, fingerprint: str) -> Optional[str]:
        return self._prompts.get(fingerprint)

    def set_prompt(self, fingerprint: str, prompt: str) -> None:
        self._prompts[fingerprint] = prompt

    def get_evaluation(self, fingerprint: str) -> Optional[Dict[str, Any]]:
        return self._evaluations.get(fingerprint)

    def set_evaluation(self, fingerprint: str, evaluation: Dict[str, Any]) -> None:
        self._evaluations[fingerprint] = evaluation


_cache = PlannerCache()


def get_cache() -> PlannerCache:
    return _cache