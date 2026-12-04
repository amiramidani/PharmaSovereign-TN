import unittest

from tunisovereign_core.pharma_darja import (
    DarjaPharmaIntentParserSkill,
)


class PharmaDarjaTests(unittest.TestCase):

    def setUp(self):
        self.skill = DarjaPharmaIntentParserSkill()

    def test_stock(self):
        r = self.skill.execute("Choufli stock mta3 dwa")
        self.assertEqual(r["intent"], "CHECK_STOCK")

    def test_shortage(self):
        r = self.skill.execute("Fama na9s fel dwa")
        self.assertEqual(r["intent"], "CHECK_SHORTAGE")

    def test_arabic(self):
        r = self.skill.execute("فمة نقص في الدواء")
        self.assertEqual(r["intent"], "CHECK_SHORTAGE")

    def test_french(self):
        r = self.skill.execute("Vérifier le stock")
        self.assertEqual(r["intent"], "CHECK_STOCK")

    def test_cold_chain(self):
        r = self.skill.execute("El temperature tal3et")
        self.assertEqual(r["intent"], "CHECK_COLD_CHAIN")

    def test_batch(self):
        r = self.skill.execute("Thabetli fel LOT-001")
        self.assertEqual(r["intent"], "VERIFY_BATCH")
        self.assertEqual(r["lot_number"], "LOT-001")

    def test_transfer(self):
        r = self.skill.execute(
            "Transfert 50 unites vers Sfax"
        )
        self.assertEqual(r["intent"], "REQUEST_TRANSFER")
        self.assertEqual(r["quantity"], 50)
        self.assertEqual(r["governorates"], ["Sfax"])
        self.assertFalse(r["action_executed"])
        self.assertTrue(r["requires_clarification"])

    def test_gtin(self):
        r = self.skill.execute(
            "stock 00000009000018"
        )
        self.assertEqual(r["gtin"], "00000009000018")

    def test_invalid_gtin(self):
        with self.assertRaises(ValueError):
            self.skill.execute("stock 00000009000019")

    def test_unknown(self):
        r = self.skill.execute("Bonjour")
        self.assertEqual(r["intent"], "UNKNOWN")
        self.assertTrue(r["requires_clarification"])

    def test_ambiguous(self):
        r = self.skill.execute("stock et transfert")
        self.assertEqual(r["intent"], "AMBIGUOUS")

    def test_empty(self):
        with self.assertRaises(ValueError):
            self.skill.execute(" ")

    def test_invalid_type(self):
        with self.assertRaises(ValueError):
            self.skill.execute(None)

    def test_long_text(self):
        with self.assertRaises(ValueError):
            self.skill.execute("a" * 2001)

    def test_zero_quantity(self):
        with self.assertRaises(ValueError):
            self.skill.execute("transfert 0 unites")

    def test_multiple_gtins(self):
        with self.assertRaises(ValueError):
            self.skill.execute(
                "stock 00000009000018 00000009000025"
            )

    def test_no_automatic_action(self):
        r = self.skill.execute("transfert 50 unites")
        self.assertFalse(r["action_executed"])
        self.assertTrue(r["requires_human_review"])


if __name__ == "__main__":
    unittest.main()
