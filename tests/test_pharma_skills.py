"""
Unit tests for pharmaceutical agent skills.
"""

import unittest

from unittest.mock import patch

from agent.skills.pharma_skills import (
    GS1BarcodeAndLotVerifierSkill,
    ColdChainThermalDriftSkill,
    ZKBatchCustodyProverSkill,
)


class TestPharmaSkills(unittest.TestCase):

    def setUp(self):

        self.gs1 = GS1BarcodeAndLotVerifierSkill()
        self.thermal = ColdChainThermalDriftSkill()
        self.custody = ZKBatchCustodyProverSkill()

    def test_valid_gtin(self):

        self.assertTrue(
            self.gs1.validate_gtin("06130000123455")
        )

    def test_invalid_checksum(self):

        with self.assertRaises(ValueError):
            self.gs1.validate_gtin("06130000123456")

    def test_invalid_length(self):

        with self.assertRaises(ValueError):
            self.gs1.validate_gtin("123456")

    def test_non_numeric_gtin(self):

        with self.assertRaises(ValueError):
            self.gs1.validate_gtin("ABCDEFGHIJKLMN")

    def test_non_ascii_gtin(self):

        with self.assertRaises(ValueError):
            self.gs1.validate_gtin("١" * 14)

    def test_none_gtin(self):

        with self.assertRaises(ValueError):
            self.gs1.validate_gtin(None)

    def test_skill_names(self):

        self.assertEqual(
            self.gs1.skill_name,
            "GS1BarcodeAndLotVerifierSkill",
        )

        self.assertEqual(
            self.thermal.skill_name,
            "ColdChainThermalDriftSkill",
        )

        self.assertEqual(
            self.custody.skill_name,
            "ZKBatchCustodyProverSkill",
        )



import os
import sys
from pathlib import Path
from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import UUID

import django

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "backend"),
)

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings",
)

django.setup()


