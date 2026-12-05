import unittest

from unittest.mock import Mock, patch

from agent.pharma_safety import (
    assess_thermal_history,
    enrich_rebalancing_plan,
)


class TestPharmaSafety(unittest.TestCase):

    def test_normal_temperature(self):

        self.assertEqual(
            assess_thermal_history(
                [4.2, 5.0, 6.1], "LOW"
            ),
            "PRELIMINARY_CHECK_PASSED",
        )

    def test_temperature_boundaries(self):

        self.assertEqual(
            assess_thermal_history([2, 8], "LOW"),
            "PRELIMINARY_CHECK_PASSED",
        )

    def test_overheating(self):

        self.assertEqual(
            assess_thermal_history([5, 9], "LOW"),
            "THERMAL_EXCURSION",
        )

    def test_freezing(self):

        self.assertEqual(
            assess_thermal_history([5, -1], "LOW"),
            "THERMAL_EXCURSION",
        )

    def test_historical_excursion(self):

        self.assertEqual(
            assess_thermal_history([12, 5, 4], "LOW"),
            "THERMAL_EXCURSION",
        )

    def test_missing_telemetry(self):

        self.assertEqual(
            assess_thermal_history([], "LOW"),
            "INSUFFICIENT_HISTORY",
        )

    def test_unknown_severity(self):

        self.assertEqual(
            assess_thermal_history([5, 6], "UNKNOWN"),
            "THERMAL_REVIEW_REQUIRED",
        )

    def test_ml_anomaly(self):

        self.assertEqual(
            assess_thermal_history([5, 6], "MEDIUM"),
            "THERMAL_REVIEW_REQUIRED",
        )

    def test_critical_severity(self):

        self.assertEqual(
            assess_thermal_history([5, 6], "CRITICAL"),
            "THERMAL_REVIEW_REQUIRED",
        )

    def test_nonfinite_temperature(self):

        self.assertEqual(
            assess_thermal_history(
                [5, float("nan")], "LOW"
            ),
            "THERMAL_EXCURSION",
        )

    def make_plan(self):

        return {
            "synthetic": True,
            "as_of": "2025-12-29",
            "proposed_quantity": 20,
            "proposals": [{
                "from_node_id": "A",
                "to_node_id": "B",
                "gtin": "00000090000018",
                "quantity": 20,
            }],
        }

    def make_access(self):

        access = Mock()
        access.role = "NATIONAL_ADMIN"
        access.allows_node.return_value = True

        return access

    @patch("agent.pharma_safety.assess_donor_lots")
    def test_missing_lot_evidence_blocks(self, assess):

        assess.return_value = {
            "preliminary_pass_count": 0,
            "lots": [],
        }

        result = enrich_rebalancing_plan(
            self.make_plan(),
            self.make_access(),
        )

        self.assertEqual(
            result["proposals"][0]["status"],
            "BLOCKED_PENDING_EVIDENCE",
        )

        self.assertFalse(result["execution_allowed"])

    @patch("agent.pharma_safety.assess_donor_lots")
    def test_preliminary_pass_not_authorization(self, assess):

        assess.return_value = {
            "preliminary_pass_count": 1,
        }

        result = enrich_rebalancing_plan(
            self.make_plan(),
            self.make_access(),
        )

        self.assertEqual(
            result["proposals"][0]["status"],
            "PENDING_PHARMACEUTICAL_REVIEW",
        )

        self.assertEqual(
            result["eligible_quantity_for_execution"], 0
        )

        self.assertFalse(result["action_executed"])
        self.assertTrue(result["requires_human_review"])

    def test_real_plan_rejected(self):

        plan = self.make_plan()
        plan["synthetic"] = False

        with self.assertRaises(ValueError):

            enrich_rebalancing_plan(
                plan, self.make_access()
            )

    def test_auditor_rejected(self):

        access = self.make_access()
        access.role = "REGIONAL_AUDITOR"

        with self.assertRaises(PermissionError):

            enrich_rebalancing_plan(
                self.make_plan(), access
            )

    def test_unauthorized_recipient(self):

        access = self.make_access()
        access.allows_node.return_value = False

        with self.assertRaises(PermissionError):

            enrich_rebalancing_plan(
                self.make_plan(), access
            )
