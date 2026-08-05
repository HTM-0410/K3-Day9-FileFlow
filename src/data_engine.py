import os
import pandas as pd
from typing import Dict, List, Any, Optional

class DataEngine:
    """
    DataEngine loads and indexes Olist CSV datasets into memory for instant lookup by order_id.
    """
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.orders_by_id: Dict[str, Dict[str, Any]] = {}
        self.items_by_order: Dict[str, List[Dict[str, Any]]] = {}
        self.payments_by_order: Dict[str, List[Dict[str, Any]]] = {}
        
        self._load_data()

    def _load_data(self):
        orders_path = os.path.join(self.data_dir, "olist_orders_dataset.csv")
        items_path = os.path.join(self.data_dir, "olist_order_items_dataset.csv")
        payments_path = os.path.join(self.data_dir, "olist_order_payments_dataset.csv")

        if os.path.exists(orders_path):
            df = pd.read_csv(orders_path, dtype=str)
            for _, row in df.iterrows():
                order_id = row['order_id']
                self.orders_by_id[order_id] = row.to_dict()

        if os.path.exists(items_path):
            df = pd.read_csv(items_path, dtype=str)
            for _, row in df.iterrows():
                order_id = row['order_id']
                if order_id not in self.items_by_order:
                    self.items_by_order[order_id] = []
                self.items_by_order[order_id].append(row.to_dict())

        if os.path.exists(payments_path):
            df = pd.read_csv(payments_path, dtype=str)
            for _, row in df.iterrows():
                order_id = row['order_id']
                if order_id not in self.payments_by_order:
                    self.payments_by_order[order_id] = []
                self.payments_by_order[order_id].append(row.to_dict())

    def get_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        return self.orders_by_id.get(order_id)

    def get_items(self, order_id: str) -> List[Dict[str, Any]]:
        return self.items_by_order.get(order_id, [])

    def get_payments(self, order_id: str) -> List[Dict[str, Any]]:
        return self.payments_by_order.get(order_id, [])
