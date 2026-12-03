"""
PharmaSovereign-TN - Week 2.
Transactional and idempotent inventory import.
"""

from pathlib import Path

import pandas as pd
import numpy as np

from django.db import transaction

from tunisovereign_core.models import (
    PharmacyNode,
    MedicineInventorySnapshot,
    MedicineBatch,
    ColdChainReading,
    AnomalyAndForecastEvent,
)

ROOT = Path.cwd()

df = pd.read_csv(
    ROOT / "data" / "pharma_inventory.csv",
    dtype={
        "gtin": str,
        "pharmacy_node_id": str,
    },
    parse_dates=["date"],
)

KEYS = [
    "pharmacy_node_id",
    "gtin",
    "date",
]

QUANTITIES = [
    "opening_stock",
    "received_quantity",
    "demand_quantity",
    "dispensed_quantity",
    "closing_stock",
]

assert len(df) == 109500
assert not df.isna().any().any()
assert not df.duplicated(KEYS).any()

values = df[QUANTITIES].to_numpy(dtype=float)

assert np.isfinite(values).all()
assert (values >= 0).all()
assert (values == np.floor(values)).all()

assert (
    df["dispensed_quantity"]
    <= df["demand_quantity"]
).all()

assert (
    df["dispensed_quantity"]
    <= df["opening_stock"]
    + df["received_quantity"]
).all()

assert (
    df["closing_stock"]
    == df["opening_stock"]
    + df["received_quantity"]
    - df["dispensed_quantity"]
).all()

assert df["is_synthetic"].eq(True).all()

nodes = {
    str(node.pk): node
    for node in PharmacyNode.objects.all()
}

assert set(df["pharmacy_node_id"]).issubset(nodes)

for row in df[
    [
        "pharmacy_node_id",
        "pharmacy_node",
        "governorate",
    ]
].drop_duplicates().itertuples(index=False):

    node = nodes[row.pharmacy_node_id]

    assert node.name == row.pharmacy_node
    assert node.governorate == row.governorate

print("[PASS] Dataset integrity verified")
print("[PASS] Existing pharmacy references verified")

with transaction.atomic():

    preserved = (
        MedicineBatch.objects.count(),
        ColdChainReading.objects.count(),
        AnomalyAndForecastEvent.objects.count(),
        PharmacyNode.objects.count(),
    )

    existing = {
        (
            str(obj.pharmacy_node_id),
            obj.gtin,
            obj.date,
        ): obj
        for obj in MedicineInventorySnapshot.objects.all()
    }

    before = len(existing)
    new_objects = []
    skipped = 0

    for row in df.itertuples(index=False):

        key = (
            row.pharmacy_node_id,
            row.gtin,
            row.date.date(),
        )

        quantities = {
            field: int(getattr(row, field))
            for field in QUANTITIES
        }

        if key in existing:

            obj = existing[key]

            assert obj.is_synthetic, (
                "Conflict with non-synthetic data"
            )

            for field, value in quantities.items():
                assert getattr(obj, field) == value, (
                    f"Existing inventory conflict: {key}"
                )

            skipped += 1
            continue

        new_objects.append(
            MedicineInventorySnapshot(
                pharmacy_node_id=row.pharmacy_node_id,
                gtin=row.gtin,
                date=row.date.date(),
                is_synthetic=True,
                **quantities,
            )
        )

    MedicineInventorySnapshot.objects.bulk_create(
        new_objects,
        batch_size=2000,
    )

    after = MedicineInventorySnapshot.objects.count()

    assert after == before + len(new_objects)
    assert len(new_objects) + skipped == len(df)

    assert preserved == (
        MedicineBatch.objects.count(),
        ColdChainReading.objects.count(),
        AnomalyAndForecastEvent.objects.count(),
        PharmacyNode.objects.count(),
    )

print("\n===== INVENTORY IMPORT SUMMARY =====")

print("Dataset observations:", len(df))
print("Previous snapshots:", before)
print("Created snapshots:", len(new_objects))
print("Existing identical snapshots:", skipped)
print("Total snapshots:", after)

print("\n[PASS] No duplicate records")
print("[PASS] Existing data preserved")
print("[PASS] Synthetic data identified")
print("[PASS] Transaction committed")
print("===== INVENTORY IMPORT SUCCESS =====")
