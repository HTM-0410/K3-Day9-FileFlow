from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ContractError(ValueError):
    """Raised when an input or handoff violates its contract."""


class CaseRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    opened_at: str
    language: str
    message: str
    order_id: str
    policy_version: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "CaseRequest":
        try:
            request = value["customer_request"]
            result = cls(
                case_id=str(value["case_id"]),
                opened_at=str(value["opened_at"]),
                language=str(request["language"]),
                message=str(request["message"]),
                order_id=str(request["claimed_order_id"]),
                policy_version=str(value["policy_version"]),
            )
        except (KeyError, TypeError) as exc:
            raise ContractError(f"Invalid case input: missing {exc}") from exc
        if not result.case_id.startswith("EC_") or not result.order_id:
            raise ContractError("Invalid case_id or claimed_order_id")
        return result


class AgentFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    agent: str
    case_id: str
    facts: dict[str, Any]
    entity_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    model_review: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class PolicyDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    primary_issue: str
    case_status: str
    confidence: float
    cause_code: str
    responsible_parties: list[dict[str, str]]
    recommended_refund_brl: float
    actions: list[str]

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")
