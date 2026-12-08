import csv
import runpy
from pathlib import Path

from django.test import TestCase

from tunisovereign_core.models import (
    PharmacyNode,
    MedicineBatch,
    MedicineInventorySnapshot,
    StakeholderUser,
)

ROOT = Path.cwd()


def seed_demo():
    runpy.run_path(
        str(ROOT / "scripts/seed_demo.py"),
        run_name="__main__",
    )


def import_inventory():
    runpy.run_path(
        str(ROOT / "scripts/import_inventory.py"),
        run_name="__main__",
    )


class PharmaBootstrapTests(TestCase):

    def test_seed_uses_canonical_csv_ids(self):

        seed_demo()

        with (ROOT / "data/pharma_inventory.csv").open(
            encoding="utf-8", newline=""
        ) as f:
            expected = {
                (
                    row["pharmacy_node_id"],
                    row["pharmacy_node"],
                    row["governorate"],
                )
                for row in csv.DictReader(f)
            }

        actual = {
            (str(node.pk), node.name, node.governorate)
            for node in PharmacyNode.objects.all()
        }

        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 5)

        print("[PASS] Canonical CSV identities")

    def test_seed_is_idempotent(self):

        seed_demo()

        before = (
            PharmacyNode.objects.count(),
            MedicineBatch.objects.count(),
            StakeholderUser.objects.count(),
        )

        seed_demo()

        after = (
            PharmacyNode.objects.count(),
            MedicineBatch.objects.count(),
            StakeholderUser.objects.count(),
        )

        self.assertEqual(before, after)
        self.assertEqual(after, (5, 5, 4))

        print("[PASS] Seed idempotence")

    def test_fresh_database_inventory_import(self):

        self.assertEqual(
            MedicineInventorySnapshot.objects.count(), 0
        )

        seed_demo()
        import_inventory()

        qs = MedicineInventorySnapshot.objects.all()

        self.assertEqual(qs.count(), 109500)

        self.assertEqual(
            qs.values("gtin").distinct().count(), 30
        )

        self.assertEqual(
            qs.values("pharmacy_node_id").distinct().count(), 5
        )

        self.assertFalse(
            qs.filter(is_synthetic=False).exists()
        )

        print("[PASS] Fresh database inventory import")

        import_inventory()

        self.assertEqual(qs.count(), 109500)

        print("[PASS] Inventory import idempotence")

    def test_conflicting_identity_is_rejected(self):

        node = PharmacyNode.objects.create(
            name="PCT Tunis",
            governorate="Tunis",
            node_type="PCT_DEPOT",
        )

        with self.assertRaises(ValueError):
            seed_demo()

        self.assertEqual(PharmacyNode.objects.count(), 1)

        self.assertTrue(
            PharmacyNode.objects.filter(pk=node.pk).exists()
        )

        print("[PASS] Existing identities protected")
