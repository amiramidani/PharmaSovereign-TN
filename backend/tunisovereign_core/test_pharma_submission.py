import os
import secrets

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.db import connections, close_old_connections
from django.test import TransactionTestCase

from agent.pharma_secure_agent import (
    decide_secure_anchor_request,
    run_secure_anchor_review,
)

from tunisovereign_core.models import (
    StakeholderUser,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_submission_service import (
    reserve_anchor_submission,
)

from tunisovereign_core.test_pharma_anchor_binding import (
    TestPharmaAnchorBinding,
)


class TestPharmaSubmission(TransactionTestCase):

    execution = TestPharmaAnchorBinding.execution
    prepare = TestPharmaAnchorBinding.prepare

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

        # Existing reservation tests isolate concurrency
        # and authorization from pharmaceutical evidence.
        gate_patcher = patch(
            "tunisovereign_core.pharma_submission_service."
            "require_execution_evidence",
            return_value={"execution_allowed": True},
        )

        self.execution_gate = gate_patcher.start()
        self.addCleanup(gate_patcher.stop)

    def create_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def approved_request(self):

        request = self.create_request()

        decide_secure_anchor_request(
            self.admin,
            request.pk,
            "APPROVE",
        )

        request.refresh_from_db()

        return request

    def test_first_reservation_succeeds(self):

        request = self.approved_request()

        result = reserve_anchor_submission(
            self.admin,
            request.pk,
        )

        self.assertTrue(result["reserved"])

        self.assertFalse(
            result["transaction_submitted"]
        )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertIsNone(request.tx_hash)

    def test_duplicate_reservation_is_blocked(self):

        request = self.approved_request()

        first = reserve_anchor_submission(
            self.admin,
            request.pk,
        )

        second = reserve_anchor_submission(
            self.admin,
            request.pk,
        )

        self.assertTrue(first["reserved"])
        self.assertFalse(second["reserved"])

        self.assertTrue(
            second["requires_reconciliation"]
        )

    def test_pending_request_denied(self):

        request = self.create_request()

        with self.assertRaises(PermissionError):

            reserve_anchor_submission(
                self.admin,
                request.pk,
            )

        request.refresh_from_db()

        self.assertEqual(request.status, "PENDING")

    def test_rejected_request_denied(self):

        request = self.create_request()

        decide_secure_anchor_request(
            self.admin,
            request.pk,
            "REJECT",
        )

        with self.assertRaises(PermissionError):

            reserve_anchor_submission(
                self.admin,
                request.pk,
            )

    def test_unauthorized_user_denied(self):

        request = self.approved_request()

        user = StakeholderUser.objects.create_user(
            username="submission_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            reserve_anchor_submission(
                user,
                request.pk,
            )

    def test_reserved_request_routes_to_reconciliation(self):

        request = self.approved_request()

        reserve_anchor_submission(
            self.admin,
            request.pk,
        )

        result = run_secure_anchor_review(
            self.admin,
            request.pk,
        )

        self.assertEqual(
            result["anchor_route"],
            "reconciliation_required",
        )

        self.assertFalse(result["action_executed"])

    def test_concurrent_reservation_has_one_winner(self):

        request = self.approved_request()

        user_id = self.admin.pk
        request_id = request.pk

        barrier = Barrier(2, timeout=15)

        def worker():

            close_old_connections()

            try:

                user = StakeholderUser.objects.get(
                    pk=user_id
                )

                barrier.wait()

                return reserve_anchor_submission(
                    user,
                    request_id,
                )

            finally:

                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=2
        ) as pool:

            first = pool.submit(worker)
            second = pool.submit(worker)

            results = [
                first.result(timeout=30),
                second.result(timeout=30),
            ]

        winners = [
            item for item in results
            if item["reserved"]
        ]

        blocked = [
            item for item in results
            if not item["reserved"]
        ]

        self.assertEqual(len(winners), 1)
        self.assertEqual(len(blocked), 1)

        self.assertTrue(
            blocked[0]["requires_reconciliation"]
        )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertIsNone(request.tx_hash)

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

        print("[PASS] Two concurrent PostgreSQL connections")
        print("[PASS] Exactly one reservation winner")
        print("[PASS] Duplicate submission prevented")


    def test_execution_gate_called_before_reservation(self):

        request = self.approved_request()

        def verify_before_reservation(user, transfer_id):

            request.refresh_from_db()

            self.assertEqual(
                request.status,
                "APPROVED",
            )

            self.assertEqual(
                transfer_id,
                request.transfer_id,
            )

            self.assertIsNone(request.tx_hash)

            return {"execution_allowed": True}

        self.execution_gate.side_effect = (
            verify_before_reservation
        )

        result = reserve_anchor_submission(
            self.admin,
            request.pk,
        )

        self.assertTrue(result["reserved"])

        self.execution_gate.assert_called_once()


    def test_real_execution_gate_blocks_reservation(self):

        from tunisovereign_core.pharma_execution_gate import (
            ExecutionBlocked,
            require_execution_evidence,
        )

        request = self.approved_request()

        self.execution_gate.side_effect = (
            require_execution_evidence
        )

        with self.assertRaises(ExecutionBlocked):

            reserve_anchor_submission(
                self.admin,
                request.pk,
            )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "APPROVED",
        )

        self.assertIsNone(request.tx_hash)

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )


    def test_evidence_failure_preserves_request(self):

        request = self.approved_request()

        self.execution_gate.side_effect = RuntimeError(
            "Evidence service unavailable"
        )

        with self.assertRaises(RuntimeError):

            reserve_anchor_submission(
                self.admin,
                request.pk,
            )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "APPROVED",
        )

        self.assertIsNone(request.tx_hash)

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )


    def test_duplicate_does_not_repeat_execution_gate(self):

        request = self.approved_request()

        first = reserve_anchor_submission(
            self.admin,
            request.pk,
        )

        second = reserve_anchor_submission(
            self.admin,
            request.pk,
        )

        self.assertTrue(first["reserved"])
        self.assertFalse(second["reserved"])

        self.assertTrue(
            second["requires_reconciliation"]
        )

        self.execution_gate.assert_called_once()
