from __future__ import annotations

from dataclasses import dataclass


POLICY_VERSION = "EC_POLICY_V1"
DEFAULT_MODEL = "qwen3:8b"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"


@dataclass(frozen=True)
class ModelSpec:
    name: str
    parameters_billions: float
    context_window: int
    note: str


# The model name is intentionally declared in source code as required by the lab.
# Aliases outside this allow-list are rejected because their parameter count cannot
# be audited reliably.
ALLOWED_LOCAL_MODELS: dict[str, ModelSpec] = {
    "qwen3:8b": ModelSpec("qwen3:8b", 8.19, 40960, "Recommended; strong structured output."),
    "llama3.1:8b": ModelSpec("llama3.1:8b", 8.0, 131072, "Stable general-purpose option."),
    "mistral:7b": ModelSpec("mistral:7b", 7.25, 32768, "Fast and resource friendly."),
    "gemma3:4b": ModelSpec("gemma3:4b", 4.3, 131072, "Good choice for lower-memory machines."),
    "phi4-mini:3.8b": ModelSpec("phi4-mini:3.8b", 3.84, 131072, "Smallest supported option."),
}

ISSUE_RULES = {
    "canceled_order_paid": {
        "cause": "ORDER_CANCELED_AFTER_PAYMENT",
        "action": "issue_full_refund",
        "party_type": "platform",
        "party_id": "OLIST_PLATFORM",
    },
    "unavailable_order_paid": {
        "cause": "ORDER_UNAVAILABLE_AFTER_PAYMENT",
        "action": "issue_full_refund",
        "party_type": "platform",
        "party_id": "OLIST_PLATFORM",
    },
    "late_delivery_seller": {
        "cause": "SELLER_HANDOFF_AFTER_LIMIT",
        "action": "refund_freight",
        "party_type": "seller",
    },
    "late_delivery_logistics": {
        "cause": "CARRIER_DELIVERED_AFTER_ESTIMATE",
        "action": "refund_freight",
        "party_type": "logistics_provider",
        "party_id": "LOGISTICS_PROVIDER",
    },
    "valid_split_payment": {
        "cause": "MULTIPLE_PAYMENTS_RECONCILED",
        "action": "explain_valid_split_payment",
    },
    "unsupported_late_claim": {
        "cause": "DELIVERY_WITHIN_ESTIMATE",
        "action": "reject_late_refund",
    },
}
