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
            "DARJA_REST_INTAKE",
        )

        self.assertEqual(execution.mcp_tools_invoked, [])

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
