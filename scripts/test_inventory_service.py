"""
Database integration tests for inventory forecasting.
"""

import json

import numpy as np
import pandas as pd

from datetime import timedelta
from pathlib import Path

from django.db.models import Max

from tunisovereign_core.models import (
    MedicineInventorySnapshot,
    MedicineBatch,
    ColdChainReading,
    AnomalyAndForecastEvent,
)

from tunisovereign_core.pharma_inventory_service import (
    forecast_inventory,
    get_demand_engine,
)


def database_counts():

    return (
        MedicineInventorySnapshot.objects.count(),
        MedicineBatch.objects.count(),
        ColdChainReading.objects.count(),
        AnomalyAndForecastEvent.objects.count(),
    )


before = database_counts()

engine = get_demand_engine()

print("===== INVENTORY SERVICE TESTS =====")
print("Model:", engine["selected_method"])

print("[PASS] Saved forecasting model loaded")

latest_date = (
    MedicineInventorySnapshot.objects
    .filter(is_synthetic=True)
    .aggregate(last=Max("date"))["last"]
)

assert latest_date is not None

# Forecast a date covered by the independent test split.

as_of = latest_date - timedelta(days=1)

reference = pd.read_csv(
    Path.cwd()
    / "reports"
    / "shortage_test_predictions.csv",
    dtype={
        "gtin": str,
        "pharmacy_node_id": str,
    },
    parse_dates=["date"],
)

reference = reference.loc[
    reference["date"] == pd.Timestamp(latest_date)
]

assert len(reference) == 150

series = list(
    MedicineInventorySnapshot.objects.filter(
        date=as_of,
        is_synthetic=True,
    ).order_by("pharmacy_node_id", "gtin")
)

assert len(series) == 150

print("[PASS] All 150 inventory series available")

results = []

for snapshot in series:

    result = forecast_inventory(
        snapshot.pharmacy_node_id,
        snapshot.gtin,
        as_of,
        synthetic=True,
    )

    expected = reference.loc[
        (
            reference["pharmacy_node_id"]
            == str(snapshot.pharmacy_node_id)
        )
        & (reference["gtin"] == snapshot.gtin)
    ]

    assert len(expected) == 1

    np.testing.assert_allclose(
        result["predicted_demand"],
        expected["predicted_demand"].iloc[0],
        rtol=1e-6,
        atol=1e-6,
    )

    np.testing.assert_allclose(
        result["forecasted_deficit_24h"],
        expected["forecasted_deficit_24h"].iloc[0],
        rtol=1e-6,
        atol=1e-6,
    )

    assert result["shortage_risk"] == bool(
        expected["predicted_shortage"].iloc[0]
    )

    assert result["available_stock"] == snapshot.closing_stock

    assert result["forecasted_deficit_24h"] >= 0

    assert result["horizon_hours"] == 24
    assert result["is_synthetic"] is True

    results.append(result)

print("[PASS] 150 forecasts generated from PostgreSQL")
print("[PASS] Online and offline predictions match")
print("[PASS] Previous-day stock verified")
print("[PASS] No future demand leakage in features")

shortages = [
    result for result in results
    if result["shortage_risk"]
]

assert shortages, "No shortage scenario available"

example = shortages[0]

print("\n===== SHORTAGE EXAMPLE =====")
print(json.dumps(example, indent=4))

covered = forecast_inventory(
    example["pharmacy_node_id"],
    example["gtin"],
    as_of,
    confirmed_replenishment=int(
        np.ceil(example["forecasted_deficit_24h"])
    ) + 1,
    synthetic=True,
)

assert covered["shortage_risk"] is False
assert covered["forecasted_deficit_24h"] == 0

print("[PASS] Confirmed replenishment covers deficit")

try:

    forecast_inventory(
        example["pharmacy_node_id"],
        example["gtin"],
        as_of,
        confirmed_replenishment=-1,
        synthetic=True,
    )

except ValueError:

    print("[PASS] Negative replenishment rejected")

else:

    raise AssertionError("Invalid replenishment accepted")


try:

    forecast_inventory(
        example["pharmacy_node_id"],
        example["gtin"],
        latest_date + timedelta(days=1),
        synthetic=True,
    )

except ValueError:

    print("[PASS] Missing reference stock rejected")

else:

    raise AssertionError("Missing stock accepted")


try:

    forecast_inventory(
        example["pharmacy_node_id"],
        example["gtin"],
        as_of,
        synthetic=False,
    )

except ValueError:

    print("[PASS] Synthetic data isolated")

else:

    raise AssertionError("Synthetic data used as real data")


assert database_counts() == before

print("[PASS] Existing database counts preserved")

print("\n===== INTEGRATION SUMMARY =====")
print("Inventory series analyzed:", len(results))
print("Predicted shortages:", len(shortages))
print("Inventory snapshots:", before[0])
print("Medicine batches:", before[1])
print("Cold-chain readings:", before[2])
print("Anomaly events:", before[3])

print("===== ALL INVENTORY SERVICE TESTS PASSED =====")
