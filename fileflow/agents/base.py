from __future__ import annotations

from typing import Any

from ..model_client import OllamaModelClient


class BaseAgent:
    role = "base"

    def __init__(self, model: OllamaModelClient):
        self.model = model

    def review(self, case_id: str, facts: dict[str, Any]) -> dict[str, Any]:
        return self.model.review(self.role, case_id, facts)

