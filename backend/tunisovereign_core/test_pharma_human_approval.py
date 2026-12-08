import os
import secrets

from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from agent.pharma_secure_agent import (
    decide_secure_anchor_request,
    run_secure_anchor_review,
)

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    StakeholderUser,
    OnChainZKReceipt,
)

from tunisovereign_core.test_pharma_anchor_binding import (
    TestPharmaAnchorBinding,
)


class TestPharmaHumanApproval(TestCase):

    def setUp(self):

        TestPharmaAnchorBinding.setUp(self)

        environment = patch.dict(
            os.environ,
            {
                "PHARMA_COMMITMENT_SECRET":
                secrets.token_hex(32)
            },
        )

        environment.start()
        self.addCleanup(environment.stop)

    execution = TestPharmaAnchorBinding.execution
    prepare = TestPharmaAnchorBinding.prepare

    def create_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def approve(self, request):

        return decide_secure_anchor_request(
            self.admin,
            request.pk,
            "APPROVE",
        )

    def test_real_human_approval(self):

        request = self.create_request()

        result = self.approve(request)

        request.refresh_from_db()

        self.assertEqual(request.status, "APPROVED")

        self.assertEqual(
            request.approved_by_id,
            self.admin.pk,
        )

        self.assertIsNotNone(request.approved_at)

        self.assertEqual(
            len(request.commitment_hash),
            66,
        )

        self.assertEqual(
            result["anchor_route"],
            "anchor_candidate",
        )

        self.assertFalse(result["action_executed"])

        self.assertIsNone(request.tx_hash)

    def test_human_rejection(self):

        request = self.create_request()

        result = decide_secure_anchor_request(
            self.admin,
            request.pk,
            "REJECT",
        )

        request.refresh_from_db()

        self.assertEqual(request.status, "REJECTED")
        self.assertEqual(result["anchor_route"], "blocked")
        self.assertFalse(result["action_executed"])

    def test_unauthorized_approval(self):

        request = self.create_request()

        user = StakeholderUser.objects.create_user(
            username="approval_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            decide_secure_anchor_request(
                user,
                request.pk,
                "APPROVE",
            )

        request.refresh_from_db()

        self.assertEqual(request.status, "PENDING")

    def test_inactive_admin_denied(self):

        request = self.create_request()

        self.admin.is_active = False

        self.admin.save(
            update_fields=["is_active"]
        )

        with self.assertRaises(PermissionError):
            self.approve(request)

    def test_invalid_decision_denied(self):

        request = self.create_request()

        with self.assertRaises(ValueError):

            decide_secure_anchor_request(
                self.admin,
                request.pk,
                "AUTOMATIC",
            )

        request.refresh_from_db()
        self.assertEqual(request.status, "PENDING")

    def test_double_approval_denied(self):

        request = self.create_request()

        self.approve(request)

        request.refresh_from_db()

        original_commitment = request.commitment_hash

        with self.assertRaises(ValueError):
            self.approve(request)

        request.refresh_from_db()

        self.assertEqual(
            request.commitment_hash,
            original_commitment,
        )

    def test_expired_batch_denied(self):

        request = self.create_request()

        self.batch.expiry_date = (
            timezone.localdate()
            - timedelta(days=1)
        )

        self.batch.save(
            update_fields=["expiry_date"]
        )

        with self.assertRaises(ValueError):
            self.approve(request)

        request.refresh_from_db()
        self.assertEqual(request.status, "PENDING")

    def test_changed_custody_denied(self):

        request = self.create_request()

        self.batch.current_node = self.destination

        self.batch.save(
            update_fields=["current_node"]
        )

        with self.assertRaises(ValueError):
            self.approve(request)

        request.refresh_from_db()
        self.assertEqual(request.status, "PENDING")

    def test_changed_agent_intent_denied(self):

        request = self.create_request()

        execution = request.agent_execution

        execution.parsed_intent_json = {
            "intent": "VERIFY_BATCH",
            "transfer_id": self.transfer.pk,
        }

        execution.save(
            update_fields=["parsed_intent_json"]
        )

        with self.assertRaises(PermissionError):
            self.approve(request)

        request.refresh_from_db()
        self.assertEqual(request.status, "PENDING")

    def test_persisted_approval_can_be_reviewed(self):

        request = self.create_request()

        first = self.approve(request)

        second = run_secure_anchor_review(
            self.admin,
            request.pk,
        )

        self.assertEqual(
            first["anchor_inspection"]["commitment_hash"],
            second["anchor_inspection"]["commitment_hash"],
        )

        self.assertFalse(second["action_executed"])

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )
