import unittest

from unittest.mock import Mock
from langgraph.checkpoint.memory import InMemorySaver

from agent.pharma_agent import build_pharma_agent


class TestPharmaAgent(unittest.TestCase):

    def setUp(self):

        self.llm = Mock()

        self.llm.parse.return_value = {
            "intent": "CHECK_STOCK",
            "requires_clarification": False,
            "action_executed": False,
        }

        self.graph = build_pharma_agent(
            llm=self.llm,
            checkpointer=InMemorySaver(),
        )

        self.config = {
            "configurable": {"thread_id": "test-001"}
        }

    def run_agent(self):

        return self.graph.invoke(
            {"request": "Pharmaceutical test"},
            config=self.config,
        )

    def test_stock_routing(self):

        result = self.run_agent()

        self.assertEqual(
            result["status"], "READY_FOR_CONTEXT"
        )

    def test_shortage_routing(self):

        self.llm.parse.return_value["intent"] = "CHECK_SHORTAGE"

        result = self.run_agent()

        self.assertEqual(
            result["status"], "READY_FOR_CONTEXT"
        )

    def test_unknown_intent(self):

        self.llm.parse.return_value["intent"] = "UNKNOWN"

        result = self.run_agent()

        self.assertEqual(
            result["status"], "CLARIFICATION_REQUIRED"
        )

    def test_ambiguous_intent(self):

        self.llm.parse.return_value["intent"] = "AMBIGUOUS"

        result = self.run_agent()

        self.assertEqual(
            result["status"], "CLARIFICATION_REQUIRED"
        )

    def test_incomplete_transfer(self):

        self.llm.parse.return_value.update({
            "intent": "REQUEST_TRANSFER",
            "requires_clarification": True,
        })

        result = self.run_agent()

        self.assertEqual(
            result["status"], "CLARIFICATION_REQUIRED"
        )

        self.assertFalse(result["action_executed"])

    def test_transfer_human_review(self):

        self.llm.parse.return_value["intent"] = "REQUEST_TRANSFER"

        result = self.run_agent()

        self.assertEqual(
            result["status"], "PENDING_HUMAN_REVIEW"
        )

        self.assertTrue(result["requires_human_review"])
        self.assertFalse(result["action_executed"])

    def test_no_action_execution(self):

        result = self.run_agent()

        self.assertFalse(result["action_executed"])

    def test_execution_trace(self):

        result = self.run_agent()

        self.assertEqual(
            result["trace"],
            ["INTAKE", "VALIDATION", "READY"],
        )

    def test_state_checkpoint(self):

        result = self.run_agent()

        saved = self.graph.get_state(self.config)

        self.assertEqual(
            saved.values["status"], result["status"]
        )

    def test_thread_isolation(self):

        self.run_agent()

        other = self.graph.get_state({
            "configurable": {"thread_id": "test-002"}
        })

        self.assertFalse(other.values)
