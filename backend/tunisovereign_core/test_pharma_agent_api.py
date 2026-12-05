from unittest.mock import patch

from django.test import (
    TransactionTestCase,
    override_settings,
)

from rest_framework.test import APIClient

from rest_framework_simplejwt.tokens import RefreshToken

from tunisovereign_core.models import (
    AgentLoopExecution,
    CustodyAnchorRequest,
    CustodyTransfer,
    OnChainZKReceipt,
    PharmacyNode,
    StakeholderUser,
)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost"]
)
class TestPharmaAgentAPI(TransactionTestCase):

    URL = "/api/v1/pharma-agent/"

    MODULE = (
        "tunisovereign_core.pharma_agent_api."
    )

    def setUp(self):

        self.node = PharmacyNode.objects.create(
            name="Agent API test pharmacy",
            governorate="Tunis",
        )

        self.admin = StakeholderUser.objects.create_user(
            username="agent_api_admin",
            role="NATIONAL_ADMIN",
        )

        self.pharmacist = StakeholderUser.objects.create_user(
            username="agent_api_pharmacist",
            role="PHARMACIST",
            pharmacy_node=self.node,
            governorate="Tunis",
        )

        self.client = self.client_for(self.admin)

    def client_for(self, user):

        client = APIClient()

        token = RefreshToken.for_user(user).access_token

        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

        return client

    def agent_result(self):

        return {
            "parsed_intent": {
                "intent": "CHECK_STOCK",
                "governorates": ["Tunis"],
                "provider": "ollama",
                "model": "qwen2.5:3b",
            },
            "status": "CONTEXT_READY",
            "recommendation": "Stock consultation.",
            "mcp_tools_invoked": [
                "get_medicine_stock"
            ],
            "analysis": {},
            "policy": {
                "consultation_allowed": True,
                "execution_allowed": False,
            },
            "action_executed": False,
        }

    def test_anonymous_denied(self):

        response = APIClient().post(
            self.URL,
            {"text": "Stock Tunis"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    def test_execution_persisted(self):

        with patch(
            self.MODULE + "run_secure_agent",
            return_value=self.agent_result(),
        ) as runner:

            response = self.client.post(
                self.URL,
                {"text": "Stock Tunis"},
                format="json",
            )

            runner.assert_called_once()

        self.assertEqual(
            response.status_code,
            201,
            response.content,
        )

        execution = AgentLoopExecution.objects.get(
            pk=response.json()["execution_id"]
        )

        self.assertEqual(
            execution.trigger_source,
            "PHARMA_AGENT_REST",
        )

        self.assertEqual(
            execution.mcp_tools_invoked,
            ["get_medicine_stock"],
        )

        self.assertFalse(
            response.json()["action_executed"]
        )

    def test_invalid_inputs_denied(self):

        cases = [
            {"text": 123},
            {"text": ""},
            {"text": "Stock", "synthetic": "true"},
            {"text": "Stock", "synthetic": True},
            {"text": "Stock", "transfer_id": 1},
            {"text": "Stock", "role": "NATIONAL_ADMIN"},
            {"text": "Stock", "enable_rebalancing": True},
        ]

        with patch(
            self.MODULE + "run_secure_agent"
        ) as runner:

            for payload in cases:

                with self.subTest(payload=payload):

                    response = self.client.post(
                        self.URL,
                        payload,
                        format="json",
                    )

                    self.assertEqual(
                        response.status_code,
                        400,
                        response.content,
                    )

            runner.assert_not_called()

    def test_pharmacist_simulation_denied(self):

        client = self.client_for(self.pharmacist)

        with patch(
            self.MODULE + "run_secure_agent"
        ) as runner:

            response = client.post(
                self.URL,
                {
                    "text": "Fama na9s fel dwa?",
                    "synthetic": True,
                    "as_of": "2026-01-01",
                },
                format="json",
            )

            runner.assert_not_called()

        self.assertEqual(response.status_code, 403)

    def test_simulation_explicitly_identified(self):

        with patch(
            self.MODULE + "run_secure_agent",
            return_value=self.agent_result(),
        ) as runner:

            response = self.client.post(
                self.URL,
                {
                    "text": "Stock Tunis",
                    "synthetic": True,
                    "as_of": "2026-01-01",
                },
                format="json",
            )

            self.assertTrue(
                runner.call_args.kwargs["synthetic"]
            )

        self.assertEqual(response.status_code, 201)

        self.assertTrue(response.json()["synthetic"])

    def test_transfer_never_automatically_executed(self):

        result = self.agent_result()

        result["parsed_intent"]["intent"] = (
            "REQUEST_TRANSFER"
        )

        result["status"] = "PENDING_HUMAN_REVIEW"

        with patch(
            self.MODULE + "run_secure_agent",
            return_value=result,
        ):

            response = self.client.post(
                self.URL,
                {"text": "Na9el dwa"},
                format="json",
            )

        self.assertEqual(response.status_code, 201)

        self.assertTrue(
            response.json()["requires_human_review"]
        )

        self.assertFalse(
            response.json()["action_executed"]
        )

        self.assertEqual(CustodyTransfer.objects.count(), 0)

        self.assertEqual(CustodyAnchorRequest.objects.count(), 0)

        self.assertEqual(OnChainZKReceipt.objects.count(), 0)

    def test_unavailable_llm(self):

        with patch(
            self.MODULE + "run_secure_agent",
            side_effect=ConnectionError(
                "PRIVATE_TEST_ERROR"
            ),
        ):

            response = self.client.post(
                self.URL,
                {"text": "Stock Tunis"},
                format="json",
            )

        self.assertEqual(response.status_code, 503)

        self.assertNotIn(
            b"PRIVATE_TEST_ERROR",
            response.content,
        )

        self.assertEqual(
            AgentLoopExecution.objects.count(),
            0,
        )

    def test_unexpected_execution_rejected(self):

        result = self.agent_result()

        result["action_executed"] = True

        with patch(
            self.MODULE + "run_secure_agent",
            return_value=result,
        ):

            response = self.client.post(
                self.URL,
                {"text": "Stock Tunis"},
                format="json",
            )

        self.assertEqual(response.status_code, 503)

        self.assertEqual(
            AgentLoopExecution.objects.count(),
            0,
        )
