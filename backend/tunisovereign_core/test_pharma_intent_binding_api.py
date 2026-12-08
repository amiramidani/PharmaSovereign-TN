from django.test import (
    TransactionTestCase,
    override_settings,
)

from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    CustodyAnchorAuditEvent,
    OnChainZKReceipt,
    StakeholderUser,
)

from tunisovereign_core import (
    test_pharma_intent_binding as fixtures,
)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost"]
)
class TestPharmaIntentBindingAPI(TransactionTestCase):

    URL = "/api/v1/anchor-requests/"

    execution = fixtures.TestPharmaIntentBinding.execution

    change_intent = (
        fixtures.TestPharmaIntentBinding.change_intent
    )

    def setUp(self):

        fixtures.TestPharmaIntentBinding.setUp(self)

        self.client = self.client_for(self.admin)

        self.payload = {
            "transfer_id": self.transfer.pk,
            "agent_execution_id": self.record.pk,
        }

    def client_for(self, user):

        client = APIClient()

        token = RefreshToken.for_user(user).access_token

        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

        return client

    def test_valid_binding_through_rest(self):

        response = self.client.post(
            self.URL,
            self.payload,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.content,
        )

        self.assertEqual(
            response.json()["status"],
            "PENDING",
        )

        self.record.refresh_from_db()

        intent = self.record.parsed_intent_json

        self.assertEqual(
            intent["transfer_id"],
            self.transfer.pk,
        )

        self.assertFalse(
            intent["requested_quantity_verified"]
        )

        self.assertFalse(
            intent["execution_allowed"]
        )

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            1,
        )

        self.assertEqual(
            CustodyAnchorAuditEvent.objects.filter(
                operation="CREATE"
            ).count(),
            2,
        )

    def test_repeated_binding_is_idempotent(self):

        first = self.client.post(
            self.URL,
            self.payload,
            format="json",
        )

        second = self.client.post(
            self.URL,
            self.payload,
            format="json",
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)

        self.assertEqual(
            first.json()["id"],
            second.json()["id"],
        )

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            1,
        )

    def test_mismatched_gtin_denied(self):

        self.change_intent(
            gtin="00000000000000"
        )

        response = self.client.post(
            self.URL,
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            0,
        )

        self.record.refresh_from_db()

        self.assertNotIn(
            "transfer_id",
            self.record.parsed_intent_json,
        )

    def test_synthetic_request_denied(self):

        self.change_intent(synthetic=True)

        response = self.client.post(
            self.URL,
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            0,
        )

    def test_non_admin_denied(self):

        pharmacist = StakeholderUser.objects.create_user(
            username="binding_api_pharmacist",
            role="PHARMACIST",
        )

        response = self.client_for(pharmacist).post(
            self.URL,
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            0,
        )

    def test_binding_does_not_execute_transfer(self):

        batch = self.transfer.batch

        original_node = batch.current_node_id

        response = self.client.post(
            self.URL,
            self.payload,
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        anchor_id = response.json()["id"]

        approved = self.client.post(
            f"{self.URL}{anchor_id}/approve/",
            {},
            format="json",
        )

        self.assertEqual(
            approved.status_code,
            200,
            approved.content,
        )

        submitted = self.client.post(
            f"{self.URL}{anchor_id}/submit/",
            {},
            format="json",
        )

        self.assertEqual(
            submitted.status_code,
            403,
            submitted.content,
        )

        anchor = CustodyAnchorRequest.objects.get(
            pk=anchor_id
        )

        self.assertEqual(
            anchor.status,
            "APPROVED",
        )

        self.assertIsNone(anchor.tx_hash)

        batch.refresh_from_db()

        self.assertEqual(
            batch.current_node_id,
            original_node,
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )
