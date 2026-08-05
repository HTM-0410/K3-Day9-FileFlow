from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from .constants import ALLOWED_LOCAL_MODELS, DEFAULT_MODEL, DEFAULT_OLLAMA_URL


class ModelConfigurationError(RuntimeError):
    pass


class OllamaModelClient:
    """Minimal standard-library client for a local Ollama server."""

    def __init__(self, model: str = DEFAULT_MODEL, mode: str = "required"):
        if model not in ALLOWED_LOCAL_MODELS:
            allowed = ", ".join(sorted(ALLOWED_LOCAL_MODELS))
            raise ModelConfigurationError(
                f"Model '{model}' is not audited as <=10B. Allowed: {allowed}"
            )
        if mode not in {"required", "optional", "off"}:
            raise ModelConfigurationError("LLM mode must be required, optional, or off")
        self.model = model
        self.spec = ALLOWED_LOCAL_MODELS[model]
        self.mode = mode
        self.base_url = os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL).rstrip("/")

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": "ollama-local",
            "model": self.model,
            "parameter_size_billions": self.spec.parameters_billions,
            "llm_mode": self.mode,
            "endpoint": self.base_url,
        }

    def review(self, role: str, case_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.mode == "off":
            return {"status": "skipped", "approved": True, "notes": []}
        system = (
            "You are a read-only verification agent for an e-commerce dispute pipeline. "
            "Review only the supplied structured facts. Never invent IDs, timestamps, "
            "payments, refunds, or delivery events. Return JSON with exactly these keys: "
            '{"approved": boolean, "notes": [string]}. Keep notes short.'
        )
        review_schema = {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "approved": {"type": "boolean"},
                "notes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "maxItems": 4,
                },
            },
            "required": ["approved", "notes"],
        }
        request_body = {
            "model": self.model,
            "stream": False,
            "format": review_schema,
            "think": False,
            "messages": [
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": json.dumps(
                        {"agent_role": role, "case_id": case_id, "facts": payload},
                        ensure_ascii=False,
                    ),
                },
            ],
            "options": {"temperature": 0, "seed": 42, "num_predict": 256},
        }
        try:
            result = self._post("/api/chat", request_body)
            content = result.get("message", {}).get("content", "")
            parsed = json.loads(content)
            if not isinstance(parsed.get("approved"), bool) or not isinstance(
                parsed.get("notes"), list
            ):
                raise ValueError("model response does not match review contract")
            return {"status": "completed", **parsed}
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            if self.mode == "required":
                raise ModelConfigurationError(
                    f"Local model review failed for {self.model}: {exc}"
                ) from exc
            return {
                "status": "unavailable",
                "approved": True,
                "notes": [f"Optional local model unavailable: {type(exc).__name__}"],
            }

    def health(self) -> dict[str, Any]:
        if self.mode == "off":
            return {"status": "off", **self.metadata()}
        try:
            result = self._get("/api/tags")
        except OSError as exc:
            raise ModelConfigurationError(
                f"Cannot reach Ollama at {self.base_url}: {exc}"
            ) from exc
        installed = {item.get("name", "") for item in result.get("models", [])}
        matched = self.model in installed or any(
            name.startswith(f"{self.model}:") for name in installed
        )
        if not matched:
            raise ModelConfigurationError(
                f"Model {self.model} is not installed. Run: ollama pull {self.model}"
            )
        return {"status": "ready", "installed_models": sorted(installed), **self.metadata()}

    def _get(self, path: str) -> dict[str, Any]:
        request = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read().decode("utf-8"))
