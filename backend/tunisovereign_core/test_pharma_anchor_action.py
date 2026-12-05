from unittest.mock import patch

from django.test import TransactionTestCase

from agent.pharma_anchor_action import (
    run_secure_anchor_action,
)

from tunisovereign_core.models import (
    StakeholderUser,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_execution_gate import (
    ExecutionBlocked,
)

from tunisovereign_core import (
    test_pharma_transaction as fixtures,
)


MODULE = "agent.pharma_anchor_action."


class TestPharmaAnchorAction(TransactionTestCase):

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

    def create_pending_request(self):

        return self.prepare({
            "intent": "REQUEST_TRANSFER",
            "transfer_id": self.transfer.pk,
        })

    def test_pending_request_cannot_submit(self):

        request = self.create_pending_request()

        with patch(
            MODULE + "execute_anchor_submission"
        ) as executor:

            with self.assertRaises(PermissionError):

                run_secure_anchor_action(
                    self.admin,
                    request.pk,
                    action="SUBMIT",
                )

            executor.assert_not_called()

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "PENDING",
        )

    def test_approved_request_routes_to_executor(self):

        request = self.create_approved_request()

        with patch(
            MODULE + "execute_anchor_submission",
            return_value={
                "request_id": request.pk,
                "status": "SUBMITTED",
                "transaction_submitted": True,
                "action_executed": False,
            },
        ) as executor:

            result = run_secure_anchor_action(
                self.admin,
                request.pk,
                action="SUBMIT",
            )

            executor.assert_called_once_with(
                self.admin,
                request.pk,
            )

        self.assertEqual(
            result["review_route"],
            "anchor_candidate",
        )

        self.assertFalse(
            result["automatic_retry_allowed"]
        )

        self.assertFalse(
            result["action_executed"]
        )

    def test_real_gate_still_blocks_execution(self):

        request = self.create_approved_request()

        with patch(
            "tunisovereign_core."
            "pharma_anchor_executor."
            "PharmaBlockchainClient"
        ) as client:

            with self.assertRaises(ExecutionBlocked):

                run_secure_anchor_action(
                    self.admin,
                    request.pk,
                    action="SUBMIT",
                )

            client.assert_not_called()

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

    def test_reserved_request_cannot_resubmit(self):

        request = self.create_reserved_request()

        with patch(
            MODULE + "execute_anchor_submission"
        ) as executor:

            result = run_secure_anchor_action(
                self.admin,
                request.pk,
                action="SUBMIT",
            )

            executor.assert_not_called()

        self.assertFalse(
            result["transaction_submitted"]
        )

        self.assertTrue(
            result["requires_reconciliation"]
        )

    def test_monitor_routes_without_broadcast(self):

        request = self.create_reserved_request()

        with patch(
            MODULE + "monitor_anchor_transaction",
            return_value={
                "request_id": request.pk,
                "transaction_state":
                    "UNBOUND_RESERVATION",
                "transaction_submitted": False,
                "action_executed": False,
            },
        ) as monitor:

            with patch(
                MODULE + "execute_anchor_submission"
            ) as executor:

                result = run_secure_anchor_action(
                    self.admin,
                    request.pk,
                    action="MONITOR",
                )

                executor.assert_not_called()

            monitor.assert_called_once_with(
                self.admin,
                request.pk,
            )

        self.assertEqual(
            result["review_route"],
            "reconciliation_required",
        )

        self.assertFalse(
            result["transaction_submitted"]
        )

    def test_approved_request_cannot_monitor(self):

        request = self.create_approved_request()

        with patch(
            MODULE + "monitor_anchor_transaction"
        ) as monitor:

            with self.assertRaises(PermissionError):

                run_secure_anchor_action(
                    self.admin,
                    request.pk,
                    action="MONITOR",
                )

            monitor.assert_not_called()

    def test_unauthorized_user_denied(self):

        request = self.create_approved_request()

        user = StakeholderUser.objects.create_user(
            username="anchor_action_pharmacist",
            role="PHARMACIST",
        )

        with patch(
            MODULE + "run_secure_anchor_review"
        ) as review:

            with self.assertRaises(PermissionError):

                run_secure_anchor_action(
                    user,
                    request.pk,
                    action="SUBMIT",
                )

            review.assert_not_called()

    def test_implicit_or_invalid_action_denied(self):

        request = self.create_approved_request()

        for action in (
            None,
            "",
            "AUTO",
            "APPROVE",
            "RETRY",
            "submit",
        ):

            with self.subTest(action=action):

                with self.assertRaises(ValueError):

                    run_secure_anchor_action(
                        self.admin,
                        request.pk,
                        action=action,
                    )

    def test_invalid_request_identifier_denied(self):

        for request_id in (
            None,
            True,
            0,
            -1,
            "1",
        ):

            with self.subTest(request_id=request_id):

                with self.assertRaises(ValueError):

                    run_secure_anchor_action(
                        self.admin,
                        request_id,
                        action="SUBMIT",
                    )

    def test_unexpected_graph_action_denied(self):

        request = self.create_approved_request()

        with patch(
            MODULE + "run_secure_anchor_review",
            return_value={
                "anchor_route": "anchor_candidate",
                "action_executed": True,
            },
        ):

            with patch(
                MODULE + "execute_anchor_submission"
            ) as executor:

                with self.assertRaises(RuntimeError):

                    run_secure_anchor_action(
                        self.admin,
                        request.pk,
                        action="SUBMIT",
                    )

                executor.assert_not_called()
