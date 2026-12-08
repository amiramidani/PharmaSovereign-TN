"""
End-to-end tests with real PostgreSQL and isolated Anvil.

Pharmaceutical authorization is mocked exclusively
for synthetic test fixtures.
"""

import os
from unittest.mock import patch

from django.test import TransactionTestCase
from web3 import Web3

from tunisovereign_core.models import (
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_anchor_service import (
    rebuild_approved_commitment,
)

from agent.pharma_anchor_action import (
    run_secure_anchor_action,
)

from tunisovereign_core.pharma_test_blockchain import (
    IsolatedPharmaBlockchainClient,
)

from tunisovereign_core import (
    test_pharma_transaction as fixtures,
)


class TestPharmaEndToEnd(TransactionTestCase):

    execution = fixtures.TestPharmaTransaction.execution
    prepare = fixtures.TestPharmaTransaction.prepare

    create_approved_request = (
        fixtures.TestPharmaTransaction.create_approved_request
    )

    def setUp(self):

        if os.environ.get(
            "PHARMA_RUN_ISOLATED_E2E"
        ) != "1":

            self.skipTest(
                "Explicit isolated integration test required"
            )

        fixtures.TestPharmaTransaction.setUp(self)

        self.client = (
            IsolatedPharmaBlockchainClient()
        )

        self.assertEqual(
            self.client.w3.eth.chain_id,
            31338,
        )

        self.initial_total = (
            self.client.contract.functions
            .totalAnchored().call()
        )

        self.assertEqual(
            self.initial_total,
            1,
        )

        snapshot = (
            self.client.w3.provider.make_request(
                "evm_snapshot", []
            )
        )

        self.assertTrue(snapshot.get("result"))

        self.snapshot_id = snapshot["result"]

        self.addCleanup(
            self.restore_test_chain
        )

        modules = (
            "pharma_anchor_executor",
            "pharma_transaction_monitor",
            "pharma_receipt_service",
            "pharma_recovery_service",
        )

        for module in modules:

            patcher = patch(
                "tunisovereign_core."
                + module
                + ".PharmaBlockchainClient",
                return_value=self.client,
            )

            patcher.start()
            self.addCleanup(patcher.stop)

        gates = (
            "pharma_submission_service",
            "pharma_anchor_executor",
        )

        for module in gates:

            patcher = patch(
                "tunisovereign_core."
                + module
                + ".require_execution_evidence",
                return_value={
                    "execution_allowed": True,
                    "test_only": True,
                },
            )

            patcher.start()
            self.addCleanup(patcher.stop)

    def restore_test_chain(self):

        self.assertEqual(
            self.client.w3.eth.chain_id,
            31338,
        )

        response = (
            self.client.w3.provider.make_request(
                "evm_revert",
                [self.snapshot_id],
            )
        )

        self.assertIs(
            response.get("result"),
            True,
        )

        total = (
            self.client.contract.functions
            .totalAnchored().call()
        )

        self.assertEqual(
            total,
            self.initial_total,
        )

        print(
            "[PASS] Isolated Anvil state restored"
        )

    def assert_single_new_commitment(
        self,
        commitment,
    ):

        self.assertTrue(
            self.client.is_anchored(commitment)
        )

        total = (
            self.client.contract.functions
            .totalAnchored().call()
        )

        self.assertEqual(
            total,
            self.initial_total + 1,
        )

    def assert_verified_receipt(
        self,
        request,
        commitment,
    ):

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "ANCHORED",
        )

        self.assertEqual(
            request.chain_id,
            31338,
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            1,
        )

        receipt = OnChainZKReceipt.objects.get(
            agent_execution_id=(
                request.agent_execution_id
            )
        )

        self.assertTrue(
            receipt.is_verified_on_chain
        )

        self.assertEqual(
            receipt.zk_commitment_hash,
            commitment,
        )

        self.assertEqual(
            receipt.tx_hash,
            request.tx_hash,
        )

        self.assertEqual(
            receipt.public_inputs_json["chain_id"],
            31338,
        )

        self.assertFalse(
            receipt.public_inputs_json[
                "zk_proof_generated"
            ]
        )

        token_id = int(
            commitment,
            16,
        )

        balance = (
            self.client.contract.functions
            .balanceOf(
                self.client.sender,
                token_id,
            ).call()
        )

        self.assertEqual(balance, 1)

        self.assert_single_new_commitment(
            commitment
        )

        print("[PASS] Real verified PostgreSQL receipt")
        print("[PASS] Real ERC-1155 certificate")
        print("[PASS] No duplicate commitment")

        return receipt

    def test_complete_secure_pipeline(self):

        request = self.create_approved_request()

        commitment = rebuild_approved_commitment(
            request
        )

        batch = request.transfer.batch

        original_node = batch.current_node_id

        self.assertFalse(
            self.client.is_anchored(commitment)
        )

        result = run_secure_anchor_action(
            self.admin,
            request.pk,
            action="SUBMIT",
        )

        self.assertTrue(
            result["transaction_submitted"]
        )

        self.assertFalse(
            result["action_executed"]
        )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertIsNotNone(
            request.tx_hash
        )

        self.assertEqual(
            request.tx_hash,
            result["tx_hash"],
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

        print("[PASS] Real blockchain transaction")
        print("[PASS] Durable transaction hash")

        duplicate = run_secure_anchor_action(
            self.admin,
            request.pk,
            action="SUBMIT",
        )

        self.assertFalse(
            duplicate["transaction_submitted"]
        )

        monitored = run_secure_anchor_action(
            self.admin,
            request.pk,
            action="MONITOR",
        )

        self.assertEqual(
            monitored["transaction_state"],
            "CONFIRMED",
        )

        self.assertFalse(
            monitored["action_executed"]
        )

        receipt = self.assert_verified_receipt(
            request,
            commitment,
        )

        repeated = run_secure_anchor_action(
            self.admin,
            request.pk,
            action="MONITOR",
        )

        self.assertEqual(
            repeated["receipt_id"],
            receipt.pk,
        )

        batch.refresh_from_db()

        self.assertEqual(
            batch.current_node_id,
            original_node,
        )

        print("[PASS] Idempotent reconciliation")
        print("[PASS] Physical custody unchanged")

    def test_recovery_after_real_broadcast(self):

        request = self.create_approved_request()

        commitment = rebuild_approved_commitment(
            request
        )

        batch = request.transfer.batch

        original_node = batch.current_node_id

        with patch(
            "tunisovereign_core."
            "pharma_anchor_executor."
            "persist_submission_hash",
            side_effect=RuntimeError(
                "Simulated persistence interruption"
            ),
        ):

            with self.assertRaisesRegex(
                RuntimeError,
                "Simulated persistence interruption",
            ):

                run_secure_anchor_action(
                    self.admin,
                    request.pk,
                    action="SUBMIT",
                )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertIsNone(
            request.tx_hash
        )

        self.assert_single_new_commitment(
            commitment
        )

        print("[PASS] Real broadcast before interruption")

        duplicate = run_secure_anchor_action(
            self.admin,
            request.pk,
            action="SUBMIT",
        )

        self.assertFalse(
            duplicate["transaction_submitted"]
        )

        recovered = run_secure_anchor_action(
            self.admin,
            request.pk,
            action="MONITOR",
        )

        self.assertEqual(
            recovered["transaction_state"],
            "CONFIRMED",
        )

        self.assertTrue(
            recovered["recovered"]
        )

        receipt = self.assert_verified_receipt(
            request,
            commitment,
        )

        repeated = run_secure_anchor_action(
            self.admin,
            request.pk,
            action="MONITOR",
        )

        self.assertEqual(
            repeated["receipt_id"],
            receipt.pk,
        )

        batch.refresh_from_db()

        self.assertEqual(
            batch.current_node_id,
            original_node,
        )

        print("[PASS] Missing hash recovered from Anvil")
        print("[PASS] No automatic resubmission")
        print("[PASS] Physical custody unchanged")
