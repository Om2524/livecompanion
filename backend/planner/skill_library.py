"""Skill library loader.

Loads hand-authored skills from backend/skills/<skill_id>/workflow.json,
with optional prompt templates and failure modes.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schemas import SkillManifest, WorkflowStep


SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"


class SkillLibrary:
    def __init__(self) -> None:
        self._skills: Dict[str, SkillManifest] = {}
        self._prompt_templates: Dict[str, Dict[str, str]] = {}
        self._failure_modes: Dict[str, Dict[str, Any]] = {}
        self._reload()

    def _reload(self) -> None:
        if not SKILLS_DIR.exists():
            return
        for skill_dir in SKILLS_DIR.iterdir():
            if not skill_dir.is_dir():
                continue
            wf_path = skill_dir / "workflow.json"
            if not wf_path.exists():
                continue
            with wf_path.open("r", encoding="utf-8") as f:
                raw = json.load(f)
            steps_raw: Dict[str, Any] = raw.get("steps", {})
            steps = {sid: WorkflowStep(**s) for sid, s in steps_raw.items()}
            manifest = SkillManifest(
                skill_id=raw["skill_id"],
                version=raw.get("version", "0.1.0"),
                trigger=raw.get("trigger", {}),
                entry_step=raw["entry_step"],
                steps=steps,
                prompts_dir=str(skill_dir / "prompts"),
                failure_modes=raw.get("failure_modes"),
            )
            self._skills[manifest.skill_id] = manifest

            prompts_dir = skill_dir / "prompts"
            if prompts_dir.exists():
                templates: Dict[str, str] = {}
                for p in prompts_dir.iterdir():
                    if p.is_file() and p.suffix == ".txt":
                        templates[p.stem] = p.read_text(encoding="utf-8")
                self._prompt_templates[manifest.skill_id] = templates

            fm_path = skill_dir / "failure_modes.json"
            if fm_path.exists():
                with fm_path.open("r", encoding="utf-8") as f:
                    self._failure_modes[manifest.skill_id] = json.load(f)

    def list_skills(self) -> List[str]:
        return list(self._skills.keys())

    def get_skill(self, skill_id: str) -> Optional[SkillManifest]:
        return self._skills.get(skill_id)

    def match_skill(self, user_intent: str) -> Optional[str]:
        """Return best matching skill_id for the user intent, or None."""
        intent = user_intent.lower()
        best: Optional[str] = None
        best_score = 0
        for sid, manifest in self._skills.items():
            keywords = manifest.trigger.get("user_intent_matches", [])
            for kw in keywords:
                if kw.lower() in intent:
                    if len(kw) > best_score:
                        best_score = len(kw)
                        best = sid
        return best

    def get_prompt_template(self, skill_id: str, template_name: str) -> Optional[str]:
        return self._prompt_templates.get(skill_id, {}).get(template_name)

    def get_failure_modes(self, skill_id: str) -> Dict[str, Any]:
        return self._failure_modes.get(skill_id, {})


_library = SkillLibrary()


def get_library() -> SkillLibrary:
    return _library