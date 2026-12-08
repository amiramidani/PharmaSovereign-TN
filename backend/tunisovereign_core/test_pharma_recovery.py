from unittest.mock import patch, MagicMock

from django.test import TestCase

from tunisovereign_core.test_pharma_anchor_integration import (
    TestPharmaAnchorIntegration,
)

from tunisovereign_core.pharma_anchor_service import (
    approve_anchor_request,
    rebuild_approved_commitment,
)

from tunisovereign_core.pharma_recovery_service import (
    recover_anchor_request,
)

from tunisovereign_core.models import (
    OnChainZKReceipt,
)

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
)


class TestPharmaRecovery(TestCase):

    setUp = TestPharmaAnchorIntegration.setUp
    prepare = TestPharmaAnchorIntegration.prepare

    def approved_request(self):

        request = self.prepare()

        return approve_anchor_request(
            self.admin,
            request.pk,
        )

    def test_pending_request_denied(self):

        request = self.prepare()

        with self.assertRaises(PermissionError):

            recover_anchor_request(
                self.admin,
                request.pk,
            )

    def test_unauthorized_recovery_denied(self):

        request = self.approved_request()

        with self.assertRaises(PermissionError):

            recover_anchor_request(
                self.auditor,
                request.pk,
            )

    def test_missing_commitment_does_not_submit(self):

        request = self.approved_request()

        with patch(
            "tunisovereign_core.pharma_recovery_service."
            "PharmaBlockchainClient"
        ) as factory:

            client = factory.return_value
            client.recover_anchor.return_value = None

            result = recover_anchor_request(
                self.admin,
                request.pk,
            )

            client.anchor.assert_not_called()

        self.assertFalse(result["recovered"])

        self.assertFalse(
            result["transaction_submitted"]
        )

        request.refresh_from_db()

        self.assertEqual(request.status, "APPROVED")

        self.assertEqual(
            OnChainZKReceipt.objects.count(), 0
        )

    def test_wrong_chain_denied(self):

        request = self.approved_request()

        request.chain_id = 999

        request.save(
            update_fields=["chain_id"]
        )

        with patch(
            "tunisovereign_core.pharma_recovery_service."
            "PharmaBlockchainClient"
        ) as factory:

            factory.return_value.w3.eth.chain_id = 31337

            with self.assertRaises(ValueError):

                recover_anchor_request(
                    self.admin,
                    request.pk,
                )

    def test_ambiguous_events_denied(self):

        client = PharmaBlockchainClient.__new__(
            PharmaBlockchainClient
        )

        client.contract = MagicMock()

        client.is_anchored = MagicMock(
            return_value=True
        )

        client.verify_receipt = MagicMock()

        event_query = (
            client.contract.events
            .CustodyAnchored.return_value.get_logs
        )

        event_query.return_value = [{}, {}]

        with self.assertRaises(RuntimeError):

            client.recover_anchor(
                "0x" + "ab" * 32
            )

        client.verify_receipt.assert_not_called()

    def test_real_transaction_recovery_after_interruption(self):

        request = self.approved_request()

        commitment = rebuild_approved_commitment(
            request
        )

        client = PharmaBlockchainClient()

        initial_total = (
            client.contract.functions.totalAnchored().call()
        )

        self.assertFalse(
            client.is_anchored(commitment)
        )

        snapshot = client.w3.provider.make_request(
            "evm_snapshot", []
        )

        self.assertTrue(snapshot.get("result"))

        snapshot_id = snapshot["result"]

        try:

            # Blockchain transaction succeeds.
            # Simulate a backend interruption before
            # Django records the transaction receipt.

            submitted = client.anchor(commitment)

            request.refresh_from_db()

            self.assertEqual(
                request.status, "APPROVED"
            )

            self.assertIsNone(request.tx_hash)

            self.assertEqual(
                OnChainZKReceipt.objects.count(), 0
            )

            print(
                "[PASS] Interruption scenario reproduced"
            )

            # Recovery must never submit a new transaction.

            with patch.object(
                PharmaBlockchainClient,
                "anchor",
                side_effect=AssertionError(
                    "Unexpected duplicate transaction"
                ),
            ):

                recovered = recover_anchor_request(
                    self.admin,
                    request.pk,
                )

                repeated = recover_anchor_request(
                    self.admin,
                    request.pk,
                )

            self.assertTrue(recovered["recovered"])

            self.assertEqual(
                recovered["tx_hash"],
                submitted["tx_hash"],
            )

            self.assertEqual(
                recovered["receipt_id"],
                repeated["receipt_id"],
            )

            self.assertFalse(
                recovered["transaction_submitted"]
            )

            request.refresh_from_db()

            self.assertEqual(
                request.status, "ANCHORED"
            )

            self.assertEqual(
                request.tx_hash,
                submitted["tx_hash"],
            )

            self.assertEqual(
                OnChainZKReceipt.objects.count(), 1
            )

            total = (
                client.contract.functions
                .totalAnchored().call()
            )

            self.assertEqual(
                total, initial_total + 1
            )

            print("[PASS] Missing transaction hash recovered")
            print("[PASS] Original receipt persisted")
            print("[PASS] Recovery is idempotent")
            print("[PASS] No duplicate blockchain submission")

        finally:

            restored = client.w3.provider.make_request(
                "evm_revert",
                [snapshot_id],
            )

            self.assertIs(
                restored.get("result"), True
            )

        self.assertEqual(
            client.contract.functions.totalAnchored().call(),
            initial_total,
        )

        self.assertFalse(
            client.is_anchored(commitment)
        )

        print("[PASS] Anvil test state restored")
