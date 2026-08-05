from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Any


class DataError(RuntimeError):
    """Raised when the Olist dataset is missing or inconsistent."""


class OlistRepository:
    """Read-only, indexed access to the four datasets used by the policy."""

    REQUIRED_FILES = {
        "orders": "olist_orders_dataset.csv",
        "items": "olist_order_items_dataset.csv",
        "payments": "olist_order_payments_dataset.csv",
        "sellers": "olist_sellers_dataset.csv",
    }

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.orders: dict[str, dict[str, str]] = {}
        self.items_by_order: dict[str, list[dict[str, str]]] = defaultdict(list)
        self.payments_by_order: dict[str, list[dict[str, str]]] = defaultdict(list)
        self.sellers: dict[str, dict[str, str]] = {}
        self._load()

    @staticmethod
    def _read(path: Path) -> list[dict[str, str]]:
        if not path.exists():
            raise DataError(f"Missing dataset: {path}")
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    def _load(self) -> None:
        for row in self._read(self.data_dir / self.REQUIRED_FILES["orders"]):
            self.orders[row["order_id"]] = row
        for row in self._read(self.data_dir / self.REQUIRED_FILES["items"]):
            self.items_by_order[row["order_id"]].append(row)
        for rows in self.items_by_order.values():
            rows.sort(key=lambda row: int(row["order_item_id"]))
        for row in self._read(self.data_dir / self.REQUIRED_FILES["payments"]):
            self.payments_by_order[row["order_id"]].append(row)
        for rows in self.payments_by_order.values():
            rows.sort(key=lambda row: int(row["payment_sequential"]))
        for row in self._read(self.data_dir / self.REQUIRED_FILES["sellers"]):
            self.sellers[row["seller_id"]] = row

    def require_order(self, order_id: str) -> dict[str, str]:
        try:
            return self.orders[order_id]
        except KeyError as exc:
            raise DataError(f"Unknown claimed_order_id: {order_id}") from exc

    def order_items(self, order_id: str) -> list[dict[str, str]]:
        return list(self.items_by_order.get(order_id, []))

    def order_payments(self, order_id: str) -> list[dict[str, str]]:
        return list(self.payments_by_order.get(order_id, []))

    def seller_exists(self, seller_id: str) -> bool:
        return seller_id in self.sellers

