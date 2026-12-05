"""
Administrative anchor REST integration tests.

Real JWT, Django services, LangGraph and PostgreSQL.
No real blockchain broadcast is authorized here.
"""

import secrets

from unittest.mock import patch

from django.test import (
    TransactionTestCase,
    override_settings,
)

from rest_framework.test import APIClient

from rest_framework_simplejwt.tokens import (
    RefreshToken,
)

from agent.pharma_checkpoint import (
    initialize_checkpoint_store,
)

from tunisovereign_core.models import (
    AgentLoopExecution,
    CustodyAnchorRequest,
    CustodyAnchorAuditEvent,
    OnChainZKReceipt,
    StakeholderUser,
)

from tunisovereign_core import (
    test_pharma_transaction as fixtures,
)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost"]
)
class TestPharmaAnchorAPI(TransactionTestCase):

    BASE = "/api/v1/anchor-requests/"

    execution = fixtures.TestPharmaTransaction.execution

    prepare = fixtures.TestPharmaTransaction.prepare

    create_approved_request = (
        fixtures.TestPharmaTransaction
        .create_approved_request
    )

    create_reserved_request = (
        fixtures.TestPharmaTransaction
        .create_reserved_request
    )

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

    def create_pending_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def action(self, request, name, data=None):

        return self.client.post(
            f"{self.BASE}{request.pk}/{name}/",
            {} if data is None else data,
            format="json",
        )

    def assert_status(self, response, expected):

        self.assertEqual(
            response.status_code,
            expected,
            response.content[:2000],
        )

    def rows(self, response):

        self.assert_status(response, 200)

        body = response.json()

        if isinstance(body, dict):

            return body["results"]

        return body

    def test_admin_list_and_retrieve(self):

        request = self.create_pending_request()

        rows = self.rows(
            self.client.get(self.BASE)
        )

        self.assertEqual(len(rows), 1)

        response = self.client.get(
            f"{self.BASE}{request.pk}/"
        )

        self.assert_status(response, 200)

        self.assertEqual(
            response.json()["status"],
            "PENDING",
        )

        self.assertEqual(
            response.json()["id"],
            request.pk,
        )

    def test_all_non_admin_roles_denied(self):

        request = self.create_pending_request()

        for role in (
            "PHARMACIST",
            "REGIONAL_AUDITOR",
            "AGENT_SERVICE",
        ):

            with self.subTest(role=role):

                user = StakeholderUser.objects.create_user(
                    username=f"rest_{role.lower()}",
                    role=role,
                )

                client = self.client_for(user)

                self.assert_status(
                    client.get(self.BASE),
                    403,
                )

                self.assert_status(
                    client.get(
                        f"{self.BASE}{request.pk}/"
                    ),
                    403,
                )

                self.assert_status(
                    client.post(
                        self.BASE,
                        {
                            "transfer_id":
                                request.transfer_id,
                            "agent_execution_id":
                                request.agent_execution_id,
                        },
                        format="json",
                    ),
                    403,
                )

                for operation in (
                    "review",
                    "start",
                    "approve",
                    "reject",
                    "resume",
                    "submit",
                    "monitor",
                ):

                    self.assert_status(
                        client.post(
                            f"{self.BASE}{request.pk}/"
                            f"{operation}/",
                            {},
                            format="json",
                        ),
                        403,
                    )

    def test_revoked_admin_token_denied(self):

        client = self.client_for(self.admin)

        self.admin.role = "PHARMACIST"

        self.admin.save(
            update_fields=["role"]
        )

        response = client.get(self.BASE)

        self.assert_status(response, 403)

    def test_inactive_admin_token_denied(self):

        client = self.client_for(self.admin)

        self.admin.is_active = False

        self.admin.save(
            update_fields=["is_active"]
        )

        response = client.get(self.BASE)

        self.assertIn(
            response.status_code,
            (401, 403),
        )

    def test_real_creation_and_idempotence(self):

        execution = AgentLoopExecution.objects.create(
            thread_id=secrets.token_hex(16),
            trigger_source="UNIT_TEST",
            darja_transcript="Synthetic REST test",
            parsed_intent_json={
                "intent": "REQUEST_TRANSFER",
                "transfer_id": self.transfer.pk,
            },
            mcp_tools_invoked=[],
            skills_executed=[],
            final_recommendation="Test only",
            confidence_score=0.0,
        )

        payload = {
            "transfer_id": self.transfer.pk,
            "agent_execution_id": execution.pk,
        }

        first = self.client.post(
            self.BASE,
            payload,
            format="json",
        )

        second = self.client.post(
            self.BASE,
            payload,
            format="json",
        )

        self.assert_status(first, 200)
        self.assert_status(second, 200)

        self.assertEqual(
            first.json()["id"],
            second.json()["id"],
        )

        self.assertEqual(
            first.json()["status"],
            "PENDING",
        )

        self.assertEqual(
            CustodyAnchorRequest.objects.count(),
            1,
        )

        self.assertEqual(
            CustodyAnchorAuditEvent.objects.filter(
                operation="CREATE"
            ).count(),
            4,
        )

    def test_creation_mass_assignment_denied(self):

        request = self.create_pending_request()

        response = self.client.post(
            self.BASE,
            {
                "transfer_id": request.transfer_id,
                "agent_execution_id":
                    request.agent_execution_id,
                "status": "ANCHORED",
                "approved_by_id": self.admin.pk,
            },
            format="json",
        )

        self.assert_status(response, 400)

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "PENDING",
        )

    def test_direct_update_and_deletion_denied(self):

        request = self.create_pending_request()

        url = f"{self.BASE}{request.pk}/"

        for method in ("put", "patch", "delete"):

            response = getattr(
                self.client,
                method,
            )(
                url,
                {"status": "ANCHORED"},
                format="json",
            )

            self.assert_status(response, 405)

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "PENDING",
        )

    def test_persistent_approval_workflow(self):

        initialize_checkpoint_store()

        request = self.create_pending_request()

        started = self.action(
            request,
            "start",
        )

        self.assert_status(started, 200)

        self.assertTrue(
            started.json()["result"][
                "workflow_suspended"
            ]
        )

        early_resume = self.action(
            request,
            "resume",
        )

        self.assert_status(
            early_resume,
            403,
        )

        approved = self.action(
            request,
            "approve",
        )

        self.assert_status(approved, 200)

        self.assertEqual(
            approved.json()["anchor_request"][
                "status"
            ],
            "APPROVED",
        )

        resumed = self.action(
            request,
            "resume",
        )

        self.assert_status(resumed, 200)

        self.assertFalse(
            resumed.json()["result"][
                "workflow_suspended"
            ]
        )

        self.assertEqual(
            resumed.json()["result"][
                "anchor_route"
            ],
            "anchor_candidate",
        )

        request.refresh_from_db()

        self.assertEqual(
            request.approved_by_id,
            self.admin.pk,
        )

        self.assertIsNone(request.tx_hash)

        with patch(
            "tunisovereign_core."
            "pharma_anchor_executor."
            "PharmaBlockchainClient"
        ) as blockchain:

            submitted = self.action(
                request,
                "submit",
            )

            self.assert_status(
                submitted,
                403,
            )

            blockchain.assert_not_called()

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "APPROVED",
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

        print("[PASS] Real HTTP approval workflow")
        print("[PASS] Persistent LangGraph interruption")
        print("[PASS] Persistent LangGraph resume")
        print("[PASS] Pharmaceutical gate preserved")

    def test_rejected_workflow_cannot_submit(self):

        initialize_checkpoint_store()

        request = self.create_pending_request()

        self.assert_status(
            self.action(request, "start"),
            200,
        )

        rejected = self.action(
            request,
            "reject",
        )

        self.assert_status(rejected, 200)

        resumed = self.action(
            request,
            "resume",
        )

        self.assert_status(resumed, 200)

        self.assertFalse(
            resumed.json()["result"][
                "workflow_suspended"
            ]
        )

        self.assert_status(
            self.action(request, "submit"),
            403,
        )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "REJECTED",
        )

        self.assertIsNone(request.tx_hash)

    def test_duplicate_approval_denied(self):

        request = self.create_pending_request()

        self.assert_status(
            self.action(request, "approve"),
            200,
        )

        repeated = self.action(
            request,
            "approve",
        )

        self.assertIn(
            repeated.status_code,
            (403, 409),
        )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "APPROVED",
        )

    def test_reserved_request_never_resubmitted(self):

        request = self.create_reserved_request()

        with patch(
            "tunisovereign_core."
            "pharma_anchor_executor."
            "PharmaBlockchainClient"
        ) as blockchain:

            response = self.action(
                request,
                "submit",
            )

            self.assert_status(response, 200)

            blockchain.assert_not_called()

        result = response.json()["result"]

        self.assertFalse(
            result["transaction_submitted"]
        )

        self.assertTrue(
            result["requires_reconciliation"]
        )

        self.assertFalse(
            result["automatic_retry_allowed"]
        )

    def test_unbound_reservation_monitoring(self):

        request = self.create_reserved_request()

        response = self.action(
            request,
            "monitor",
        )

        self.assert_status(response, 200)

        self.assertEqual(
            response.json()["result"][
                "transaction_state"
            ],
            "UNBOUND_RESERVATION",
        )

        self.assertFalse(
            response.json()["result"][
                "automatic_retry_allowed"
            ]
        )

    def test_public_response_filters_private_data(self):

        request = self.create_pending_request()

        with patch(
            "tunisovereign_core.pharma_anchor_api."
            "run_secure_anchor_review",
            return_value={
                "anchor_route":
                    "awaiting_approval",
                "action_executed": False,
                "private_material":
                    "PRIVATE_WITNESS_TEST",
                "salt":
                    "PRIVATE_SALT_TEST",
                "anchor_inspection": {
                    "secret": "INTERNAL_SECRET_TEST",
                },
            },
        ):

            response = self.action(
                request,
                "review",
            )

        self.assert_status(response, 200)

        for value in (
            b"PRIVATE_WITNESS_TEST",
            b"PRIVATE_SALT_TEST",
            b"INTERNAL_SECRET_TEST",
        ):

            self.assertNotIn(
                value,
                response.content,
            )

    def test_status_filter(self):

        request = self.create_pending_request()

        pending = self.rows(
            self.client.get(
                self.BASE + "?status=PENDING"
            )
        )

        self.assertEqual(len(pending), 1)

        approved = self.rows(
            self.client.get(
                self.BASE + "?status=APPROVED"
            )
        )

        self.assertEqual(len(approved), 0)

        self.assert_status(
            self.client.get(
                self.BASE + "?status=INVALID"
            ),
            400,
        )

        response = self.client.get(
            f"{self.BASE}{request.pk}/"
            "?status=APPROVED"
        )

        self.assert_status(response, 200)

    def test_oversized_identifier_denied(self):

        response = self.client.get(
            self.BASE
            + "9223372036854775808/"
        )

        self.assert_status(response, 404)

    def test_json_format_suffix(self):

        request = self.create_pending_request()

        response = self.client.post(
            f"{self.BASE}{request.pk}/review.json",
            {},
            format="json",
        )

        self.assert_status(response, 200)

    def test_malformed_json_denied(self):

        request = self.create_pending_request()

        response = self.client.generic(
            "POST",
            f"{self.BASE}{request.pk}/review/",
            data=b'{"invalid":',
            content_type="application/json",
        )

        self.assert_status(response, 400)

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "PENDING",
        )
