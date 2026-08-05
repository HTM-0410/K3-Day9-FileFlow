from __future__ import annotations

from decimal import Decimal
from typing import Any

from .base import BaseAgent
from ..constants import ISSUE_RULES
from ..contracts import AgentFinding, CaseRequest, ContractError
from ..repository import OlistRepository
from ..utils import money, unique_limited


class VerifierAgent(BaseAgent):
    role = "final_schema_and_evidence_verifier"

    def __init__(self, repository: OlistRepository, model):
        super().__init__(model)
        self.repository = repository

    def run(self, case: CaseRequest, output: dict[str, Any]) -> AgentFinding:
        errors: list[str] = []
        self._validate_structure(case, output, errors)
        self._validate_entities(case, output, errors)
        self._validate_financials(case, output, errors)
        self._validate_evidence(case, output, errors)
        self._validate_resolution(output, errors)
        if errors:
            raise ContractError(
                f"Verifier rejected {case.case_id}: " + "; ".join(errors)
            )
        facts = {
            "verified": True,
            "checks": [
                "schema",
                "entity_references",
                "evidence_references",
                "financial_totals",
                "policy_resolution",
                "collection_limits",
            ],
        }
        return AgentFinding(
            agent=self.role,
            case_id=case.case_id,
            facts=facts,
            model_review=None,
        )

    @staticmethod
    def _validate_structure(
        case: CaseRequest, output: dict[str, Any], errors: list[str]
    ) -> None:
        required = {
            "case_id",
            "assessment",
            "affected_entities",
            "root_cause_analysis",
            "evidence_ids",
            "financial_resolution",
            "resolution_actions",
        }
        if set(output) != required:
            errors.append("top-level schema mismatch")
        if output.get("case_id") != case.case_id:
            errors.append("case_id mismatch")
        assessment = output.get("assessment", {})
        if assessment.get("primary_issue") not in ISSUE_RULES:
            errors.append("unknown primary_issue")
        if assessment.get("case_status") not in {"action_required", "no_action"}:
            errors.append("invalid case_status")
        confidence = assessment.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            errors.append("confidence outside [0,1]")
        entities = output.get("affected_entities", {})
        for name in ("order_ids", "item_ids", "seller_ids", "payment_ids"):
            if not isinstance(entities.get(name), list) or len(entities.get(name, [])) > 5:
                errors.append(f"invalid {name} collection")
        roots = output.get("root_cause_analysis", {})
        if len(roots.get("ranked_causes", [])) > 3:
            errors.append("too many ranked causes")
        if len(roots.get("responsible_parties", [])) > 3:
            errors.append("too many responsible parties")
        if len(output.get("evidence_ids", [])) > 10:
            errors.append("too many evidence IDs")
        if len(output.get("resolution_actions", [])) > 5:
            errors.append("too many actions")

    def _validate_entities(
        self, case: CaseRequest, output: dict[str, Any], errors: list[str]
    ) -> None:
        entities = output["affected_entities"]
        items = self.repository.order_items(case.order_id)
        payments = self.repository.order_payments(case.order_id)
        expected_items = unique_limited(
            f"{case.order_id}:{row['order_item_id']}" for row in items
        )
        expected_sellers = unique_limited(row["seller_id"] for row in items)
        expected_payments = unique_limited(
            f"{case.order_id}:{row['payment_sequential']}" for row in payments
        )
        if entities["order_ids"] != [case.order_id]:
            errors.append("affected order_ids mismatch")
        if entities["item_ids"] != expected_items:
            errors.append("affected item_ids mismatch")
        if entities["seller_ids"] != expected_sellers:
            errors.append("affected seller_ids mismatch")
        if entities["payment_ids"] != expected_payments:
            errors.append("affected payment_ids mismatch")

    def _validate_financials(
        self, case: CaseRequest, output: dict[str, Any], errors: list[str]
    ) -> None:
        items = self.repository.order_items(case.order_id)
        payments = self.repository.order_payments(case.order_id)
        item_total = sum((money(row["price"]) for row in items), Decimal("0.00"))
        freight_total = sum(
            (money(row["freight_value"]) for row in items), Decimal("0.00")
        )
        payment_total = sum(
            (money(row["payment_value"]) for row in payments), Decimal("0.00")
        )
        actual = output["financial_resolution"]
        expected = {
            "currency": "BRL",
            "item_total_brl": float(money(item_total)),
            "freight_total_brl": float(money(freight_total)),
            "payment_total_brl": float(money(payment_total)),
        }
        for key, value in expected.items():
            if actual.get(key) != value:
                errors.append(f"financial field {key} mismatch")
        issue = output["assessment"]["primary_issue"]
        if issue in {"canceled_order_paid", "unavailable_order_paid"}:
            refund = expected["payment_total_brl"]
        elif issue in {"late_delivery_seller", "late_delivery_logistics"}:
            refund = expected["freight_total_brl"]
        else:
            refund = 0.0
        if actual.get("recommended_refund_brl") != refund:
            errors.append("recommended refund mismatch")
        status = "action_required" if refund > 0 else "no_action"
        if output["assessment"]["case_status"] != status:
            errors.append("case_status/refund mismatch")

    def _validate_evidence(
        self, case: CaseRequest, output: dict[str, Any], errors: list[str]
    ) -> None:
        valid = {f"order:{case.order_id}"}
        for row in self.repository.order_items(case.order_id):
            valid.add(f"item:{case.order_id}:{row['order_item_id']}")
            valid.add(f"seller:{row['seller_id']}")
        for row in self.repository.order_payments(case.order_id):
            valid.add(f"payment:{case.order_id}:{row['payment_sequential']}")
        cause = output["root_cause_analysis"]["ranked_causes"][0]["cause_code"]
        valid.add(f"policy:{cause}")
        for evidence_id in output["evidence_ids"]:
            if evidence_id not in valid:
                errors.append(f"invalid evidence {evidence_id}")

    @staticmethod
    def _validate_resolution(output: dict[str, Any], errors: list[str]) -> None:
        issue = output["assessment"]["primary_issue"]
        rule = ISSUE_RULES[issue]
        roots = output["root_cause_analysis"]
        if roots["ranked_causes"] != [{"cause_code": rule["cause"], "rank": 1}]:
            errors.append("root cause mismatch")
        if output["resolution_actions"] != [rule["action"]]:
            errors.append("resolution action mismatch")
        parties = roots["responsible_parties"]
        if issue in {"valid_split_payment", "unsupported_late_claim"} and parties:
            errors.append("unexpected responsible party")
        elif issue == "late_delivery_seller":
            if not parties or any(p.get("party_type") != "seller" for p in parties):
                errors.append("seller responsibility mismatch")
        elif "party_type" in rule:
            expected = [{"party_type": rule["party_type"], "party_id": rule["party_id"]}]
            if parties != expected:
                errors.append("responsible party mismatch")
