"""REST anomaly and ZK receipt security tests."""

from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
    AnomalyAndForecastEvent,
    AgentLoopExecution,
    OnChainZKReceipt,
)


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class PharmaAuditAPITests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.node_a = PharmacyNode.objects.create(
            name="Test Pharmacy Tunis",
            governorate="Tunis",
        )

        cls.node_b = PharmacyNode.objects.create(
            name="Test Pharmacy Sfax",
            governorate="Sfax",
        )

        cls.admin = StakeholderUser.objects.create_user(
            username="audit_admin",
            role="NATIONAL_ADMIN",
        )

        cls.agent = StakeholderUser.objects.create_user(
            username="audit_agent",
            role="AGENT_SERVICE",
        )

        cls.pharmacist = StakeholderUser.objects.create_user(
            username="audit_pharmacist",
            role="PHARMACIST",
            pharmacy_node=cls.node_a,
            governorate="Tunis",
        )

        cls.auditor = StakeholderUser.objects.create_user(
            username="audit_regional",
            role="REGIONAL_AUDITOR",
            governorate="Tunis",
        )

        cls.batch_a = MedicineBatch.objects.create(
            current_node=cls.node_a,
            gtin="00000090000010",
            lot_number="AUDIT-A",
            expiry_date=timezone.localdate() + timedelta(days=365),
            assigned_governorate="Tunis",
        )

        cls.batch_b = MedicineBatch.objects.create(
            current_node=cls.node_b,
            gtin="00000090000010",
            lot_number="AUDIT-B",
            expiry_date=timezone.localdate() + timedelta(days=365),
            assigned_governorate="Sfax",
        )

        cls.event_a = AnomalyAndForecastEvent.objects.create(
            batch=cls.batch_a,
            anomaly_type="THERMAL_EXCURSION",
            severity="CRITICAL",
            thermal_excursion=True,
        )

        cls.event_b = AnomalyAndForecastEvent.objects.create(
            batch=cls.batch_b,
            anomaly_type="THERMAL_DRIFT",
            severity="MEDIUM",
        )

        execution = AgentLoopExecution.objects.create(
            thread_id="test-audit-thread",
            trigger_source="UNIT_TEST",
            final_recommendation="Test only",
            confidence_score=0.0,
        )

        # Isolated test fixture, not a real blockchain receipt.

        cls.receipt = OnChainZKReceipt.objects.create(
            agent_execution=execution,
            zk_commitment_hash="0x" + "a" * 64,
            tx_hash="0x" + "b" * 64,
            block_number=1,
            network_name="TEST_ONLY",
            is_verified_on_chain=False,
        )

    def client_for(self, user):

        client = APIClient()

        token = RefreshToken.for_user(user).access_token

        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

        return client

    def rows(self, response):

        self.assertEqual(
            response.status_code,
            200,
            response.content[:1000],
        )

        body = response.json()

        return body["results"] if isinstance(body, dict) else body

    def test_anonymous_access(self):

        for endpoint in (
            "/api/v1/anomalies/",
            "/api/v1/zk-receipts/",
        ):

            response = APIClient().get(endpoint)

            self.assertIn(response.status_code, (401, 403))

    def test_admin_anomalies(self):

        client = self.client_for(self.admin)

        rows = self.rows(
            client.get("/api/v1/anomalies/")
        )

        self.assertEqual(len(rows), 2)

    def test_agent_anomalies(self):

        rows = self.rows(
            self.client_for(self.agent).get(
                "/api/v1/anomalies/"
            )
        )

        self.assertEqual(len(rows), 2)

    def test_pharmacist_scope(self):

        client = self.client_for(self.pharmacist)

        rows = self.rows(
            client.get("/api/v1/anomalies/")
        )

        self.assertEqual(
            {str(row["id"]) for row in rows},
            {str(self.event_a.pk)},
        )

    def test_regional_scope(self):

        rows = self.rows(
            self.client_for(self.auditor).get(
                "/api/v1/anomalies/"
            )
        )

        self.assertEqual(
            {str(row["id"]) for row in rows},
            {str(self.event_a.pk)},
        )

    def test_anomaly_filter(self):

        client = self.client_for(self.admin)

        rows = self.rows(
            client.get(
                "/api/v1/anomalies/",
                {"severity": "CRITICAL"},
            )
        )

        self.assertEqual(len(rows), 1)

        self.assertEqual(
            str(rows[0]["id"]),
            str(self.event_a.pk),
        )

    def test_filter_cannot_bypass_permissions(self):

        client = self.client_for(self.pharmacist)

        rows = self.rows(
            client.get(
                "/api/v1/anomalies/",
                {"governorate": "Sfax"},
            )
        )

        self.assertEqual(rows, [])

    def test_anomaly_detail_isolation(self):

        response = self.client_for(
            self.pharmacist
        ).get(
            f"/api/v1/anomalies/{self.event_b.pk}/"
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_filters(self):

        client = self.client_for(self.admin)

        for params in (
            {"batch": "INVALID"},
            {"severity": "INVALID"},
        ):

            response = client.get(
                "/api/v1/anomalies/",
                params,
            )

            self.assertEqual(response.status_code, 400)

    def test_anomalies_read_only(self):

        client = self.client_for(self.admin)

        response = client.post(
            "/api/v1/anomalies/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 405)

        response = client.delete(
            f"/api/v1/anomalies/{self.event_a.pk}/"
        )

        self.assertEqual(response.status_code, 405)

    def test_admin_receipts(self):

        rows = self.rows(
            self.client_for(self.admin).get(
                "/api/v1/zk-receipts/"
            )
        )

        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["is_verified_on_chain"])

    def test_agent_receipts(self):

        rows = self.rows(
            self.client_for(self.agent).get(
                "/api/v1/zk-receipts/"
            )
        )

        self.assertEqual(len(rows), 1)

    def test_restricted_receipt_access(self):

        for user in (self.pharmacist, self.auditor):

            client = self.client_for(user)

            response = client.get(
                "/api/v1/zk-receipts/"
            )

            self.assertEqual(response.status_code, 403)

            response = client.get(
                f"/api/v1/zk-receipts/{self.receipt.pk}/"
            )

            self.assertEqual(response.status_code, 403)

    def test_receipt_filter(self):

        client = self.client_for(self.admin)

        rows = self.rows(
            client.get(
                "/api/v1/zk-receipts/",
                {"verified": "true"},
            )
        )

        self.assertEqual(rows, [])

        rows = self.rows(
            client.get(
                "/api/v1/zk-receipts/",
                {"verified": "false"},
            )
        )

        self.assertEqual(len(rows), 1)

    def test_receipts_read_only(self):

        client = self.client_for(self.admin)

        response = client.post(
            "/api/v1/zk-receipts/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 405)

        response = client.patch(
            f"/api/v1/zk-receipts/{self.receipt.pk}/",
            {"is_verified_on_chain": True},
            format="json",
        )

        self.assertEqual(response.status_code, 405)

        response = client.delete(
            f"/api/v1/zk-receipts/{self.receipt.pk}/"
        )

        self.assertEqual(response.status_code, 405)

        self.receipt.refresh_from_db()

        self.assertFalse(
            self.receipt.is_verified_on_chain
        )
