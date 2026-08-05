from __future__ import annotations

from .base import BaseAgent
from ..contracts import AgentFinding, CaseRequest
from ..repository import OlistRepository
from ..utils import parse_csv_datetime, unique_limited


class DeliveryAgent(BaseAgent):
    role = "delivery_investigator"

    def __init__(self, repository: OlistRepository, model):
        super().__init__(model)
        self.repository = repository

    def run(self, case: CaseRequest) -> AgentFinding:
        order = self.repository.require_order(case.order_id)
        items = self.repository.order_items(case.order_id)
        delivered = parse_csv_datetime(order["order_delivered_customer_date"])
        estimated = parse_csv_datetime(order["order_estimated_delivery_date"])
        carrier_handoff = parse_csv_datetime(order["order_delivered_carrier_date"])
        delivered_after_estimate = (
            delivered > estimated if delivered is not None and estimated is not None else None
        )
        violated_items: list[str] = []
        violated_sellers: list[str] = []
        if carrier_handoff is not None:
            for row in items:
                shipping_limit = parse_csv_datetime(row["shipping_limit_date"])
                if shipping_limit is not None and carrier_handoff > shipping_limit:
                    violated_items.append(f"{case.order_id}:{row['order_item_id']}")
                    violated_sellers.append(row["seller_id"])
        violated_sellers = unique_limited(violated_sellers)
        facts = {
            "order_id": case.order_id,
            "delivered_customer_date": order["order_delivered_customer_date"],
            "estimated_delivery_date": order["order_estimated_delivery_date"],
            "delivered_carrier_date": order["order_delivered_carrier_date"],
            "delivered_after_estimate": delivered_after_estimate,
            "carrier_handoff_known": carrier_handoff is not None,
            "violated_item_ids": violated_items,
            "late_seller_ids": violated_sellers,
        }
        evidence = [f"order:{case.order_id}"]
        evidence.extend(f"item:{item_id}" for item_id in violated_items)
        evidence.extend(f"seller:{seller_id}" for seller_id in violated_sellers)
        warnings = []
        if delivered_after_estimate is None:
            warnings.append("Delivery comparison unavailable because a timestamp is missing")
        return AgentFinding(
            agent=self.role,
            case_id=case.case_id,
            facts=facts,
            entity_ids=[case.order_id, *violated_items, *violated_sellers],
            evidence_ids=evidence,
            warnings=warnings,
            model_review=None,
        )
