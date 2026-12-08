import unittest

from agent.pharma_policy import evaluate_policy


class TestPharmaPolicy(unittest.TestCase):

    def evaluate(
        self,
        intent="CHECK_STOCK",
        status="CONTEXT_READY",
        **changes,
    ):

        options = {
            "role": "PHARMACIST",
            "scope_verified": True,
            "synthetic": False,
            "expired": False,
            "critical_temperature": False,
        }

        options.update(changes)

        return evaluate_policy(
            intent,
            status,
            **options,
        )

    def test_stock_read_allowed(self):

        result = self.evaluate()

        self.assertEqual(
            result["decision"],
            "READ_ONLY_ALLOWED",
        )

        self.assertTrue(
            result["consultation_allowed"]
        )

    def test_missing_role_denied(self):

        result = self.evaluate(role=None)

        self.assertEqual(
            result["decision"], "DENIED"
        )

    def test_unknown_role_denied(self):

        result = self.evaluate(role="UNKNOWN")

        self.assertEqual(
            result["decision"], "DENIED"
        )

    def test_unverified_scope_denied(self):

        result = self.evaluate(
            scope_verified=False
        )

        self.assertEqual(
            result["decision"], "DENIED"
        )

    def test_unknown_intent(self):

        result = self.evaluate(
            intent="UNKNOWN"
        )

        self.assertEqual(
            result["decision"],
            "CLARIFICATION_REQUIRED",
        )

    def test_ambiguous_intent(self):

        result = self.evaluate(
            intent="AMBIGUOUS"
        )

        self.assertEqual(
            result["decision"],
            "CLARIFICATION_REQUIRED",
        )

    def test_missing_information(self):

        result = self.evaluate(
            status="CLARIFICATION_REQUIRED"
        )

        self.assertEqual(
            result["decision"],
            "CLARIFICATION_REQUIRED",
        )

    def test_no_data(self):

        result = self.evaluate(status="NO_DATA")

        self.assertEqual(
            result["decision"],
            "INSUFFICIENT_EVIDENCE",
        )

    def test_unconfirmed_coverage(self):

        result = self.evaluate(
            status="COVERAGE_UNCONFIRMED"
        )

        self.assertEqual(
            result["decision"],
            "INSUFFICIENT_EVIDENCE",
        )

    def test_mcp_error(self):

        result = self.evaluate(
            status="CONTEXT_ERROR"
        )

        self.assertEqual(
            result["decision"], "BLOCKED"
        )

    def test_ml_error(self):

        result = self.evaluate(
            status="ANALYSIS_ERROR"
        )

        self.assertEqual(
            result["decision"], "BLOCKED"
        )

    def test_synthetic_transfer_blocked(self):

        result = self.evaluate(
            intent="REQUEST_TRANSFER",
            synthetic=True,
        )

        self.assertEqual(
            result["decision"], "BLOCKED"
        )

    def test_expired_transfer_blocked(self):

        result = self.evaluate(
            intent="REQUEST_TRANSFER",
            expired=True,
        )

        self.assertEqual(
            result["decision"], "BLOCKED"
        )

    def test_critical_temperature_blocked(self):

        result = self.evaluate(
            intent="REQUEST_TRANSFER",
            critical_temperature=True,
        )

        self.assertEqual(
            result["decision"], "BLOCKED"
        )

    def test_auditor_transfer_denied(self):

        result = self.evaluate(
            intent="REQUEST_TRANSFER",
            role="REGIONAL_AUDITOR",
        )

        self.assertEqual(
            result["decision"], "DENIED"
        )

    def test_transfer_human_review(self):

        result = self.evaluate(
            intent="REQUEST_TRANSFER"
        )

        self.assertEqual(
            result["decision"],
            "HUMAN_REVIEW_REQUIRED",
        )

        self.assertTrue(
            result["requires_human_review"]
        )

    def test_unsupported_operation(self):

        result = self.evaluate(
            intent="DELETE_INVENTORY"
        )

        self.assertEqual(
            result["decision"], "DENIED"
        )

    def test_no_automatic_execution(self):

        for intent in (
            "CHECK_STOCK",
            "CHECK_SHORTAGE",
            "VERIFY_BATCH",
            "CHECK_COLD_CHAIN",
            "REQUEST_TRANSFER",
        ):

            result = self.evaluate(
                intent=intent
            )

            self.assertFalse(
                result["execution_allowed"]
            )

            self.assertFalse(
                result["action_executed"]
            )
