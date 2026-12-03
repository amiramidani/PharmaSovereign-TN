"""
PharmaSovereign-TN - Week 2
Exploratory analysis of pharmaceutical inventory.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]

DATA = ROOT / "data" / "pharma_inventory.csv"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

REPORTS.mkdir(exist_ok=True)
FIGURES.mkdir(exist_ok=True)

df = pd.read_csv(
    DATA,
    dtype={
        "gtin": str,
        "pharmacy_node_id": str,
    },
    parse_dates=["date"],
)

assert len(df) == 109500
assert df.isna().sum().sum() == 0
assert df.shape[1] == 14

keys = [
    "pharmacy_node_id",
    "gtin",
    "date",
]

assert not df.duplicated(keys).any()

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


# Keep detailed test analysis for final evaluation.
eda = df[
    df["split"].isin(["train", "validation"])
].copy()

assert len(eda) == 93000

print("===== DATA QUALITY =====")
print("[PASS] Dataset dimensions")
print("[PASS] No missing values")
print("[PASS] No duplicate records")
print("[PASS] Stock balance")
print("[PASS] Shortage labels")
print("[PASS] Detailed test data excluded from EDA")


# 1. Descriptive statistics

quantity_columns = [
    "opening_stock",
    "received_quantity",
    "demand_quantity",
    "dispensed_quantity",
    "closing_stock",
    "unmet_demand",
]

statistics = (
    eda[quantity_columns]
    .describe()
    .round(4)
)

print("\n===== DESCRIPTIVE STATISTICS =====")
print(statistics.to_string())

statistics.to_csv(
    REPORTS / "inventory_statistics.csv"
)


# 2. Summary function

def summarize_inventory(frame, group_columns):

    summary = frame.groupby(
        group_columns
    ).agg(
        observations=("is_shortage", "size"),
        shortages=("is_shortage", "sum"),
        total_demand=("demand_quantity", "sum"),
        total_dispensed=("dispensed_quantity", "sum"),
        unmet_units=("unmet_demand", "sum"),
        average_stock=("closing_stock", "mean"),
    )

    summary["shortage_rate_pct"] = (
        100
        * summary["shortages"]
        / summary["observations"]
    )

    summary["service_level_pct"] = (
        100
        * summary["total_dispensed"]
        / summary["total_demand"].replace(0, np.nan)
    )

    return summary.round(4)


# 3. Regional statistics

regional = summarize_inventory(
    eda,
    ["governorate"],
)

print("\n===== REGIONAL INVENTORY =====")
print(regional.to_string())

regional.to_csv(
    REPORTS / "inventory_by_region.csv"
)


# 4. Pharmacy statistics

pharmacies = summarize_inventory(
    eda,
    ["pharmacy_node"],
)

print("\n===== PHARMACY INVENTORY =====")
print(pharmacies.to_string())

pharmacies.to_csv(
    REPORTS / "inventory_by_pharmacy.csv"
)


# 5. Medicine statistics

medicines = summarize_inventory(
    eda,
    ["gtin"],
).sort_values(
    "shortage_rate_pct",
    ascending=False,
)

print("\n===== TOP 10 MEDICINES AT RISK =====")
print(medicines.head(10).to_string())

medicines.to_csv(
    REPORTS / "inventory_by_medicine.csv"
)


# 6. Monthly evolution

eda["month"] = (
    eda["date"]
    .dt.to_period("M")
    .astype(str)
)

monthly = summarize_inventory(
    eda,
    ["month"],
)

monthly.to_csv(
    REPORTS / "inventory_monthly.csv"
)


# 7. Global indicators

total_demand = int(
    eda["demand_quantity"].sum()
)

total_dispensed = int(
    eda["dispensed_quantity"].sum()
)

total_unmet = int(
    eda["unmet_demand"].sum()
)

assert total_demand == (
    total_dispensed + total_unmet
)

print("\n===== GLOBAL INVENTORY KPI =====")

print("EDA observations:", len(eda))

print(
    "Shortage observations:",
    int(eda["is_shortage"].sum()),
)

print("Total demand:", total_demand)
print("Total dispensed:", total_dispensed)
print("Unmet demand:", total_unmet)

print(
    "Service level (%):",
    round(
        100 * total_dispensed / total_demand,
        4,
    ),
)

print(
    "Shortage rate (%):",
    round(
        100 * eda["is_shortage"].mean(),
        4,
    ),
)


# 8. Scientific figures

plt.style.use("seaborn-v0_8-whitegrid")

BLUE = "#2563EB"
RED = "#DC2626"
GREEN = "#059669"


def save_figure(fig, filename):

    fig.tight_layout()

    fig.savefig(
        FIGURES / filename,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)

    print("[PASS] Figure generated:", filename)


# Figure 1 - Regional shortage rate

fig, ax = plt.subplots(figsize=(10, 5))

regional["shortage_rate_pct"].sort_values().plot(
    kind="bar",
    ax=ax,
    color=BLUE,
)

ax.set_title("Pharmaceutical Shortage Rate by Region")
ax.set_xlabel("Governorate")
ax.set_ylabel("Shortage rate (%)")

ax.tick_params(axis="x", rotation=0)

save_figure(
    fig,
    "05_inventory_shortage_regions.png",
)


# Figure 2 - Medicines most exposed

fig, ax = plt.subplots(figsize=(11, 6))

medicines.head(10)[
    "shortage_rate_pct"
].sort_values().plot(
    kind="barh",
    ax=ax,
    color=RED,
)

ax.set_title("Top 10 Synthetic Medicines at Risk")
ax.set_xlabel("Shortage rate (%)")
ax.set_ylabel("Synthetic GTIN")

save_figure(
    fig,
    "06_inventory_medicines_at_risk.png",
)


# Figure 3 - Monthly shortage evolution

fig, ax = plt.subplots(figsize=(12, 5))

ax.plot(
    monthly.index,
    monthly["shortage_rate_pct"],
    color=RED,
    marker="o",
    linewidth=2,
)

ax.set_title("Monthly Pharmaceutical Shortage Rate")
ax.set_xlabel("Month")
ax.set_ylabel("Shortage rate (%)")

ax.tick_params(axis="x", rotation=45)

save_figure(
    fig,
    "07_inventory_monthly_shortages.png",
)


# Figure 4 - Demand and dispensation

fig, ax = plt.subplots(figsize=(12, 5))

ax.plot(
    monthly.index,
    monthly["total_demand"],
    color=BLUE,
    label="Demand",
    linewidth=2,
)

ax.plot(
    monthly.index,
    monthly["total_dispensed"],
    color=GREEN,
    label="Dispensed",
    linewidth=2,
)

ax.fill_between(
    monthly.index,
    monthly["total_dispensed"],
    monthly["total_demand"],
    color=RED,
    alpha=0.18,
    label="Unmet demand",
)

ax.set_title("Monthly Demand versus Dispensation")
ax.set_xlabel("Month")
ax.set_ylabel("Medicine units")

ax.tick_params(axis="x", rotation=45)
ax.legend()

save_figure(
    fig,
    "08_inventory_demand_supply.png",
)


# Figure 5 - Example inventory time series

risk_series = (
    eda.groupby(
        ["pharmacy_node_id", "gtin"]
    )["is_shortage"]
    .mean()
    .idxmax()
)

example = eda[
    (eda["pharmacy_node_id"] == risk_series[0])
    & (eda["gtin"] == risk_series[1])
].sort_values("date").tail(90)

fig, ax = plt.subplots(figsize=(13, 5))

ax.plot(
    example["date"],
    example["closing_stock"],
    label="Closing stock",
    color=BLUE,
)

ax.plot(
    example["date"],
    example["demand_quantity"],
    label="Daily demand",
    color=GREEN,
    alpha=0.8,
)

shortages = example[
    example["is_shortage"] == 1
]

ax.scatter(
    shortages["date"],
    shortages["closing_stock"],
    color=RED,
    label="Shortage",
    zorder=5,
)

ax.set_title(
    "Inventory Dynamics - High Risk Medicine Series"
)

ax.set_xlabel("Date")
ax.set_ylabel("Medicine units")

ax.legend()

save_figure(
    fig,
    "09_inventory_time_series.png",
)

print("\n[PASS] Inventory reports generated")
print("[PASS] Five inventory figures generated")
print("===== INVENTORY EDA SUCCESS =====")
