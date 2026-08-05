from __future__ import annotations

from .base import BaseAgent
from ..constants import ISSUE_RULES, POLICY_VERSION
from ..contracts import AgentFinding, CaseRequest, ContractError, PolicyDecision
from ..utils import money_float


class PolicyAgent(BaseAgent):
    role = "policy_adjudicator"

    def run(
        self,
        case: CaseRequest,
        order: AgentFinding,
        delivery: AgentFinding,
        payment: AgentFinding,
    ) -> tuple[PolicyDecision, AgentFinding]:
        if case.policy_version != POLICY_VERSION:
            raise ContractError(
                f"Unsupported policy {case.policy_version}; expected {POLICY_VERSION}"
            )
        status = order.facts["order_status"]
        payment_total = payment.facts["payment_total_brl"]
        delivered_late = delivery.facts["delivered_after_estimate"]
        reconciled = payment.facts["reconciled_within_0_10_brl"]

        # EC_POLICY_V1 priority order is intentionally explicit.
        if status == "canceled" and payment_total > 0:
            issue = "canceled_order_paid"
        elif status == "unavailable" and payment_total > 0:
            issue = "unavailable_order_paid"
        elif delivered_late is True and delivery.facts["late_seller_ids"]:
            issue = "late_delivery_seller"
        elif (
            delivered_late is True
            and delivery.facts["carrier_handoff_known"]
            and not delivery.facts["late_seller_ids"]
        ):
            issue = "late_delivery_logistics"
        elif payment.facts["payment_row_count"] >= 2 and reconciled:
            issue = "valid_split_payment"
        elif delivered_late is False and reconciled:
            issue = "unsupported_late_claim"
        else:
            raise ContractError(
                f"Case {case.case_id} does not match any EC_POLICY_V1 rule"
            )

        rule = ISSUE_RULES[issue]
        responsible: list[dict[str, str]] = []
        if issue == "late_delivery_seller":
            responsible = [
                {"party_type": "seller", "party_id": seller_id}
                for seller_id in delivery.facts["late_seller_ids"][:3]
            ]
        elif "party_type" in rule:
            responsible = [
                {
                    "party_type": str(rule["party_type"]),
                    "party_id": str(rule["party_id"]),
                }
            ]

        if issue in {"canceled_order_paid", "unavailable_order_paid"}:
            refund = payment_total
        elif issue in {"late_delivery_seller", "late_delivery_logistics"}:
            refund = order.facts["freight_total_brl"]
        else:
            refund = 0.0
        decision = PolicyDecision(
            primary_issue=issue,
            case_status="action_required" if refund > 0 else "no_action",
            confidence=0.99,
            cause_code=str(rule["cause"]),
            responsible_parties=responsible,
            recommended_refund_brl=money_float(refund),
            actions=[str(rule["action"])],
        )
        review_payload = {
            "policy_version": case.policy_version,
            "decision": decision.to_dict(),
            "source_facts": {
                "order_status": status,
                "payment_total_brl": payment_total,
                "payment_row_count": payment.facts["payment_row_count"],
                "payment_reconciled": reconciled,
                "delivered_after_estimate": delivered_late,
                "late_seller_ids": delivery.facts["late_seller_ids"],
            },
        }
        finding = AgentFinding(
            agent=self.role,
            case_id=case.case_id,
            facts=decision.to_dict(),
            entity_ids=[party["party_id"] for party in responsible],
            evidence_ids=[f"policy:{decision.cause_code}"],
            model_review=self.review(case.case_id, review_payload),
        )
        return decision, finding

