from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from fileflow.constants import ISSUE_RULES
from fileflow.model_client import ModelConfigurationError, OllamaModelClient
from fileflow.runner import run_batch


class PipelineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.data = self.root / "data"
        self.inputs = self.root / "input"
        self.outputs = self.root / "output"
        self.logging = self.root / "logging"
        for directory in (self.data, self.inputs, self.outputs, self.logging):
            directory.mkdir()
        self._write_datasets()
        self._write_inputs()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    @staticmethod
    def _write_csv(path: Path, headers: list[str], rows: list[list[object]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(headers)
            writer.writerows(rows)

    def _write_datasets(self) -> None:
        orders = [
            ["o1", "c1", "canceled", "2018-01-01", "", "", "", "2018-01-15"],
            ["o2", "c2", "unavailable", "2018-01-01", "", "", "", "2018-01-15"],
            ["o3", "c3", "delivered", "2018-01-01", "", "2018-01-10", "2018-01-20", "2018-01-15"],
            ["o4", "c4", "delivered", "2018-01-01", "", "2018-01-07", "2018-01-20", "2018-01-15"],
            ["o5", "c5", "delivered", "2018-01-01", "", "2018-01-07", "2018-01-10", "2018-01-15"],
            ["o6", "c6", "delivered", "2018-01-01", "", "2018-01-07", "2018-01-10", "2018-01-15"],
        ]
        self._write_csv(
            self.data / "olist_orders_dataset.csv",
            [
                "order_id",
                "customer_id",
                "order_status",
                "order_purchase_timestamp",
                "order_approved_at",
                "order_delivered_carrier_date",
                "order_delivered_customer_date",
                "order_estimated_delivery_date",
            ],
            orders,
        )
        self._write_csv(
            self.data / "olist_order_items_dataset.csv",
            [
                "order_id",
                "order_item_id",
                "product_id",
                "seller_id",
                "shipping_limit_date",
                "price",
                "freight_value",
            ],
            [
                [f"o{number}", 1, "p1", "s1", "2018-01-08", "100.00", "15.00"]
                for number in (1, 3, 4, 5, 6)
            ],
        )
        payment_rows = [
            ["o1", 1, "credit_card", 1, "115.00"],
            ["o2", 1, "credit_card", 1, "115.00"],
            ["o3", 1, "credit_card", 1, "115.00"],
            ["o4", 1, "credit_card", 1, "115.00"],
            ["o5", 1, "voucher", 1, "50.00"],
            ["o5", 2, "credit_card", 1, "65.00"],
            ["o6", 1, "credit_card", 1, "115.00"],
        ]
        self._write_csv(
            self.data / "olist_order_payments_dataset.csv",
            [
                "order_id",
                "payment_sequential",
                "payment_type",
                "payment_installments",
                "payment_value",
            ],
            payment_rows,
        )
        self._write_csv(
            self.data / "olist_sellers_dataset.csv",
            ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
            [["s1", 1000, "sao paulo", "SP"]],
        )

    def _write_inputs(self) -> None:
        for number in range(1, 7):
            payload = {
                "case_id": f"EC_{number:03d}",
                "opened_at": "2018-10-18T00:00:00-03:00",
                "customer_request": {
                    "language": "vi",
                    "message": "Hãy kiểm tra khiếu nại của tôi.",
                    "claimed_order_id": f"o{number}",
                },
                "policy_version": "EC_POLICY_V1",
            }
            (self.inputs / f"EC_{number:03d}.json").write_text(
                json.dumps(payload), encoding="utf-8"
            )

    def test_all_policy_paths_end_to_end(self) -> None:
        metadata = run_batch(
            self.data,
            self.inputs,
            self.outputs,
            self.logging / "trace.jsonl",
            self.logging / "metadata.json",
            OllamaModelClient(mode="off"),
            allow_partial=True,
        )
        expected = [
            "canceled_order_paid",
            "unavailable_order_paid",
            "late_delivery_seller",
            "late_delivery_logistics",
            "valid_split_payment",
            "unsupported_late_claim",
        ]
        self.assertEqual(metadata["cases_processed"], 6)
        for number, issue in enumerate(expected, start=1):
            output = json.loads(
                (self.outputs / f"EC_{number:03d}.json").read_text(encoding="utf-8")
            )
            self.assertEqual(output["assessment"]["primary_issue"], issue)
            self.assertEqual(
                output["resolution_actions"], [ISSUE_RULES[issue]["action"]]
            )
            self.assertLessEqual(len(output["evidence_ids"]), 10)
            self.assertIn(
                f"policy:{ISSUE_RULES[issue]['cause']}", output["evidence_ids"]
            )
        seller_case = json.loads(
            (self.outputs / "EC_003.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            seller_case["root_cause_analysis"]["responsible_parties"],
            [{"party_type": "seller", "party_id": "s1"}],
        )
        self.assertEqual(
            seller_case["financial_resolution"]["recommended_refund_brl"], 15.0
        )
        canceled_case = json.loads(
            (self.outputs / "EC_001.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            canceled_case["financial_resolution"]["recommended_refund_brl"], 115.0
        )
        unavailable_case = json.loads(
            (self.outputs / "EC_002.json").read_text(encoding="utf-8")
        )
        self.assertEqual(unavailable_case["affected_entities"]["item_ids"], [])
        self.assertEqual(unavailable_case["affected_entities"]["seller_ids"], [])
        self.assertEqual(unavailable_case["financial_resolution"]["item_total_brl"], 0.0)
        self.assertEqual(
            unavailable_case["financial_resolution"]["freight_total_brl"], 0.0
        )
        trace_rows = (self.logging / "trace.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertGreater(len(trace_rows), 30)
        self.assertTrue(all(json.loads(row)["event"] for row in trace_rows))

    def test_model_above_allow_list_is_blocked(self) -> None:
        with self.assertRaises(ModelConfigurationError):
            OllamaModelClient("llama3.1:70b", "required")


if __name__ == "__main__":
    unittest.main()
