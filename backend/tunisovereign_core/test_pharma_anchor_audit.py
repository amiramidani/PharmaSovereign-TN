from unittest.mock import patch

from django.test import (
    TransactionTestCase,
    override_settings,
)

from rest_framework.test import APIClient

from rest_framework_simplejwt.tokens import (
    RefreshToken,
)

from tunisovereign_core.models import (
    CustodyAnchorAuditEvent,
    CustodyAnchorRequest,
    StakeholderUser,
)

from tunisovereign_core import (
    test_pharma_transaction as fixtures,
)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost"]
)
class TestPharmaAnchorAudit(TransactionTestCase):

    execution = fixtures.TestPharmaTransaction.execution
    prepare = fixtures.TestPharmaTransaction.prepare

    create_approved_request = (
        fixtures.TestPharmaTransaction
        .create_approved_request
    )

    BASE = "/api/v1/anchor-requests/"

    def setUp(self):

        fixtures.TestPharmaTransaction.setUp(self)

        self.client = self.client_for(self.admin)

    def client_for(self, user):

        client = APIClient()

        token = RefreshToken.for_user(
            user
        ).access_token

        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token}"
        )

        return client

    def action(self, request, name, data=None):

        return self.client.post(
            f"{self.BASE}{request.pk}/{name}/",
            {} if data is None else data,
            format="json",
        )

    def assert_audit_pair(
        self,
        operation,
        http_status,
        request_id,
    ):

        events = CustodyAnchorAuditEvent.objects.filter(
            operation=operation
        )

        self.assertEqual(events.count(), 2)

        started = events.get(phase="STARTED")
        finished = events.get(phase="FINISHED")

        self.assertEqual(
            started.correlation_id,
            finished.correlation_id,
        )

        self.assertEqual(
            started.actor_id,
            self.admin.pk,
        )

        self.assertEqual(
            finished.actor_id,
            self.admin.pk,
        )

        self.assertEqual(
            finished.request_id,
            request_id,
        )

        self.assertIsNone(started.http_status)

        self.assertEqual(
            finished.http_status,
            http_status,
        )

    def test_review_success_audited(self):

        request = self.create_approved_request()

        response = self.action(
            request,
            "review",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.content,
        )

        self.assert_audit_pair(
            "REVIEW", 200, request.pk
        )

    def test_blocked_submission_audited(self):

        request = self.create_approved_request()

        response = self.action(
            request,
            "submit",
        )

        self.assertEqual(
            response.status_code,
            403,
            response.content,
        )

        self.assert_audit_pair(
            "SUBMIT", 403, request.pk
        )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "APPROVED",
        )

        self.assertIsNone(request.tx_hash)

    def test_invalid_payload_audited(self):

        request = self.create_approved_request()

        response = self.action(
            request,
            "review",
            {"execution_allowed": True},
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assert_audit_pair(
            "REVIEW", 400, request.pk
        )

    def test_missing_request_audited(self):

        response = self.client.post(
            self.BASE + "999999/review/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            404,
        )

        self.assert_audit_pair(
            "REVIEW", 404, 999999
        )

    def test_unauthorized_role_denied(self):

        request = self.create_approved_request()

        user = StakeholderUser.objects.create_user(
            username="audit_pharmacist",
            role="PHARMACIST",
        )

        client = self.client_for(user)

        response = client.post(
            f"{self.BASE}{request.pk}/submit/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            403,
        )

        self.assertEqual(
            CustodyAnchorAuditEvent.objects.count(),
            0,
        )

    def test_service_failure_audited(self):

        request = self.create_approved_request()

        with patch(
            "tunisovereign_core.pharma_anchor_api."
            "run_secure_anchor_review",
            side_effect=RuntimeError(
                "PRIVATE_TEST_SECRET"
            ),
        ):

            response = self.action(
                request,
                "review",
            )

        self.assertEqual(
            response.status_code,
            503,
        )

        self.assertNotIn(
            b"PRIVATE_TEST_SECRET",
            response.content,
        )

        self.assert_audit_pair(
            "REVIEW", 503, request.pk
        )

    def test_audit_start_failure_blocks_service(self):

        request = self.create_approved_request()

        with patch(
            "tunisovereign_core.pharma_anchor_api."
            "begin_anchor_audit",
            side_effect=RuntimeError("Audit unavailable"),
        ):

            with patch(
                "tunisovereign_core.pharma_anchor_api."
                "run_secure_anchor_action"
            ) as executor:

                response = self.action(
                    request,
                    "submit",
                )

                executor.assert_not_called()

        self.assertEqual(
            response.status_code,
            503,
        )

    def test_audit_finish_failure_keeps_started_event(self):

        request = self.create_approved_request()

        with patch(
            "tunisovereign_core.pharma_anchor_api."
            "finish_anchor_audit",
            side_effect=RuntimeError("Audit interrupted"),
        ):

            response = self.action(
                request,
                "review",
            )

        self.assertEqual(
            response.status_code,
            503,
        )

        self.assertFalse(
            response.json()["automatic_retry_allowed"]
        )

        self.assertEqual(
            CustodyAnchorAuditEvent.objects.count(),
            1,
        )

        event = CustodyAnchorAuditEvent.objects.get()

        self.assertEqual(
            event.phase,
            "STARTED",
        )

    def test_creation_audit_links_request(self):

        existing = self.create_approved_request()

        response = self.client.post(
            self.BASE,
            {
                "transfer_id": existing.transfer_id,
                "agent_execution_id":
                    existing.agent_execution_id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.content,
        )

        self.assert_audit_pair(
            "CREATE", 200, existing.pk
        )

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            1,
        )

    def test_get_does_not_create_mutation_audit(self):

        response = self.client.get(self.BASE)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            CustodyAnchorAuditEvent.objects.count(),
            0,
        )
