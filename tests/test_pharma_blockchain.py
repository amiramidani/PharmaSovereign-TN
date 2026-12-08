import copy
import hashlib
import json
import unittest

from unittest.mock import MagicMock

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
    validate_commitment,
    verify_opening,
)


class TestPharmaBlockchain(unittest.TestCase):

    def setUp(self):

        self.private = {
            "witness": {
                "schema": "pharma-custody-v1",
                "transfer_id": 1,
                "batch_id": 2,
                "gtin": "00000009000018",
                "lot_number": "LOT-001",
                "from_node": "pharmacy-a",
                "to_node": "pharmacy-b",
                "timestamp": "2026-11-01T10:00:00+00:00",
            },
            "salt": "ab" * 32,
        }

        payload = json.dumps(
            self.private,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

        self.commitment = (
            "0x"
            + hashlib.sha256(
                payload.encode("utf-8")
            ).hexdigest()
        )

        self.client = PharmaBlockchainClient.__new__(
            PharmaBlockchainClient
        )

        self.client.w3 = MagicMock()
        self.client.contract = MagicMock()

        self.client.address = "contract-address"
        self.client.sender = "authorized-sender"

    def test_valid_commitment(self):

        result = validate_commitment(
            self.commitment
        )

        self.assertEqual(len(result), 32)

    def test_invalid_type(self):

        with self.assertRaises(ValueError):
            validate_commitment(None)

    def test_invalid_length(self):

        with self.assertRaises(ValueError):
            validate_commitment("0x1234")

    def test_invalid_hexadecimal(self):

        with self.assertRaises(ValueError):
            validate_commitment("0x" + "zz" * 32)

    def test_missing_prefix(self):

        with self.assertRaises(ValueError):
            validate_commitment("ab" * 32)

    def test_zero_commitment(self):

        with self.assertRaises(ValueError):
            validate_commitment("0x" + "00" * 32)

    def test_valid_opening(self):

        self.assertTrue(
            verify_opening(
                self.commitment,
                self.private,
            )
        )

    def test_tampered_lot(self):

        altered = copy.deepcopy(self.private)

        altered["witness"]["lot_number"] = "LOT-999"

        self.assertFalse(
            verify_opening(
                self.commitment,
                altered,
            )
        )

    def test_tampered_destination(self):

        altered = copy.deepcopy(self.private)

        altered["witness"]["to_node"] = "pharmacy-c"

        self.assertFalse(
            verify_opening(
                self.commitment,
                altered,
            )
        )

    def test_tampered_gtin(self):

        altered = copy.deepcopy(self.private)

        altered["witness"]["gtin"] = "00000009000025"

        self.assertFalse(
            verify_opening(
                self.commitment,
                altered,
            )
        )

    def test_different_salt(self):

        altered = copy.deepcopy(self.private)

        altered["salt"] = "cd" * 32

        self.assertFalse(
            verify_opening(
                self.commitment,
                altered,
            )
        )

    def test_invalid_salt(self):

        altered = copy.deepcopy(self.private)

        altered["salt"] = "invalid"

        with self.assertRaises(ValueError):
            verify_opening(
                self.commitment,
                altered,
            )

    def test_unauthorized_anchor(self):

        functions = self.client.contract.functions

        functions.hasRole.return_value.call.return_value = False

        with self.assertRaises(PermissionError):
            self.client.anchor(self.commitment)

        functions.anchorCustodyCommitment.assert_not_called()

    def test_duplicate_anchor(self):

        functions = self.client.contract.functions

        functions.hasRole.return_value.call.return_value = True

        functions.verifyCommitment.return_value.call.return_value = True

        with self.assertRaises(ValueError):
            self.client.anchor(self.commitment)

        functions.anchorCustodyCommitment.assert_not_called()

    def test_reverted_transaction(self):

        self.client.w3.eth.wait_for_transaction_receipt.return_value = {
            "status": 0,
        }

        with self.assertRaisesRegex(
            RuntimeError,
            "Transaction reverted",
        ):
            self.client.verify_receipt(
                self.commitment,
                "test-tx",
            )

    def test_wrong_receipt_destination(self):

        self.client.w3.eth.wait_for_transaction_receipt.return_value = {
            "status": 1,
            "to": "wrong-contract",
        }

        with self.assertRaisesRegex(
            RuntimeError,
            "Invalid receipt destination",
        ):
            self.client.verify_receipt(
                self.commitment,
                "test-tx",
            )

    def test_wrong_transaction_destination(self):

        self.client.w3.eth.wait_for_transaction_receipt.return_value = {
            "status": 1,
            "to": self.client.address,
        }

        self.client.w3.eth.get_transaction.return_value = {
            "to": "wrong-contract",
        }

        with self.assertRaisesRegex(
            RuntimeError,
            "Invalid transaction destination",
        ):
            self.client.verify_receipt(
                self.commitment,
                "test-tx",
            )

    def test_wrong_commitment_in_transaction(self):

        self.client.w3.eth.wait_for_transaction_receipt.return_value = {
            "status": 1,
            "to": self.client.address,
        }

        self.client.w3.eth.get_transaction.return_value = {
            "to": self.client.address,
            "input": b"test",
        }

        function = MagicMock()
        function.fn_name = "anchorCustodyCommitment"

        self.client.contract.decode_function_input.return_value = (
            function,
            {"commitmentHash": bytes(32)},
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Transaction commitment mismatch",
        ):
            self.client.verify_receipt(
                self.commitment,
                "test-tx",
            )


if __name__ == "__main__":
    unittest.main()
