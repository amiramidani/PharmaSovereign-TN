import unittest

from unittest.mock import Mock

from agent.pharma_agent import build_pharma_agent


class TestPharmaCycle(unittest.TestCase):

    def setUp(self):

        self.llm = Mock()

        self.llm.parse.return_value = {
            "intent": "CHECK_STOCK",
            "gtin": "00000090000018",
            "lot_number": None,
            "governorates": ["Tunis"],
            "requires_clarification": False,
        }

        self.context = Mock()

    def context_result(self, status="CONTEXT_READY"):

        return {
            "status": status,
            "data": {
                "total_stock": 120,
                "stock_records": [],
            } if status == "CONTEXT_READY" else {},
            "tools": ["get_medicine_stock"],
            "synthetic": True,
            "as_of": "2025-12-29",
            "message": "Precisez votre demande.",
            "action_executed": False,
        }

    def execute(self):

        graph = build_pharma_agent(
            llm=self.llm,
            context_service=self.context,
        )

        result = graph.invoke({
            "request": "Consulter le stock",
        })

        self.assertFalse(
            result["action_executed"]
        )

        return result

    def test_success_without_retry(self):

        self.context.retrieve.return_value = (
            self.context_result()
        )

        result = self.execute()

        self.assertEqual(
            result["status"], "CONTEXT_READY"
        )

        self.assertEqual(
            result["context_attempts"], 1
        )

        self.assertNotIn(
            "MCP_RETRY", result["trace"]
        )

        self.context.retrieve.assert_called_once()

    def test_transient_error_recovered(self):

        self.context.retrieve.side_effect = [
            TimeoutError("Temporary MCP failure"),
            self.context_result(),
        ]

        result = self.execute()

        self.assertEqual(
            result["status"], "CONTEXT_READY"
        )

        self.assertEqual(
            result["context_attempts"], 2
        )

        self.assertIn(
            "MCP_RETRY", result["trace"]
        )

        self.assertIn(
            "ML_RECOMMENDATION", result["trace"]
        )

        self.assertEqual(
            self.context.retrieve.call_count, 2
        )

    def test_retry_limit(self):

        self.context.retrieve.side_effect = (
            TimeoutError("MCP unavailable")
        )

        result = self.execute()

        self.assertEqual(
            result["status"], "CONTEXT_ERROR"
        )

        self.assertEqual(
            result["context_attempts"], 2
        )

        self.assertEqual(
            self.context.retrieve.call_count, 2
        )

        self.assertEqual(
            result["trace"].count("MCP_RETRY"), 1
        )

    def test_denied_not_retried(self):

        self.context.retrieve.return_value = (
            self.context_result("DENIED")
        )

        result = self.execute()

        self.assertEqual(
            result["status"], "DENIED"
        )

        self.assertNotIn(
            "MCP_RETRY", result["trace"]
        )

        self.context.retrieve.assert_called_once()

    def test_permanent_error_not_retried(self):

        self.context.retrieve.side_effect = (
            PermissionError("Unauthorized access")
        )

        result = self.execute()

        self.assertEqual(
            result["status"], "CONTEXT_ERROR"
        )

        self.assertEqual(
            result["context_attempts"], 1
        )

        self.context.retrieve.assert_called_once()

    def test_clarification_not_retried(self):

        self.context.retrieve.return_value = (
            self.context_result(
                "CLARIFICATION_REQUIRED"
            )
        )

        result = self.execute()

        self.assertEqual(
            result["status"],
            "CLARIFICATION_REQUIRED",
        )

        self.assertNotIn(
            "MCP_RETRY", result["trace"]
        )

        self.context.retrieve.assert_called_once()
