from unittest.mock import MagicMock, patch

from django.test import TestCase

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_receipt_service import (
    reconcile_anchor_receipt,
)


MODULE = "tunisovereign_core.pharma_receipt_service"


class TestPharmaReceipts(TestCase):

    def setUp(self):

        self.user = MagicMock()

        self.request = MagicMock()

        self.request.status = (
            CustodyAnchorRequest.Status.APPROVED
        )

        self.request.agent_execution_id = 1
        self.request.contract_address = ""
        self.request.chain_id = None
        self.request.tx_hash = None

        self.commitment = "0x" + "ab" * 32
        self.tx_hash = "0x" + "cd" * 32

        self.result = {
            "commitment_hash": self.commitment,
            "tx_hash": self.tx_hash,
            "block_number": 100,
            "network_name": "Foundry-Anvil-Local",
            "contract_address": "0x" + "12" * 20,
            "chain_id": 31337,
            "token_id": "123",
            "is_verified_on_chain": True,
            "zk_proof_generated": False,
        }

        self.receipt = MagicMock()

        patches = {
            "admin": patch(MODULE + ".require_administrator"),
            "requests": patch(MODULE + ".CustodyAnchorRequest.objects"),
            "rebuild": patch(MODULE + ".rebuild_approved_commitment"),
            "client": patch(MODULE + ".PharmaBlockchainClient"),
            "receipts": patch(MODULE + ".OnChainZKReceipt.objects"),
        }

        for name, patcher in patches.items():
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)

        self.requests.select_for_update.return_value.get.return_value = (
            self.request
        )

        self.rebuild.return_value = self.commitment

        client = self.client.return_value
        client.address = self.result["contract_address"]
        client.w3.eth.chain_id = 31337
        client.verify_receipt.return_value = self.result

        self.receipts.get_or_create.return_value = (
            self.receipt,
            True,
        )

    def reconcile(self):

        return reconcile_anchor_receipt(
            self.user,
            1,
            self.tx_hash,
        )

    def test_valid_receipt(self):

        self.assertIs(self.reconcile(), self.receipt)

        self.assertEqual(
            self.request.status,
            CustodyAnchorRequest.Status.ANCHORED,
        )

        self.assertEqual(
            self.request.tx_hash,
            self.tx_hash,
        )

    def test_unauthorized_user(self):

        self.admin.side_effect = PermissionError()

        with self.assertRaises(PermissionError):
            self.reconcile()

        self.client.assert_not_called()

    def test_pending_request(self):

        self.request.status = (
            CustodyAnchorRequest.Status.PENDING
        )

        with self.assertRaises(PermissionError):
            self.reconcile()

        self.client.assert_not_called()

    def test_rejected_request(self):

        self.request.status = (
            CustodyAnchorRequest.Status.REJECTED
        )

        with self.assertRaises(PermissionError):
            self.reconcile()

    def test_unverified_receipt(self):

        self.result["is_verified_on_chain"] = False

        with self.assertRaises(ValueError):
            self.reconcile()

        self.receipts.get_or_create.assert_not_called()

    def test_wrong_commitment(self):

        self.result["commitment_hash"] = "0x" + "ee" * 32

        with self.assertRaises(ValueError):
            self.reconcile()

        self.receipts.get_or_create.assert_not_called()

    def test_wrong_chain(self):

        self.request.chain_id = 1

        with self.assertRaises(ValueError):
            self.reconcile()

    def test_wrong_contract(self):

        self.request.contract_address = "0x" + "99" * 20

        with self.assertRaises(ValueError):
            self.reconcile()

    def test_wrong_transaction(self):

        self.request.tx_hash = "0x" + "99" * 32

        with self.assertRaises(ValueError):
            self.reconcile()

    def test_blockchain_unavailable(self):

        self.client.return_value.verify_receipt.side_effect = (
            ConnectionError("Anvil unavailable")
        )

        with self.assertRaises(ConnectionError):
            self.reconcile()

        self.receipts.get_or_create.assert_not_called()
        self.request.save.assert_not_called()

    def test_no_private_material_in_receipt(self):

        self.reconcile()

        values = self.receipts.get_or_create.call_args.kwargs[
            "defaults"
        ]

        public = values["public_inputs_json"]

        self.assertNotIn("salt", public)
        self.assertNotIn("witness", public)
        self.assertNotIn("private_material", public)
        self.assertFalse(public["zk_proof_generated"])

    def test_existing_receipt_reused(self):

        self.reconcile()

        values = self.receipts.get_or_create.call_args.kwargs[
            "defaults"
        ]

        for field, value in values.items():
            setattr(self.receipt, field, value)

        self.receipts.get_or_create.return_value = (
            self.receipt,
            False,
        )

        self.assertIs(self.reconcile(), self.receipt)

    def test_conflicting_existing_receipt(self):

        self.receipts.get_or_create.return_value = (
            self.receipt,
            False,
        )

        self.receipt.zk_commitment_hash = "invalid"

        with self.assertRaises(ValueError):
            self.reconcile()

        self.request.save.assert_not_called()
