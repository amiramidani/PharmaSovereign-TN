import unittest

from unittest.mock import Mock

from agent.pharma_agent import build_pharma_agent


class TestRebalancingGraph(unittest.TestCase):

    def setUp(self):

        self.llm = Mock()

        self.llm.parse.return_value = {
            "intent": "CHECK_SHORTAGE",
            "governorates": ["Sfax"],
            "requires_clarification": False,
        }

        self.context = Mock()

        self.context.retrieve.return_value = {
            "status": "CONTEXT_READY",
            "synthetic": True,
            "as_of": "2025-12-29",
            "message": "",
            "tools": ["get_critical_shortages"],
            "data": {
                "shortage_count": 1,
                "analyzed_series": 30,
                "unavailable_series": [],
                "shortages": [{
                    "governorate": "Sfax",
                    "gtin": "00000090000018",
                    "pharmacy": "Hedi Chaker",
                    "available_stock": 0,
                    "predicted_demand": 30.0,
                    "forecast_date": "2025-12-30",
                    "forecasted_deficit_24h": 30,
                    "is_synthetic": True,
                }],
            },
        }

        self.planner = Mock(
            return_value={
                "synthetic": True,
                "proposed_quantity": 20,
                "proposals": [],
            }
        )

        self.safety = Mock(
            return_value={
                "synthetic": True,
                "requires_human_review": True,
                "execution_allowed": False,
                "action_executed": False,
                "eligible_quantity_for_execution": 0,
            }
        )

    def run_graph(self):

        graph = build_pharma_agent(
            llm=self.llm,
            context_service=self.context,
            rebalancing_service=self.planner,
            safety_service=self.safety,
        )

        return graph.invoke({
            "request": "Fama na9s fel dwa fi Sfax?"
        })

    def test_complete_workflow(self):

        result = self.run_graph()

        self.assertEqual(
            result["rebalancing_status"],
            "PENDING_HUMAN_REVIEW",
        )

        self.assertIn(
            "REBALANCING", result["trace"]
        )

        self.assertIn(
            "PHARMACEUTICAL_SAFETY",
            result["trace"],
        )

        self.planner.assert_called_once()
        self.safety.assert_called_once()

        self.assertFalse(result["action_executed"])
        self.assertTrue(result["requires_human_review"])

    def test_real_mode_not_rebalanced(self):

        self.context.retrieve.return_value[
            "synthetic"
        ] = False

        self.run_graph()

        self.planner.assert_not_called()
        self.safety.assert_not_called()

    def test_unknown_intent(self):

        self.llm.parse.return_value[
            "intent"
        ] = "UNKNOWN"

        self.run_graph()

        self.planner.assert_not_called()

    def test_transfer_not_automatically_executed(self):

        self.llm.parse.return_value[
            "intent"
        ] = "REQUEST_TRANSFER"

        result = self.run_graph()

        self.planner.assert_not_called()

        self.assertFalse(result["action_executed"])

    def test_planner_error(self):

        self.planner.side_effect = RuntimeError(
            "Unavailable"
        )

        result = self.run_graph()

        self.assertEqual(
            result["rebalancing_status"], "BLOCKED"
        )

        self.safety.assert_not_called()

        self.assertFalse(result["action_executed"])

    def test_no_eligible_plan(self):

        self.planner.return_value = None

        result = self.run_graph()

        self.assertEqual(
            result["rebalancing_status"],
            "NO_ELIGIBLE_PLAN",
        )

        self.safety.assert_not_called()

    def test_safety_error(self):

        self.safety.side_effect = ValueError(
            "Missing evidence"
        )

        result = self.run_graph()

        self.assertEqual(
            result["rebalancing_status"], "BLOCKED"
        )

        self.assertEqual(
            result["rebalancing"], {}
        )

    def test_unsafe_result_rejected(self):

        self.safety.return_value[
            "execution_allowed"
        ] = True

        result = self.run_graph()

        self.assertEqual(
            result["rebalancing_status"], "BLOCKED"
        )

        self.assertFalse(result["action_executed"])
