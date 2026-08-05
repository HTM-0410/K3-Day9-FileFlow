from __future__ import annotations

from decimal import Decimal

from .base import BaseAgent
from ..contracts import AgentFinding, CaseRequest
from ..repository import OlistRepository
from ..utils import money, money_float, unique_limited


class OrderSellerAgent(BaseAgent):
    role = "order_seller_investigator"

    def __init__(self, repository: OlistRepository, model):
        super().__init__(model)
        self.repository = repository

    def run(self, case: CaseRequest) -> AgentFinding:
        order = self.repository.require_order(case.order_id)
        items = self.repository.order_items(case.order_id)
        item_total = sum((money(row["price"]) for row in items), Decimal("0.00"))
        freight_total = sum(
            (money(row["freight_value"]) for row in items), Decimal("0.00")
        )
        item_facts = [
            {
                "order_item_id": row["order_item_id"],
                "seller_id": row["seller_id"],
                "shipping_limit_date": row["shipping_limit_date"],
                "price_brl": money_float(row["price"]),
                "freight_brl": money_float(row["freight_value"]),
            }
            for row in items
        ]
        seller_ids = unique_limited(row["seller_id"] for row in items)
        missing_sellers = [
            seller_id
            for seller_id in seller_ids
            if not self.repository.seller_exists(seller_id)
        ]
        facts = {
            "order_id": case.order_id,
            "order_status": order["order_status"],
            "order_delivered_carrier_date": order["order_delivered_carrier_date"],
            "order_delivered_customer_date": order["order_delivered_customer_date"],
            "order_estimated_delivery_date": order["order_estimated_delivery_date"],
            "items": item_facts,
            "item_total_brl": money_float(item_total),
            "freight_total_brl": money_float(freight_total),
            "seller_ids": seller_ids,
        }
        item_ids = [f"{case.order_id}:{row['order_item_id']}" for row in items]
        evidence = [f"order:{case.order_id}"] + [
            f"item:{item_id}" for item_id in item_ids
        ]
        return AgentFinding(
            agent=self.role,
            case_id=case.case_id,
            facts=facts,
            entity_ids=[case.order_id, *item_ids, *seller_ids],
            evidence_ids=evidence,
            warnings=[f"Seller not found: {value}" for value in missing_sellers],
            # Domain facts are produced by read-only tools. The Policy Agent is
            # the single model-backed adjudication step for each case.
            model_review=None,
        )
