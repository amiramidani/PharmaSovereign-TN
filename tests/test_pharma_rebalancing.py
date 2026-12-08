import unittest

from agent.pharma_rebalancing import (
    propose_rebalancing,
)


class TestPharmaRebalancing(unittest.TestCase):

    def setUp(self):

        self.recipient = {
            "pharmacy_node_id": "B",
            "pharmacy": "Pharmacy B",
            "gtin": "00000090000018",
            "as_of": "2025-12-29",
            "forecasted_deficit_24h": 60,
            "is_synthetic": True,
        }

        self.donor = {
            "pharmacy_node_id": "A",
            "pharmacy": "Pharmacy A",
            "gtin": "00000090000018",
            "as_of": "2025-12-29",
            "available_stock": 200,
            "predicted_demand": 100,
            "horizon_hours": 24,
            "is_synthetic": True,
        }

    def plan(self, donors=None, allowed=None):

        return propose_rebalancing(
            self.recipient,
            [self.donor] if donors is None else donors,
            ["A", "B", "C"] if allowed is None else allowed,
        )

    def test_complete_coverage(self):

        result = self.plan()

        self.assertEqual(
            result["proposed_quantity"], 60
        )

        self.assertEqual(
            result["remaining_deficit"], 0
        )

    def test_safety_stock_preserved(self):

        self.recipient["forecasted_deficit_24h"] = 150

        result = self.plan()

        self.assertEqual(
            result["proposed_quantity"], 80
        )

        self.assertEqual(
            result["proposals"][0]["donor_stock_after"],
            120
        )

    def test_partial_coverage(self):

        self.donor["available_stock"] = 140

        result = self.plan()

        self.assertEqual(
            result["proposed_quantity"], 20
        )

        self.assertEqual(
            result["remaining_deficit"], 40
        )

    def test_no_surplus(self):

        self.donor["available_stock"] = 100

        self.assertEqual(
            self.plan()["proposals"], []
        )

    def test_multiple_donors(self):

        self.donor["available_stock"] = 150

        second = dict(
            self.donor,
            pharmacy_node_id="C",
            pharmacy="Pharmacy C",
        )

        result = self.plan(
            [self.donor, second]
        )

        self.assertEqual(
            result["proposed_quantity"], 60
        )

        self.assertEqual(
            len(result["proposals"]), 2
        )

    def test_unauthorized_donor(self):

        result = self.plan(
            allowed=["B"]
        )

        self.assertEqual(
            result["proposals"], []
        )

    def test_unauthorized_recipient(self):

        with self.assertRaises(PermissionError):

            self.plan(allowed=["A"])

    def test_wrong_medicine(self):

        self.donor["gtin"] = "OTHER"

        self.assertEqual(
            self.plan()["proposals"], []
        )

    def test_wrong_date(self):

        self.donor["as_of"] = "2025-12-28"

        self.assertEqual(
            self.plan()["proposals"], []
        )

    def test_mixed_data_rejected(self):

        self.donor["is_synthetic"] = False

        self.assertEqual(
            self.plan()["proposals"], []
        )

    def test_real_operation_rejected(self):

        self.recipient["is_synthetic"] = False

        with self.assertRaises(ValueError):

            self.plan()

    def test_invalid_inventory(self):

        self.donor["available_stock"] = -10

        with self.assertRaises(ValueError):

            self.plan()

    def test_duplicate_donor(self):

        with self.assertRaises(ValueError):

            self.plan([self.donor, self.donor])

    def test_no_automatic_execution(self):

        result = self.plan()

        self.assertFalse(result["action_executed"])
        self.assertFalse(result["execution_allowed"])
        self.assertTrue(result["requires_human_review"])

    def test_fractional_deficit(self):

        self.recipient["forecasted_deficit_24h"] = 20.3

        self.assertEqual(
            self.plan()["proposed_quantity"], 21
        )

    def test_invalid_forecast_horizon(self):

        self.donor["horizon_hours"] = 48

        self.assertEqual(
            self.plan()["proposals"], []
        )
