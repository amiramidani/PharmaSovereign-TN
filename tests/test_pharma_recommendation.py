import unittest

from agent.pharma_recommendation import generate_recommendation


class TestPharmaRecommendation(unittest.TestCase):

    def run_analysis(
        self,
        intent,
        data,
        status="CONTEXT_READY",
        synthetic=True,
    ):

        return generate_recommendation(
            intent,
            {
                "status": status,
                "data": data,
                "synthetic": synthetic,
                "as_of": "2025-12-29",
            },
        )

    def test_shortage_recommendation(self):

        result = self.run_analysis(
            "CHECK_SHORTAGE",
            {
                "shortages": [{
                    "gtin": "00000090000010",
                    "pharmacy": "Hedi Chaker",
                    "governorate": "Sfax",
                    "available_stock": 0,
                    "predicted_demand": 86.26,
                    "forecasted_deficit_24h": 86.26,
                }],
            },
        )

        self.assertEqual(
            result["findings"][0]["deficit_24h"],
            86.26,
        )

        self.assertIn(
            "reapprovisionnement",
            result["recommendation"],
        )

    def test_synthetic_label(self):

        result = self.run_analysis(
            "CHECK_STOCK",
            {"total_stock": 10},
        )

        self.assertIn(
            "DEMONSTRATION SYNTHETIQUE",
            result["recommendation"],
        )

    def test_real_data_label(self):

        result = self.run_analysis(
            "CHECK_STOCK",
            {"total_stock": 10},
            synthetic=False,
        )

        self.assertNotIn(
            "DEMONSTRATION SYNTHETIQUE",
            result["recommendation"],
        )

    def test_zero_stock(self):

        result = self.run_analysis(
            "CHECK_STOCK",
            {"total_stock": 0},
        )

        self.assertIn(
            "Stock disponible nul",
            result["recommendation"],
        )

    def test_positive_stock(self):

        result = self.run_analysis(
            "CHECK_STOCK",
            {"total_stock": 192},
        )

        self.assertIn(
            "192 unites",
            result["recommendation"],
        )

    def test_missing_data(self):

        result = self.run_analysis(
            "CHECK_SHORTAGE",
            {},
            status="NO_DATA",
        )

        self.assertIn(
            "Impossible de conclure",
            result["recommendation"],
        )

    def test_unconfirmed_coverage(self):

        result = self.run_analysis(
            "CHECK_SHORTAGE",
            {},
            status="COVERAGE_UNCONFIRMED",
        )

        self.assertIn(
            "ne prouve pas",
            result["recommendation"],
        )

    def test_expired_batch(self):

        result = self.run_analysis(
            "VERIFY_BATCH",
            {"registered": True, "expired": True},
        )

        self.assertIn(
            "Lot expire",
            result["recommendation"],
        )

    def test_registered_batch_not_crypto_verified(self):

        result = self.run_analysis(
            "VERIFY_BATCH",
            {"registered": True, "expired": False},
        )

        self.assertIn(
            "non confirmee",
            result["recommendation"],
        )

    def test_critical_temperature(self):

        result = self.run_analysis(
            "CHECK_COLD_CHAIN",
            {
                "cold_chain": {
                    "alerts": [{
                        "severity": "CRITICAL",
                        "thermal_excursion": True,
                    }],
                },
            },
        )

        self.assertIn(
            "quarantaine",
            result["recommendation"],
        )

    def test_no_alert_not_safety_guarantee(self):

        result = self.run_analysis(
            "CHECK_COLD_CHAIN",
            {"cold_chain": {"alerts": []}},
        )

        self.assertIn(
            "ne garantit pas",
            result["recommendation"],
        )

    def test_no_automatic_action(self):

        result = self.run_analysis(
            "REQUEST_TRANSFER",
            {},
            status="PENDING_HUMAN_REVIEW",
        )

        self.assertFalse(
            result["action_executed"]
        )

        self.assertTrue(
            result["requires_human_review"]
        )
