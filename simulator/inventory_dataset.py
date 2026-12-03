"""
PharmaSovereign-TN - Week 2
Reproducible synthetic pharmaceutical inventory dataset.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from tunisovereign_core.models import PharmacyNode


SEED = 42
DAYS = 730
N_MEDICINES = 30
ROOT = Path.cwd()

rng = np.random.default_rng(SEED)

dates = pd.date_range(
    start="2024-01-01",
    periods=DAYS,
    freq="D",
)


def make_gtin(number):
    body = f"0000000{number:06d}"

    checksum = sum(
        int(digit) * (3 if i % 2 == 0 else 1)
        for i, digit in enumerate(reversed(body))
    )

    return body + str((-checksum) % 10)


def valid_gtin(gtin):
    if len(gtin) != 14 or not gtin.isdigit():
        return False

    checksum = sum(
        int(digit) * (3 if i % 2 == 0 else 1)
        for i, digit in enumerate(reversed(gtin[:-1]))
    )

    return (-checksum) % 10 == int(gtin[-1])


def get_split(day):

    if day < 511:
        return "train"

    if day < 620:
        return "validation"

    return "test"


nodes = list(
    PharmacyNode.objects.order_by(
        "governorate", "name", "id"
    )
)

assert len(nodes) == 5, "Expected five pharmacy nodes"

medicines = [
    make_gtin(i)
    for i in range(900001, 900001 + N_MEDICINES)
]

assert len(set(medicines)) == N_MEDICINES
assert all(valid_gtin(g) for g in medicines)

rows = []

for node in nodes:

    for gtin in medicines:

        base_demand = int(rng.integers(10, 65))

        if node.node_type == "PCT_DEPOT":
            base_demand *= 3

        stock = base_demand * 8
        reorder_point = base_demand * 4
        target_stock = base_demand * 10

        pending_orders = {}

        for day, date in enumerate(dates):

            opening_stock = stock

            received = pending_orders.pop(day, 0)

            seasonal_factor = (
                1.0
                + 0.20 * np.cos(
                    2 * np.pi * day / 365
                )
            )

            weekly_factor = (
                0.80 if date.weekday() >= 5 else 1.05
            )

            expected_demand = (
                base_demand
                * seasonal_factor
                * weekly_factor
            )

            if rng.random() < 0.04:
                expected_demand *= rng.uniform(1.8, 3.0)

            demand = int(
                rng.poisson(expected_demand)
            )

            available = opening_stock + received

            dispensed = min(demand, available)

            closing_stock = available - dispensed

            unmet_demand = demand - dispensed

            rows.append({
                "date": date.date().isoformat(),
                "pharmacy_node": node.name,
                "pharmacy_node_id": str(node.pk),
                "governorate": node.governorate,
                "gtin": gtin,
                "opening_stock": opening_stock,
                "received_quantity": received,
                "demand_quantity": demand,
                "dispensed_quantity": dispensed,
                "closing_stock": closing_stock,
                "unmet_demand": unmet_demand,
                "is_shortage": int(unmet_demand > 0),
                "is_synthetic": True,
                "split": get_split(day),
            })

            stock = closing_stock

            inventory_position = (
                stock + sum(pending_orders.values())
            )

            if inventory_position <= reorder_point:

                order_quantity = (
                    target_stock - inventory_position
                )

                lead_time = int(rng.integers(2, 6))

                # Simulated supplier delay.
                if rng.random() < 0.12:
                    lead_time += int(rng.integers(3, 8))

                delivery_day = day + lead_time

                pending_orders[delivery_day] = (
                    pending_orders.get(delivery_day, 0)
                    + order_quantity
                )


df = pd.DataFrame(rows)

df = df.sort_values([
    "pharmacy_node_id",
    "gtin",
    "date",
]).reset_index(drop=True)


# ================= VALIDATION =================

assert len(df) == 109500
assert df.isna().sum().sum() == 0

keys = [
    "pharmacy_node_id",
    "gtin",
    "date",
]

assert not df.duplicated(keys).any()

quantity_columns = [
    "opening_stock",
    "received_quantity",
    "demand_quantity",
    "dispensed_quantity",
    "closing_stock",
    "unmet_demand",
]

assert (df[quantity_columns] >= 0).all().all()

assert (
    df["dispensed_quantity"]
    <= df["demand_quantity"]
).all()

assert (
    df["dispensed_quantity"]
    <= df["opening_stock"] + df["received_quantity"]
).all()

assert (
    df["closing_stock"]
    == df["opening_stock"]
    + df["received_quantity"]
    - df["dispensed_quantity"]
).all()

assert (
    df["unmet_demand"]
    == df["demand_quantity"]
    - df["dispensed_quantity"]
).all()

assert (
    df["is_shortage"]
    == (df["unmet_demand"] > 0).astype(int)
).all()

groups = df.groupby([
    "pharmacy_node_id",
    "gtin",
])

assert groups.ngroups == 150
assert (groups.size() == DAYS).all()

previous_stock = groups["closing_stock"].shift(1)

mask = previous_stock.notna()

assert (
    df.loc[mask, "opening_stock"]
    == previous_stock[mask]
).all()

previous_date = groups["date"].shift(1)

date_gap = (
    pd.to_datetime(df["date"])
    - pd.to_datetime(previous_date)
).dt.days

assert (date_gap[previous_date.notna()] == 1).all()

assert df["gtin"].map(valid_gtin).all()
assert df["is_synthetic"].all()

expected_sizes = {
    "train": 76650,
    "validation": 16350,
    "test": 16500,
}

assert df["split"].value_counts().to_dict() == expected_sizes

train = df[df["split"] == "train"]
validation = df[df["split"] == "validation"]
test = df[df["split"] == "test"]

assert train["date"].max() < validation["date"].min()
assert validation["date"].max() < test["date"].min()

assert df["is_shortage"].nunique() == 2

print("===== INVENTORY DATASET VALIDATION =====")

print("[PASS] 109500 observations")
print("[PASS] No missing values")
print("[PASS] No duplicate records")
print("[PASS] Non-negative quantities")
print("[PASS] Stock balance verified")
print("[PASS] Stock continuity verified")
print("[PASS] Daily frequency verified")
print("[PASS] Valid GTIN checksums")
print("[PASS] Shortage labels verified")
print("[PASS] Chronological splits verified")
print("[PASS] Synthetic data identified")

print("\n===== DATASET SUMMARY =====")

print("Observations:", len(df))
print("Columns:", len(df.columns))
print("Medicines:", df["gtin"].nunique())
print("Pharmacies:", df["pharmacy_node_id"].nunique())
print("Governorates:", df["governorate"].nunique())
print("Days:", df["date"].nunique())
print("Inventory series:", groups.ngroups)

print("\n===== SPLIT DISTRIBUTION =====")
print(df["split"].value_counts().to_string())

print("\n===== STOCK STATISTICS =====")
print(df[quantity_columns].describe().round(2))

print("\n===== SHORTAGE DISTRIBUTION =====")

summary = df.groupby("split").agg(
    observations=("is_shortage", "size"),
    shortages=("is_shortage", "sum"),
    unmet_units=("unmet_demand", "sum"),
)

summary["shortage_rate_pct"] = (
    100 * summary["shortages"]
    / summary["observations"]
).round(4)

print(summary.to_string())

output = ROOT / "data" / "pharma_inventory.csv"

output.parent.mkdir(
    parents=True,
    exist_ok=True,
)

df.to_csv(output, index=False)

print("\nDataset saved:", output)
print("===== INVENTORY DATASET SUCCESS =====")
