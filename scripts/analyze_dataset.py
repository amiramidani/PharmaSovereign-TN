"""
PharmaSovereign-TN - Week 2
Exploratory Data Analysis and dataset validation.
"""

from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]

df = pd.read_csv(
    ROOT / "data/pharma_cold_chain.csv",
    dtype={"gtin": str},
    parse_dates=["timestamp"],
)


# 1. GS1 checksum validation
def valid_gtin(code):
    if len(code) != 14 or not code.isdigit():
        return False

    total = sum(
        int(digit) * (3 if i % 2 == 0 else 1)
        for i, digit in enumerate(reversed(code[:-1]))
    )

    return (10 - total % 10) % 10 == int(code[-1])


# 2. Dataset quality
print("===== DATASET QUALITY =====")

assert df.shape == (100000, 9)
print("[PASS] Dataset dimensions")

assert df.isna().sum().sum() == 0
print("[PASS] No missing values")

assert not df.duplicated(
    ["lot_number", "timestamp"]
).any()
print("[PASS] No duplicate readings")

assert np.isfinite(df["temperature_c"]).all()
print("[PASS] Finite temperatures")

assert df["gtin"].map(valid_gtin).all()
print("[PASS] Valid GS1 checksum")

assert set(df["is_anomaly"].unique()) == {0, 1}

assert (
    df["is_anomaly"]
    == df["anomaly_type"].ne("normal").astype(int)
).all()

print("[PASS] Consistent anomaly labels")


# 3. Independent data splits
print("\n===== SPLIT VALIDATION =====")

expected = {
    "train": 70000,
    "validation": 14000,
    "test": 16000,
}

assert df.groupby("split").size().to_dict() == expected
print("[PASS] Correct split sizes")

assert df.groupby("lot_number")["split"].nunique().max() == 1
print("[PASS] Independent batch splits")

assert df["lot_number"].nunique() == 50
assert df.groupby("lot_number").size().eq(2000).all()
print("[PASS] Correct batch sizes")

ordered = df.sort_values(
    ["lot_number", "timestamp"]
)

intervals = ordered.groupby(
    "lot_number"
)["timestamp"].diff().dropna()

assert intervals.eq(pd.Timedelta(minutes=5)).all()
print("[PASS] Five-minute frequency")

assert df.loc[
    df["split"] == "train", "is_anomaly"
].sum() == 0

print("[PASS] Normal-only training data")


# 4. Exploratory analysis
# Final test data remains reserved for evaluation.
eda = df[df["split"] != "test"].copy()

summary = eda.groupby("split").agg(
    observations=("is_anomaly", "size"),
    anomalies=("is_anomaly", "sum"),
    batches=("lot_number", "nunique"),
)

summary["anomaly_rate_pct"] = (
    100 * summary["anomalies"]
    / summary["observations"]
).round(3)

print("\n===== DATA SUMMARY =====")
print(summary.to_string())


# 5. Anomaly distribution
distribution = pd.crosstab(
    eda["anomaly_type"], eda["split"]
)

print("\n===== ANOMALY DISTRIBUTION =====")
print(distribution.to_string())


# 6. Regional statistics
regions = eda.groupby("governorate").agg(
    observations=("temperature_c", "size"),
    mean_temp=("temperature_c", "mean"),
    min_temp=("temperature_c", "min"),
    max_temp=("temperature_c", "max"),
    anomalies=("is_anomaly", "sum"),
)

print("\n===== REGIONAL STATISTICS =====")
print(regions.round(3).to_string())


# 7. Fixed-temperature threshold comparison
eda["outside_range"] = (
    (eda["temperature_c"] < 2)
    | (eda["temperature_c"] > 8)
)

comparison = pd.crosstab(
    eda["is_anomaly"],
    eda["outside_range"]
)

print("\n===== THRESHOLD LIMITATIONS =====")
print(comparison.to_string())

hidden_anomalies = (
    (eda["is_anomaly"] == 1)
    & (~eda["outside_range"])
).sum()

print(
    "Anomalies inside the 2-8 C range:",
    hidden_anomalies
)


# 8. Save reports
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)

summary.to_csv(reports / "dataset_summary.csv")
distribution.to_csv(reports / "anomaly_distribution.csv")
regions.to_csv(reports / "regional_statistics.csv")
comparison.to_csv(reports / "thermal_excursions.csv")

print("\n===== EDA SUCCESS =====")
