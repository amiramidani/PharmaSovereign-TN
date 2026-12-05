from unittest.mock import patch

from django.test import TransactionTestCase

from tunisovereign_core.models import (
    StakeholderUser,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_anchor_executor import (
    execute_anchor_submission,
)

from tunisovereign_core.pharma_execution_gate import (
    ExecutionBlocked,
)

from tunisovereign_core import (
    test_pharma_transaction as fixtures,
)


class TestPharmaAnchorExecutor(TransactionTestCase):

    execution = fixtures.TestPharmaTransaction.execution
    prepare = fixtures.TestPharmaTransaction.prepare

    create_approved_request = (
        fixtures.TestPharmaTransaction.create_approved_request
    )

    def setUp(self):

        fixtures.TestPharmaTransaction.setUp(self)

        client_patcher = patch(
            "tunisovereign_core.pharma_anchor_executor."
            "PharmaBlockchainClient"
        )

        self.client_factory = client_patcher.start()
        self.addCleanup(client_patcher.stop)

        self.client = self.client_factory.return_value

        self.client.w3.eth.chain_id = 31338
        self.client.address = self.address

        self.client.submit_anchor.return_value = (
            self.tx_hash
        )

        first_gate = patch(
            "tunisovereign_core.pharma_submission_service."
            "require_execution_evidence",
            return_value={"execution_allowed": True},
        )

        self.first_gate = first_gate.start()
        self.addCleanup(first_gate.stop)

        final_gate = patch(
            "tunisovereign_core.pharma_anchor_executor."
            "require_execution_evidence",
            return_value={"execution_allowed": True},
        )

        self.final_gate = final_gate.start()
        self.addCleanup(final_gate.stop)

    def test_complete_submission_persists_hash(self):

        request = self.create_approved_request()

        result = execute_anchor_submission(
            self.admin,
            request.pk,
        )

        request.refresh_from_db()

        self.assertTrue(
            result["transaction_submitted"]
        )

        self.assertEqual(
            request.tx_hash,
            self.tx_hash,
        )

        self.assertEqual(request.status, "SUBMITTED")
        self.assertEqual(request.chain_id, 31338)

        self.assertTrue(
            result["requires_reconciliation"]
        )

        self.assertFalse(result["action_executed"])

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

        self.client.submit_anchor.assert_called_once()

    def test_network_bound_before_broadcast(self):

        request = self.create_approved_request()

        def inspect_before_broadcast(commitment):

            request.refresh_from_db()

            self.assertEqual(
                request.status,
                "SUBMITTED",
            )

            self.assertEqual(
                request.chain_id,
                31338,
            )

            self.assertEqual(
                request.contract_address,
                self.address,
            )

            self.assertIsNone(request.tx_hash)

            self.final_gate.assert_called_once()

            return self.tx_hash

        self.client.submit_anchor.side_effect = (
            inspect_before_broadcast
        )

        execute_anchor_submission(
            self.admin,
            request.pk,
        )

    def test_duplicate_execution_never_resubmits(self):

        request = self.create_approved_request()

        first = execute_anchor_submission(
            self.admin,
            request.pk,
        )

        second = execute_anchor_submission(
            self.admin,
            request.pk,
        )

        self.assertTrue(
            first["transaction_submitted"]
        )

        self.assertFalse(
            second["transaction_submitted"]
        )

        self.assertTrue(
            second["requires_reconciliation"]
        )

        self.client.submit_anchor.assert_called_once()

    def test_initial_gate_denial_prevents_broadcast(self):

        request = self.create_approved_request()

        self.first_gate.side_effect = ExecutionBlocked(
            "Evidence unavailable"
        )

        with self.assertRaises(ExecutionBlocked):

            execute_anchor_submission(
                self.admin,
                request.pk,
            )

        request.refresh_from_db()

        self.assertEqual(request.status, "APPROVED")

        self.client_factory.assert_not_called()

    def test_final_gate_denial_prevents_broadcast(self):

        request = self.create_approved_request()

        self.final_gate.side_effect = ExecutionBlocked(
            "Evidence changed"
        )

        with self.assertRaises(ExecutionBlocked):

            execute_anchor_submission(
                self.admin,
                request.pk,
            )

        request.refresh_from_db()

        self.assertEqual(request.status, "SUBMITTED")
        self.assertIsNone(request.tx_hash)

        self.client.submit_anchor.assert_not_called()

    def test_ambiguous_rpc_failure_never_retries(self):

        request = self.create_approved_request()

        self.client.submit_anchor.side_effect = (
            ConnectionError("RPC interrupted")
        )

        with self.assertRaises(ConnectionError):

            execute_anchor_submission(
                self.admin,
                request.pk,
            )

        request.refresh_from_db()

        self.assertEqual(request.status, "SUBMITTED")
        self.assertEqual(request.chain_id, 31338)
        self.assertIsNone(request.tx_hash)

        result = execute_anchor_submission(
            self.admin,
            request.pk,
        )

        self.assertTrue(
            result["requires_reconciliation"]
        )

        self.client.submit_anchor.assert_called_once()

    def test_persistence_failure_never_retries(self):

        request = self.create_approved_request()

        with patch(
            "tunisovereign_core.pharma_anchor_executor."
            "persist_submission_hash",
            side_effect=RuntimeError(
                "Persistence interrupted"
            ),
        ):

            with self.assertRaises(RuntimeError):

                execute_anchor_submission(
                    self.admin,
                    request.pk,
                )

        request.refresh_from_db()

        self.assertEqual(request.status, "SUBMITTED")
        self.assertIsNone(request.tx_hash)

        result = execute_anchor_submission(
            self.admin,
            request.pk,
        )

        self.assertTrue(
            result["requires_reconciliation"]
        )

        self.client.submit_anchor.assert_called_once()

    def test_wrong_network_prevents_broadcast(self):

        request = self.create_approved_request()

        request.chain_id = 31337

        request.save(
            update_fields=["chain_id"]
        )

        with self.assertRaises(ValueError):

            execute_anchor_submission(
                self.admin,
                request.pk,
            )

        self.client.submit_anchor.assert_not_called()

    def test_unauthorized_user_prevents_broadcast(self):

        request = self.create_approved_request()

        user = StakeholderUser.objects.create_user(
            username="executor_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            execute_anchor_submission(
                user,
                request.pk,
            )

        self.client_factory.assert_not_called()
