from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from .models import (
    AgentLoopExecution,
    StakeholderUser,
    PharmacyNode,
    CustodyTransfer,
    OnChainZKReceipt,
)


class PharmaDarjaAPITests(TestCase):

    url = "/api/v1/darja-intent/"

    def setUp(self):

        self.client = APIClient()

        self.node = PharmacyNode.objects.create(
            name="Test Tunis",
            governorate="Tunis",
            node_type="HOSPITAL_PHARMACY",
        )

        self.user = StakeholderUser.objects.create_user(
            username="darja_test",
            role="PHARMACIST",
            governorate="Tunis",
            pharmacy_node=self.node,
        )

        # Mock only external language/context dependencies.
        # The actual secure LangGraph service remains active.
        llm_patch = patch(
            "agent.pharma_agent.PharmaLLM.parse",
            side_effect=self.mock_llm_intent,
        )

        self.llm_mock = llm_patch.start()
        self.addCleanup(llm_patch.stop)

        context_patch = patch(
            "agent.pharma_secure_agent.AuthorizedContext.retrieve",
            return_value={
                "status": "CONTEXT_READY",
                "data": {
                    "total_stock": 25,
                    "stock_records": [],
                },
                "tools": ["test_stock_tool"],
                "synthetic": False,
                "as_of": None,
                "message": "Test context",
                "action_executed": False,
            },
        )

        self.context_mock = context_patch.start()
        self.addCleanup(context_patch.stop)

    def mock_llm_intent(self, text):

        intent = {
            "Choufli stock": "CHECK_STOCK",
            "transfert 50 unites": "REQUEST_TRANSFER",
            "Bonjour": "UNKNOWN",
        }.get(text, "UNKNOWN")

        return {
            "intent": intent,
            "governorates": [],
            "gtin": None,
            "lot_number": None,
            "quantity": (
                50 if intent == "REQUEST_TRANSFER"
                else None
            ),
            "requires_clarification": (
                intent != "CHECK_STOCK"
            ),
            "requires_human_review": (
                intent == "REQUEST_TRANSFER"
            ),
            "provider": "ollama",
            "model": "test-model",
            "action_executed": False,
        }

    def authenticate(self, user=None):

        token = str(AccessToken.for_user(user or self.user))

        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer " + token
        )

    def test_anonymous_rejected(self):

        r = self.client.post(
            self.url, {"text": "stock"}, format="json"
        )

        self.assertIn(r.status_code, (401, 403))

    def test_invalid_token(self):

        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer invalid"
        )

        r = self.client.post(
            self.url, {"text": "stock"}, format="json"
        )

        self.assertIn(r.status_code, (401, 403))

    def test_intent_persisted(self):

        self.authenticate()

        r = self.client.post(
            self.url,
            {"text": "Choufli stock"},
            format="json",
        )

        self.assertEqual(r.status_code, 201, r.data)

        execution = AgentLoopExecution.objects.get(
            pk=r.data["execution_id"]
        )

        self.assertEqual(
            execution.parsed_intent_json["intent"],
            "CHECK_STOCK",
        )

        self.assertEqual(
            execution.trigger_source,
            "PHARMA_AGENT_REST",
        )

        self.assertEqual(
            execution.mcp_tools_invoked,
            ["test_stock_tool"],
        )

        self.llm_mock.assert_called_once_with(
            "Choufli stock"
        )

        self.context_mock.assert_called_once()

        self.assertEqual(
            r.data["status"],
            "CONTEXT_READY",
        )

        self.assertNotEqual(
            r.data["status"],
            "INTAKE_ONLY",
        )

        self.assertFalse(r.data["action_executed"])

    def test_empty_text(self):

        self.authenticate()

        r = self.client.post(
            self.url, {"text": ""}, format="json"
        )

        self.assertEqual(r.status_code, 400)

        self.assertEqual(
            AgentLoopExecution.objects.count(), 0
        )

    def test_invalid_gtin(self):

        self.authenticate()

        r = self.client.post(
            self.url,
            {"text": "stock 00000009000019"},
            format="json",
        )

        self.assertEqual(r.status_code, 400)

    def test_outside_scope(self):

        self.authenticate()

        r = self.client.post(
            self.url,
            {"text": "stock Sfax"},
            format="json",
        )

        self.assertEqual(r.status_code, 403)

    def test_auditor_read_only(self):

        auditor = StakeholderUser.objects.create_user(
            username="darja_auditor",
            role="REGIONAL_AUDITOR",
            governorate="Tunis",
        )

        self.authenticate(auditor)

        r = self.client.post(
            self.url, {"text": "stock"}, format="json"
        )

        self.assertEqual(r.status_code, 403)

    def test_transfer_not_executed(self):

        self.authenticate()

        r = self.client.post(
            self.url,
            {"text": "transfert 50 unites"},
            format="json",
        )

        self.assertEqual(r.status_code, 201)

        self.assertFalse(r.data["action_executed"])

        self.assertEqual(CustodyTransfer.objects.count(), 0)
        self.assertEqual(OnChainZKReceipt.objects.count(), 0)

    def test_numeric_text_rejected(self):

        self.authenticate()

        r = self.client.post(
            self.url, {"text": 123}, format="json"
        )

        self.assertEqual(r.status_code, 400)

    def test_unknown_intent(self):

        self.authenticate()

        r = self.client.post(
            self.url,
            {"text": "Bonjour"},
            format="json",
        )

        self.assertEqual(r.status_code, 201)

        self.assertTrue(
            r.data["parsed_intent"]["requires_clarification"]
        )


    def test_llm_unavailable(self):

        self.authenticate()

        self.llm_mock.side_effect = TimeoutError(
            "Simulated Ollama outage"
        )

        response = self.client.post(
            self.url,
            {"text": "Choufli stock"},
            format="json",
        )

        self.assertEqual(response.status_code, 503)

        self.assertFalse(
            response.data["action_executed"]
        )

        self.assertEqual(
            CustodyTransfer.objects.count(), 0
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(), 0
        )
