import unittest

from unittest.mock import Mock

from agent.pharma_context import PharmaContextService
from agent.pharma_agent import build_pharma_agent


class TestPharmaContext(unittest.TestCase):

    def setUp(self):

        self.client = Mock()

        self.service = PharmaContextService(
            client=self.client,
            as_of="2025-12-29",
            synthetic=True,
        )

    def intent(self, name, **changes):

        data = {
            "intent": name,
            "gtin": None,
            "lot_number": None,
            "governorates": [],
            "requires_clarification": False,
        }

        data.update(changes)

        return data

    def shortage_response(self):

        return {
            "is_synthetic": True,
            "analyzed_series": 150,
            "unavailable_series": [],
            "horizon_hours": 24,
            "scenario": "no_confirmed_replenishment",
            "shortages": [
                {
                    "governorate": "Sfax",
                    "gtin": "00000090000010",
                    "pharmacy": "Hedi Chaker",
                    "available_stock": 30,
                    "predicted_demand": 50.0,
                    "forecast_date": "2025-12-30",
                    "forecasted_deficit_24h": 20,
                    "is_synthetic": True,
                },
                {
                    "governorate": "Tunis",
                    "gtin": "00000090000010",
                    "pharmacy": "Charles Nicolle",
                    "available_stock": 40,
                    "predicted_demand": 50.0,
                    "forecast_date": "2025-12-30",
                    "forecasted_deficit_24h": 10,
                    "is_synthetic": True,
                },
            ],
        }

    def test_shortage_region_filter(self):

        self.client.call.return_value = (
            self.shortage_response()
        )

        result = self.service.retrieve(
            self.intent(
                "CHECK_SHORTAGE",
                governorates=["Sfax"],
            )
        )

        self.assertEqual(
            result["data"]["shortage_count"], 1
        )

        self.assertEqual(
            result["data"]["shortages"][0]["governorate"],
            "Sfax",
        )

    def test_stock_without_gtin(self):

        result = self.service.retrieve(
            self.intent("CHECK_STOCK")
        )

        self.assertEqual(
            result["status"],
            "CLARIFICATION_REQUIRED",
        )

        self.client.call.assert_not_called()

    def test_stock_region_filter(self):

        self.client.call.return_value = {
            "is_synthetic": True,
            "stock_records": [
                {
                    "governorate": "Sfax",
                    "available_stock": 50,
                },
                {
                    "governorate": "Tunis",
                    "available_stock": 100,
                },
            ],
        }

        result = self.service.retrieve(
            self.intent(
                "CHECK_STOCK",
                gtin="00000090000010",
                governorates=["Sfax"],
            )
        )

        self.assertEqual(
            result["data"]["total_stock"], 50
        )

    def test_missing_stock_is_not_zero(self):

        self.client.call.return_value = {
            "is_synthetic": True,
            "stock_records": [],
        }

        result = self.service.retrieve(
            self.intent(
                "CHECK_STOCK",
                gtin="00000090000010",
            )
        )

        self.assertEqual(result["status"], "NO_DATA")
        self.assertIsNone(result["data"]["total_stock"])

    def test_no_current_shortage_data(self):

        response = self.shortage_response()

        response.update({
            "analyzed_series": 0,
            "shortages": [],
        })

        self.client.call.return_value = response

        result = self.service.retrieve(
            self.intent("CHECK_SHORTAGE")
        )

        self.assertEqual(result["status"], "NO_DATA")

    def test_filtered_coverage_unconfirmed(self):

        self.client.call.return_value = (
            self.shortage_response()
        )

        result = self.service.retrieve(
            self.intent(
                "CHECK_SHORTAGE",
                governorates=["Jendouba"],
            )
        )

        self.assertEqual(
            result["status"],
            "COVERAGE_UNCONFIRMED",
        )

    def test_batch_requires_identifiers(self):

        result = self.service.retrieve(
            self.intent(
                "VERIFY_BATCH",
                lot_number="LOT-002",
            )
        )

        self.assertEqual(
            result["status"],
            "CLARIFICATION_REQUIRED",
        )

    def test_transfer_not_executed(self):

        result = self.service.retrieve(
            self.intent("REQUEST_TRANSFER")
        )

        self.assertEqual(
            result["status"],
            "PENDING_HUMAN_REVIEW",
        )

        self.assertFalse(result["action_executed"])
        self.client.call.assert_not_called()

    def test_synthetic_mode_explicit(self):

        with self.assertRaises(ValueError):

            PharmaContextService(synthetic=True)

    def test_wrong_data_mode_rejected(self):

        response = self.shortage_response()
        response["is_synthetic"] = False

        self.client.call.return_value = response

        with self.assertRaises(ValueError):

            self.service.retrieve(
                self.intent("CHECK_SHORTAGE")
            )

    def test_langgraph_context(self):

        self.client.call.return_value = (
            self.shortage_response()
        )

        llm = Mock()

        llm.parse.return_value = self.intent(
            "CHECK_SHORTAGE",
            governorates=["Sfax"],
        )

        graph = build_pharma_agent(
            llm=llm,
            context_service=self.service,
        )

        result = graph.invoke({
            "request": "Shortage request",
        })

        self.assertEqual(
            result["status"], "CONTEXT_READY"
        )

        self.assertEqual(
            result["mcp_tools_invoked"],
            ["get_critical_shortages"],
        )

        self.assertIn("MCP_CONTEXT", result["trace"])
        self.assertFalse(result["action_executed"])

    def test_mcp_failure(self):

        self.client.call.side_effect = RuntimeError(
            "MCP unavailable"
        )

        llm = Mock()

        llm.parse.return_value = self.intent(
            "CHECK_SHORTAGE"
        )

        graph = build_pharma_agent(
            llm=llm,
            context_service=self.service,
        )

        result = graph.invoke({
            "request": "Shortage request",
        })

        self.assertEqual(
            result["status"], "CONTEXT_ERROR"
        )

        self.assertFalse(result["action_executed"])
