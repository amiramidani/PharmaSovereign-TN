import unittest

from unittest.mock import MagicMock, patch

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
)


class TestPharmaBlockchainSubmission(unittest.TestCase):

    def setUp(self):

        self.commitment = "0x" + "ab" * 32
        self.tx_hash = "0x" + "cd" * 32

        self.client = PharmaBlockchainClient.__new__(
            PharmaBlockchainClient
        )

        self.client.contract = MagicMock()

        self.client.sender = (
            "0x" + "11" * 20
        )

        self.functions = self.client.contract.functions

        self.functions.ANCHOR_ROLE.return_value.call.return_value = (
            bytes(32)
        )

        self.functions.hasRole.return_value.call.return_value = True

        self.client.is_anchored = MagicMock(
            return_value=False
        )

        self.client.verify_receipt = MagicMock(
            return_value={
                "tx_hash": self.tx_hash,
                "is_verified_on_chain": True,
            }
        )

        self.broadcast = (
            self.functions
            .anchorCustodyCommitment
            .return_value
            .transact
        )

        self.broadcast.return_value = bytes.fromhex(
            self.tx_hash[2:]
        )

    def test_submit_returns_transaction_hash(self):

        result = self.client.submit_anchor(
            self.commitment
        )

        self.assertEqual(result, self.tx_hash)

        self.broadcast.assert_called_once_with({
            "from": self.client.sender,
        })

    def test_submit_does_not_wait_for_receipt(self):

        self.client.submit_anchor(
            self.commitment
        )

        self.client.verify_receipt.assert_not_called()

    def test_missing_anchor_role_denied(self):

        self.functions.hasRole.return_value.call.return_value = False

        with self.assertRaises(PermissionError):

            self.client.submit_anchor(
                self.commitment
            )

        self.broadcast.assert_not_called()

    def test_duplicate_commitment_denied(self):

        self.client.is_anchored.return_value = True

        with self.assertRaises(ValueError):

            self.client.submit_anchor(
                self.commitment
            )

        self.broadcast.assert_not_called()

    def test_invalid_commitment_denied(self):

        with self.assertRaises(ValueError):

            self.client.submit_anchor(
                "invalid"
            )

        self.broadcast.assert_not_called()

    def test_broadcast_error_propagated(self):

        self.broadcast.side_effect = ConnectionError(
            "RPC unavailable"
        )

        with self.assertRaises(ConnectionError):

            self.client.submit_anchor(
                self.commitment
            )

        self.broadcast.assert_called_once()

        self.client.verify_receipt.assert_not_called()

    def test_legacy_anchor_interface_preserved(self):

        result = self.client.anchor(
            self.commitment
        )

        self.client.verify_receipt.assert_called_once_with(
            self.commitment,
            self.tx_hash,
        )

        self.assertTrue(
            result["is_verified_on_chain"]
        )

        self.broadcast.assert_called_once()

    def test_receipt_failure_does_not_retry_broadcast(self):

        self.client.verify_receipt.side_effect = TimeoutError(
            "Receipt not available"
        )

        with self.assertRaises(TimeoutError):

            self.client.anchor(
                self.commitment
            )

        self.broadcast.assert_called_once()


if __name__ == "__main__":
    unittest.main()
