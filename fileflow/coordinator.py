from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .agents import (
    DeliveryAgent,
    OrderSellerAgent,
    PaymentAgent,
    PolicyAgent,
    VerifierAgent,
)
from .contracts import AgentFinding, CaseRequest
from .model_client import OllamaModelClient
from .repository import OlistRepository
from .tracing import TraceLogger
from .utils import unique_limited


class Coordinator:
    role = "coordinator"

    def __init__(
        self,
        repository: OlistRepository,
        model: OllamaModelClient,
        trace: TraceLogger,
    ):
        self.repository = repository
        self.model = model
        self.trace = trace
        self.order_agent = OrderSellerAgent(repository, model)
        self.delivery_agent = DeliveryAgent(repository, model)
        self.payment_agent = PaymentAgent(repository, model)
        self.policy_agent = PolicyAgent(model)
        self.verifier_agent = VerifierAgent(repository, model)

    def resolve(self, case: CaseRequest) -> dict[str, Any]:
        self.trace.emit(
            "case_started",
            case.case_id,
            "input_gateway",
            self.role,
            {"claimed_order_id": case.order_id, "policy_version": case.policy_version},
        )
        self.trace.emit(
            "investigation_fanout",
            case.case_id,
            self.role,
            "domain_agents",
            {
                "agents": [
                    self.order_agent.role,
                    self.delivery_agent.role,
                    self.payment_agent.role,
                ],
                "execution": "parallel",
            },
        )
        # The three agents only read immutable repository indexes and therefore
        # can execute independently. Results are collected in a stable order so
        # trace and output remain reproducible.
        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="fileflow") as pool:
            order_future = pool.submit(self.order_agent.run, case)
            delivery_future = pool.submit(self.delivery_agent.run, case)
            payment_future = pool.submit(self.payment_agent.run, case)
            order = order_future.result()
            delivery = delivery_future.result()
            payment = payment_future.result()
        self._handoff(order, self.role)
        self._handoff(delivery, self.role)
        self._handoff(payment, self.role)

        self.trace.emit(
            "handoff",
            case.case_id,
            self.role,
            self.policy_agent.role,
            {
                "finding_agents": [order.agent, delivery.agent, payment.agent],
                "contract": "AgentFinding[]",
            },
        )
        decision, policy_finding = self.policy_agent.run(case, order, delivery, payment)
        self._handoff(policy_finding, self.role)
        output = self._assemble(case, order, delivery, payment, decision.to_dict())

        self.trace.emit(
            "handoff",
            case.case_id,
            self.role,
            self.verifier_agent.role,
            {"candidate_output": output},
        )
        verification = self.verifier_agent.run(case, output)
        self._handoff(verification, self.role)
        self.trace.emit(
            "case_verified",
            case.case_id,
            self.role,
            "output_gateway",
            {
                "primary_issue": output["assessment"]["primary_issue"],
                "recommended_refund_brl": output["financial_resolution"][
                    "recommended_refund_brl"
                ],
            },
        )
        return output

    def _handoff(self, finding: AgentFinding, recipient: str) -> None:
        self.trace.emit(
            "handoff",
            finding.case_id,
            finding.agent,
            recipient,
            finding.to_dict(),
        )

    def _assemble(
        self,
        case: CaseRequest,
        order: AgentFinding,
        delivery: AgentFinding,
        payment: AgentFinding,
        decision: dict[str, Any],
    ) -> dict[str, Any]:
        item_ids = unique_limited(
            f"{case.order_id}:{row['order_item_id']}"
            for row in order.facts["items"]
        )
        seller_ids = unique_limited(order.facts["seller_ids"])
        payment_ids = unique_limited(
            f"{case.order_id}:{row['payment_sequential']}"
            for row in payment.facts["payment_rows"]
        )
        issue = decision["primary_issue"]
        cause = decision["cause_code"]
        evidence = self._evidence(
            case.order_id,
            issue,
            cause,
            item_ids,
            seller_ids,
            payment_ids,
            delivery,
        )
        return {
            "case_id": case.case_id,
            "assessment": {
                "primary_issue": issue,
                "case_status": decision["case_status"],
                "confidence": decision["confidence"],
            },
            "affected_entities": {
                "order_ids": [case.order_id],
                "item_ids": item_ids,
                "seller_ids": seller_ids,
                "payment_ids": payment_ids,
            },
            "root_cause_analysis": {
                "ranked_causes": [{"cause_code": cause, "rank": 1}],
                "responsible_parties": decision["responsible_parties"],
            },
            "evidence_ids": evidence,
            "financial_resolution": {
                "currency": "BRL",
                "item_total_brl": order.facts["item_total_brl"],
                "freight_total_brl": order.facts["freight_total_brl"],
                "payment_total_brl": payment.facts["payment_total_brl"],
                "recommended_refund_brl": decision["recommended_refund_brl"],
            },
            "resolution_actions": decision["actions"],
        }

    @staticmethod
    def _evidence(
        order_id: str,
        issue: str,
        cause: str,
        item_ids: list[str],
        seller_ids: list[str],
        payment_ids: list[str],
        delivery: AgentFinding,
    ) -> list[str]:
        candidates = [f"order:{order_id}"]
        if issue in {"canceled_order_paid", "unavailable_order_paid"}:
            candidates.extend(f"payment:{value}" for value in payment_ids)
            candidates.extend(f"item:{value}" for value in item_ids)
            candidates.extend(f"seller:{value}" for value in seller_ids)
        elif issue == "late_delivery_seller":
            candidates.extend(
                f"item:{value}" for value in delivery.facts["violated_item_ids"]
            )
            candidates.extend(
                f"seller:{value}" for value in delivery.facts["late_seller_ids"]
            )
            candidates.extend(f"payment:{value}" for value in payment_ids)
            candidates.extend(f"item:{value}" for value in item_ids)
        else:
            candidates.extend(f"item:{value}" for value in item_ids)
            candidates.extend(f"payment:{value}" for value in payment_ids)
            candidates.extend(f"seller:{value}" for value in seller_ids)
        result = unique_limited(candidates, 9)
        result.append(f"policy:{cause}")
        return result


def load_case(path: str | Path) -> CaseRequest:
    with Path(path).open("r", encoding="utf-8") as handle:
        return CaseRequest.from_dict(json.load(handle))


def write_output(path: str | Path, output: dict[str, Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(destination)
