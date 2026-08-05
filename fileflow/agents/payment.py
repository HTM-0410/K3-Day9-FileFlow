from __future__ import annotations

from decimal import Decimal

from .base import BaseAgent
from ..contracts import AgentFinding, CaseRequest
from ..repository import OlistRepository
from ..utils import money, money_float


class PaymentAgent(BaseAgent):
    role = "payment_reconciliation"

    def __init__(self, repository: OlistRepository, model):
        super().__init__(model)
        self.repository = repository

    def run(self, case: CaseRequest) -> AgentFinding:
        items = self.repository.order_items(case.order_id)
        payments = self.repository.order_payments(case.order_id)
        item_total = sum((money(row["price"]) for row in items), Decimal("0.00"))
        freight_total = sum(
            (money(row["freight_value"]) for row in items), Decimal("0.00")
        )
        payment_total = sum(
            (money(row["payment_value"]) for row in payments), Decimal("0.00")
        )
        expected_total = money(item_total + freight_total)
        difference = abs(payment_total - expected_total)
        payment_ids = [
            f"{case.order_id}:{row['payment_sequential']}" for row in payments
        ]
        facts = {
            "order_id": case.order_id,
            "payment_rows": [
                {
                    "payment_sequential": row["payment_sequential"],
                    "payment_type": row["payment_type"],
                    "payment_installments": int(row["payment_installments"]),
                    "payment_value_brl": money_float(row["payment_value"]),
                }
                for row in payments
            ],
            "payment_row_count": len(payments),
            "payment_total_brl": money_float(payment_total),
            "expected_total_brl": money_float(expected_total),
            "difference_brl": money_float(difference),
            "reconciled_within_0_10_brl": difference <= Decimal("0.10"),
        }
        return AgentFinding(
            agent=self.role,
            case_id=case.case_id,
            facts=facts,
            entity_ids=payment_ids,
            evidence_ids=[f"payment:{value}" for value in payment_ids],
            model_review=None,
        )
