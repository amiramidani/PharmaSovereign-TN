import os
import secrets

from unittest.mock import patch

from django.test import TransactionTestCase

from agent.pharma_anchor_resume import (
    run_anchor_approval_workflow,
    approval_config,
)

from agent.pharma_checkpoint import (
    initialize_checkpoint_store,
    pharma_checkpoint_store,
)

from agent.pharma_secure_agent import (
    decide_secure_anchor_request,
)

from tunisovereign_core.models import (
    StakeholderUser,
    OnChainZKReceipt,
)

from tunisovereign_core.test_pharma_anchor_binding import (
    TestPharmaAnchorBinding,
)


class TestPharmaAnchorResume(TransactionTestCase):

    execution = TestPharmaAnchorBinding.execution
    prepare = TestPharmaAnchorBinding.prepare

    def setUp(self):

        TestPharmaAnchorBinding.setUp(self)

        initialize_checkpoint_store()

        environment = patch.dict(
            os.environ,
            {
                "PHARMA_COMMITMENT_SECRET":
                secrets.token_hex(32)
            },
        )

        environment.start()
        self.addCleanup(environment.stop)

    def create_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def start(self, request):

        return run_anchor_approval_workflow(
            self.admin,
            request.pk,
        )

    def resume(self, request):

        return run_anchor_approval_workflow(
            self.admin,
            request.pk,
            resume=True,
        )

    def test_real_interrupt_saved_in_postgres(self):

        request = self.create_request()

        result = self.start(request)

        self.assertTrue(
            result["workflow_suspended"]
        )

        self.assertFalse(result["action_executed"])

        self.assertTrue(
            result.get("__interrupt__")
        )

        with pharma_checkpoint_store() as saver:

            saved = saver.get_tuple(
                approval_config(
                    self.admin.pk,
                    request.pk,
                )
            )

            self.assertIsNotNone(saved)

            self.assertEqual(
                saved.checkpoint["channel_values"][
                    "anchor_request_id"
                ],
                request.pk,
            )

    def test_resume_after_real_approval(self):

        request = self.create_request()

        self.start(request)

        decide_secure_anchor_request(
            self.admin,
            request.pk,
            "APPROVE",
        )

        result = self.resume(request)

        self.assertFalse(
            result["workflow_suspended"]
        )

        self.assertEqual(
            result["anchor_route"],
            "anchor_candidate",
        )

        self.assertIn(
            "HUMAN_DECISION_RECHECKED",
            result["trace"],
        )

        self.assertFalse(result["action_executed"])

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

    def test_resume_after_rejection(self):

        request = self.create_request()

        self.start(request)

        decide_secure_anchor_request(
            self.admin,
            request.pk,
            "REJECT",
        )

        result = self.resume(request)

        self.assertEqual(
            result["anchor_route"],
            "blocked",
        )

        self.assertFalse(
            result["workflow_suspended"]
        )

        self.assertFalse(result["action_executed"])

    def test_resume_without_approval_denied(self):

        request = self.create_request()

        self.start(request)

        with self.assertRaises(PermissionError):

            self.resume(request)

    def test_resume_without_checkpoint_denied(self):

        request = self.create_request()

        with self.assertRaises(ValueError):

            self.resume(request)

    def test_unauthorized_resume_denied(self):

        request = self.create_request()

        self.start(request)

        user = StakeholderUser.objects.create_user(
            username="resume_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            run_anchor_approval_workflow(
                user,
                request.pk,
                resume=True,
            )

    def test_revoked_admin_resume_denied(self):

        request = self.create_request()

        self.start(request)

        self.admin.is_active = False

        self.admin.save(
            update_fields=["is_active"]
        )

        with self.assertRaises(PermissionError):

            self.resume(request)

    def test_duplicate_start_denied(self):

        request = self.create_request()

        self.start(request)

        with self.assertRaises(ValueError):

            self.start(request)

    def test_completed_workflow_cannot_resume(self):

        request = self.create_request()

        self.start(request)

        decide_secure_anchor_request(
            self.admin,
            request.pk,
            "APPROVE",
        )

        self.resume(request)

        with self.assertRaises(ValueError):

            self.resume(request)
