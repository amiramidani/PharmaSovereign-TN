from types import SimpleNamespace
from unittest.mock import patch

from django.test import TransactionTestCase

from web3.exceptions import TransactionNotFound

from tunisovereign_core.models import (
    StakeholderUser,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_anchor_service import (
    rebuild_approved_commitment,
)

from tunisovereign_core.pharma_transaction_monitor import (
    monitor_anchor_transaction,
)

from tunisovereign_core import (
    test_pharma_transaction as fixtures,
)


MODULE = (
    "tunisovereign_core.pharma_transaction_monitor."
)


class TestPharmaTransactionMonitor(TransactionTestCase):

    execution = fixtures.TestPharmaTransaction.execution
    prepare = fixtures.TestPharmaTransaction.prepare

    create_approved_request = (
        fixtures.TestPharmaTransaction.create_approved_request
    )

    create_reserved_request = (
        fixtures.TestPharmaTransaction.create_reserved_request
    )

    persist = fixtures.TestPharmaTransaction.persist

    def start_patch(self, target):

        patcher = patch(MODULE + target)

        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked

    def setUp(self):

        fixtures.TestPharmaTransaction.setUp(self)

        self.factory = self.start_patch(
            "PharmaBlockchainClient"
        )

        self.client = self.factory.return_value

        self.client.w3.eth.chain_id = 31338

        self.client.address = self.address

        self.reconcile = self.start_patch(
            "reconcile_anchor_receipt"
        )

        self.recover = self.start_patch(
            "recover_anchor_request"
        )

    def request_with_hash(self):

        request = self.create_reserved_request()

        self.persist(request)

        request.refresh_from_db()

        self.commitment = rebuild_approved_commitment(
            request
        )

        self.tx = {
            "hash": bytes.fromhex(self.tx_hash[2:]),
            "to": self.address,
            "input": "0x1234",
            "blockNumber": None,
        }

        self.client.w3.eth.get_transaction.return_value = (
            self.tx
        )

        self.client.contract.decode_function_input.return_value = (
            SimpleNamespace(
                fn_name="anchorCustodyCommitment",
            ),
            {
                "commitmentHash": bytes.fromhex(
                    self.commitment[2:]
                )
            },
        )

        return request

    def evaluate(self, request):

        result = monitor_anchor_transaction(
            self.admin,
            request.pk,
        )

        self.assertFalse(
            result["transaction_submitted"]
        )

        self.assertFalse(
            result["action_executed"]
        )

        self.assertFalse(
            result["automatic_retry_allowed"]
        )

        self.client.submit_anchor.assert_not_called()

        self.client.anchor.assert_not_called()

        return result

    def set_receipt(self, status):

        self.client.w3.eth.get_transaction_receipt.return_value = {
            "transactionHash": bytes.fromhex(
                self.tx_hash[2:]
            ),
            "status": status,
        }

    def test_pending_transaction(self):

        request = self.request_with_hash()

        self.client.w3.eth.get_transaction_receipt.side_effect = (
            TransactionNotFound("Pending")
        )

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "PENDING",
        )

        self.reconcile.assert_not_called()

    def test_unknown_transaction(self):

        request = self.request_with_hash()

        self.client.w3.eth.get_transaction_receipt.side_effect = (
            TransactionNotFound("Missing receipt")
        )

        self.client.w3.eth.get_transaction.side_effect = (
            TransactionNotFound("Missing transaction")
        )

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "TRANSACTION_UNKNOWN",
        )

        self.reconcile.assert_not_called()

    def test_mined_transaction_without_receipt(self):

        request = self.request_with_hash()

        self.tx["blockNumber"] = 12

        self.client.w3.eth.get_transaction_receipt.side_effect = (
            TransactionNotFound("Receipt unavailable")
        )

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "RECEIPT_UNAVAILABLE",
        )

    def test_reverted_transaction(self):

        request = self.request_with_hash()

        self.set_receipt(0)

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "REVERTED",
        )

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertEqual(
            OnChainZKReceipt.objects.count(),
            0,
        )

        self.reconcile.assert_not_called()

    def test_confirmed_transaction_reconciled(self):

        request = self.request_with_hash()

        self.set_receipt(1)

        def reconcile(user, request_id, tx_hash):

            request.status = "ANCHORED"

            request.save(
                update_fields=["status"]
            )

            return SimpleNamespace(pk=99)

        self.reconcile.side_effect = reconcile

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "CONFIRMED",
        )

        self.assertEqual(
            result["status"],
            "ANCHORED",
        )

        self.assertEqual(
            result["receipt_id"],
            99,
        )

        self.reconcile.assert_called_once_with(
            self.admin,
            request.pk,
            self.tx_hash,
        )

    def test_unbound_reservation(self):

        request = self.create_reserved_request()

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "UNBOUND_RESERVATION",
        )

        self.factory.assert_not_called()

    def bind_without_hash(self):

        request = self.create_reserved_request()

        request.chain_id = 31338
        request.contract_address = self.address

        request.save(
            update_fields=[
                "chain_id",
                "contract_address",
            ]
        )

        return request

    def test_missing_hash_without_recovery(self):

        request = self.bind_without_hash()

        self.recover.return_value = {
            "recovered": False,
        }

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "SUBMISSION_UNKNOWN",
        )

        self.assertIsNone(result["tx_hash"])

    def test_missing_hash_recovered(self):

        request = self.bind_without_hash()

        def recover(user, request_id):

            request.tx_hash = self.tx_hash
            request.status = "ANCHORED"

            request.save(
                update_fields=[
                    "tx_hash",
                    "status",
                ]
            )

            return {
                "recovered": True,
                "receipt_id": 99,
            }

        self.recover.side_effect = recover

        result = self.evaluate(request)

        self.assertEqual(
            result["transaction_state"],
            "CONFIRMED",
        )

        self.assertTrue(result["recovered"])

        self.assertEqual(
            result["tx_hash"],
            self.tx_hash,
        )

    def test_wrong_network_denied(self):

        request = self.request_with_hash()

        self.client.w3.eth.chain_id = 31337

        with self.assertRaises(ValueError):

            self.evaluate(request)

        self.client.w3.eth.get_transaction_receipt.assert_not_called()

    def test_wrong_commitment_denied(self):

        request = self.request_with_hash()

        self.client.w3.eth.get_transaction_receipt.side_effect = (
            TransactionNotFound("Pending")
        )

        self.client.contract.decode_function_input.return_value = (
            SimpleNamespace(
                fn_name="anchorCustodyCommitment"
            ),
            {
                "commitmentHash": bytes.fromhex(
                    "ff" * 32
                )
            },
        )

        with self.assertRaises(ValueError):

            self.evaluate(request)

        self.reconcile.assert_not_called()

    def test_unauthorized_user_denied(self):

        request = self.request_with_hash()

        user = StakeholderUser.objects.create_user(
            username="monitor_pharmacist",
            role="PHARMACIST",
        )

        with self.assertRaises(PermissionError):

            monitor_anchor_transaction(
                user,
                request.pk,
            )

        self.factory.assert_not_called()

    def test_rpc_failure_never_resubmits(self):

        request = self.request_with_hash()

        self.client.w3.eth.get_transaction_receipt.side_effect = (
            ConnectionError("RPC unavailable")
        )

        with self.assertRaises(ConnectionError):

            self.evaluate(request)

        request.refresh_from_db()

        self.assertEqual(
            request.status,
            "SUBMITTED",
        )

        self.assertEqual(
            request.tx_hash,
            self.tx_hash,
        )

        self.client.submit_anchor.assert_not_called()

    def test_approved_request_denied(self):

        request = self.create_approved_request()

        with self.assertRaises(PermissionError):

            self.evaluate(request)

        self.factory.assert_not_called()
