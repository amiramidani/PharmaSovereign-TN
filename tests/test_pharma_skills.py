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


if __name__ == "__main__":
    unittest.main()