class TestPharmaSkillExecution(unittest.TestCase):

    def setUp(self):
        self.gs1 = GS1BarcodeAndLotVerifierSkill()
        self.thermal = ColdChainThermalDriftSkill()
        self.custody = ZKBatchCustodyProverSkill()

        self.gtin = "06130000123455"
        self.reference = "2026-01-01"

        self.node = SimpleNamespace(
            name="Test Pharmacy",
            governorate="Tunis",
        )

        self.batch = SimpleNamespace(
            pk=1,
            gtin=self.gtin,
            lot_number="TEST-LOT",
            expiry_date=date(2027, 1, 1),
            current_node=self.node,
        )

        self.transfer = SimpleNamespace(
            pk=10,
            batch_id=1,
            batch=self.batch,
            from_node_id=UUID(int=1),
            to_node_id=UUID(int=2),
            timestamp=datetime(
                2025, 12, 1,
                tzinfo=timezone.utc,
            ),
        )

    def verify_batch(self, batch, lot="TEST-LOT"):
        with patch(
            "tunisovereign_core.models.MedicineBatch.objects.filter"
        ) as query:
            query.return_value.select_related.return_value.first.return_value = batch

            return self.gs1.execute(
                self.gtin,
                lot,
                self.reference,
            )

    def test_gs1_registered_batch(self):
        result = self.verify_batch(self.batch)
        self.assertTrue(result["registered"])
        self.assertFalse(result["expired"])
        self.assertTrue(result["eligible_for_review"])
        self.assertFalse(
            result["cryptographic_authenticity_verified"]
        )

    def test_gs1_unknown_batch(self):
        result = self.verify_batch(None)
        self.assertEqual(result["status"], "UNKNOWN_BATCH")
        self.assertFalse(result["registered"])
        self.assertFalse(result["eligible_for_review"])

    def test_gs1_expired_batch(self):
        self.batch.expiry_date = date(2025, 12, 31)
        result = self.verify_batch(self.batch)
        self.assertTrue(result["expired"])
        self.assertFalse(result["eligible_for_review"])

    def test_gs1_expiry_boundary(self):
        self.batch.expiry_date = date(2026, 1, 1)
        result = self.verify_batch(self.batch)
        self.assertTrue(result["expired"])

    def test_gs1_invalid_lot(self):
        for lot in ("", " ", "X" * 33, None):
            with self.subTest(lot=lot):
                with self.assertRaises(ValueError):
                    self.verify_batch(self.batch, lot)

    def thermal_result(self, **changes):
        analysis = {
            "thermal_excursion": False,
            "is_detected_anomaly": False,
            "forecast_excursion_risk": False,
            "ml_anomaly": False,
        }

        analysis.update(changes)

        with patch(
            "tunisovereign_core.pharma_service.analyze_reading",
            return_value=analysis,
        ) as analyze:
            result = self.thermal.execute(42)
            analyze.assert_called_once_with(42)
            return result

    def test_thermal_critical(self):
        result = self.thermal_result(
            thermal_excursion=True,
        )
        self.assertEqual(result["severity"], "CRITICAL")
        self.assertTrue(result["human_review_required"])

    def test_thermal_detected_anomaly(self):
        result = self.thermal_result(
            is_detected_anomaly=True,
        )
        self.assertEqual(result["severity"], "MEDIUM")
        self.assertTrue(result["human_review_required"])

    def test_thermal_forecast_risk(self):
        result = self.thermal_result(
            forecast_excursion_risk=True,
        )
        self.assertEqual(result["severity"], "MEDIUM")
        self.assertTrue(result["human_review_required"])

    def test_thermal_insufficient_history(self):
        result = self.thermal_result(
            ml_anomaly=None,
        )
        self.assertEqual(result["severity"], "UNKNOWN")
        self.assertTrue(result["human_review_required"])

    def test_thermal_normal(self):
        result = self.thermal_result()
        self.assertEqual(result["severity"], "LOW")
        self.assertFalse(result["human_review_required"])

    def commitment(self, salt):
        with patch(
            "tunisovereign_core.models.CustodyTransfer.objects.select_related"
        ) as query:
            query.return_value.get.return_value = self.transfer

            result = self.custody.execute(
                10,
                salt=salt,
            )

            query.return_value.get.assert_called_once_with(
                pk=10,
            )

            return result

    def test_zk_deterministic_commitment(self):
        first = self.commitment("a" * 64)
        second = self.commitment("a" * 64)

        self.assertEqual(
            first["commitment_hash"],
            second["commitment_hash"],
        )

        self.assertEqual(
            len(first["commitment_hash"]),
            66,
        )

        self.assertTrue(
            first["commitment_hash"].startswith("0x")
        )

    def test_zk_different_salt(self):
        first = self.commitment("a" * 64)
        second = self.commitment("b" * 64)

        self.assertNotEqual(
            first["commitment_hash"],
            second["commitment_hash"],
        )

    def test_zk_privacy(self):
        result = self.commitment("a" * 64)

        self.assertEqual(
            set(result["public_inputs"]),
            {"schema", "commitment_hash"},
        )

        self.assertIn(
            "witness",
            result["private_material"],
        )

        self.assertNotIn(
            "salt",
            result["public_inputs"],
        )

        self.assertFalse(result["zk_proof_generated"])
        self.assertFalse(result["is_verified_on_chain"])
        self.assertIsNone(result["tx_hash"])
        self.assertIsNone(result["block_number"])

    def test_zk_invalid_salt(self):
        for salt in ("abc", "z" * 64, 123):
            with self.subTest(salt=salt):
                with self.assertRaises(ValueError):
                    self.commitment(salt)

    def test_zk_invalid_transfer(self):
        self.transfer.to_node_id = self.transfer.from_node_id

        with self.assertRaises(ValueError):
            self.commitment("a" * 64)


if __name__ == "__main__":
    unittest.main()
