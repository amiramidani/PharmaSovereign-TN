import io
import json
import unittest

from unittest.mock import patch
from pydantic import ValidationError

from agent.pharma_llm import PharmaLLM


class TestPharmaLLM(unittest.TestCase):

    def parse(self, text, **changes):

        payload = {
            "intent": "VERIFY_BATCH",
            "governorates": [],
            "gtin": None,
            "lot_number": "LOT-002",
            "quantity": None,
            "requires_clarification": False,
        }

        payload.update(changes)

        response = {
            "message": {
                "content": json.dumps(payload)
            }
        }

        with patch(
            "urllib.request.urlopen",
            return_value=io.BytesIO(
                json.dumps(response).encode()
            ),
        ):
            return PharmaLLM().parse(text)

    def test_lot_is_not_gtin(self):
        result = self.parse(
            "Thabetli lot LOT-002",
            gtin="LOT-002",
        )

        self.assertIsNone(result["gtin"])
        self.assertEqual(
            result["lot_number"], "LOT-002"
        )
        self.assertFalse(
            result["requires_clarification"]
        )

    def test_valid_gtin(self):
        result = self.parse(
            "Verifier 00000090000010",
            gtin="00000090000010",
            lot_number=None,
        )

        self.assertEqual(
            result["gtin"], "00000090000010"
        )

    def test_invalid_checksum(self):
        result = self.parse(
            "Verifier 00000090000019",
            gtin="00000090000019",
            lot_number=None,
        )

        self.assertIsNone(result["gtin"])
        self.assertTrue(
            result["requires_clarification"]
        )

    def test_invented_gtin(self):
        result = self.parse(
            "Verifier LOT-002",
            gtin="00000090000010",
        )

        self.assertIsNone(result["gtin"])

    def test_invented_lot(self):
        result = self.parse(
            "Verifier LOT-002",
            lot_number="LOT-999",
        )

        self.assertIsNone(result["lot_number"])
        self.assertTrue(
            result["requires_clarification"]
        )

    def test_incomplete_transfer(self):
        result = self.parse(
            "Na9el 20 boites l Sfax",
            intent="REQUEST_TRANSFER",
            governorates=["Sfax"],
            quantity=20,
            lot_number=None,
        )

        self.assertTrue(
            result["requires_clarification"]
        )
        self.assertTrue(
            result["requires_human_review"]
        )
        self.assertFalse(result["action_executed"])

    def test_ambiguous_intent(self):
        result = self.parse(
            "Temperature et stock",
            intent="AMBIGUOUS",
            lot_number=None,
        )

        self.assertTrue(
            result["requires_clarification"]
        )

    def test_invalid_quantity(self):
        with self.assertRaises(ValidationError):
            self.parse(
                "Na9el -20 boites",
                intent="REQUEST_TRANSFER",
                quantity=-20,
            )

    def test_unknown_intent(self):
        result = self.parse(
            "Bonjour",
            intent="UNKNOWN",
            lot_number=None,
        )

        self.assertTrue(
            result["requires_clarification"]
        )

    def test_empty_request(self):
        with self.assertRaises(ValueError):
            PharmaLLM().parse("")

    def test_no_automatic_action(self):
        result = self.parse("Verifier LOT-002")

        self.assertFalse(result["action_executed"])
