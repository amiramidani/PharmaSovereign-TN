from unittest.mock import Mock
from django.test import SimpleTestCase, TransactionTestCase
from agent.pharma_agent import build_pharma_agent


class TestBusinessEvidenceRecheck(SimpleTestCase):
    def execute(self, responses):
        llm = Mock()
        llm.parse.return_value = {
            "intent": "CHECK_SHORTAGE", "requires_clarification": False,
        }
        context = Mock()
        context.retrieve.side_effect = responses
        result = build_pharma_agent(llm=llm, context_service=context).invoke({
            "request": "Check shortage",
        })
        self.assertFalse(result["action_executed"])
        self.assertEqual(context.retrieve.call_count, 2)
        self.assertEqual(context.retrieve.call_args_list[0], context.retrieve.call_args_list[1])
        self.assertEqual(result["trace"].count("BUSINESS_EVIDENCE_RECHECK"), 1)
        return result

    def evidence(self, deficit):
        return {"status": "CONTEXT_READY", "synthetic": False,
                "message": "Test evidence", "tools": ["get_critical_shortages"], "data": {"shortages": [{
                    "forecasted_deficit_24h": deficit, "gtin": "00000090000018",
                    "pharmacy": "Test", "governorate": "Tunis",
                    "available_stock": 2, "predicted_demand": 5,
                }]}}

    def test_invalid_business_evidence_corrected(self):
        result = self.execute([self.evidence(-1), self.evidence(3)])
        self.assertEqual(result["status"], "CONTEXT_READY")
        self.assertEqual(result["analysis"]["findings"][0]["deficit_24h"], 3)

    def test_invalid_business_evidence_remains_blocked(self):
        result = self.execute([self.evidence(-1), self.evidence(-2)])
        self.assertEqual(result["status"], "ANALYSIS_ERROR")
        self.assertTrue(result["requires_human_review"])
        self.assertEqual(result["analysis"], {})


class TestCheckpointThreadLock(TransactionTestCase):
    def test_same_thread_excluded_and_lock_released(self):
        from agent.pharma_checkpoint import pharma_checkpoint_store
        from uuid import uuid4
        thread = "test-lock-" + uuid4().hex
        with pharma_checkpoint_store(thread_id=thread):
            with self.assertRaises(ValueError):
                with pharma_checkpoint_store(thread_id=thread):
                    self.fail("Concurrent lock acquired")
        with pharma_checkpoint_store(thread_id=thread):
            pass
