"""
Prepare training and validation ML datasets.
The final test set is reserved for final evaluation.
"""

from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.tunisovereign_core.pharma_features import (
    build_features,
    FEATURE_COLUMNS,
    WINDOW,
)

df = pd.read_csv(
    ROOT / "data/pharma_cold_chain.csv",
    dtype={"gtin": str},
    parse_dates=["timestamp"],
)

print("===== FEATURE ENGINEERING =====")

for split in ["train", "validation"]:

    subset = df[df["split"] == split].copy()

    features = build_features(subset)

    expected = (
        len(subset)
        - WINDOW * subset["lot_number"].nunique()
    )

    assert len(features) == expected

    assert features[FEATURE_COLUMNS].isna().sum().sum() == 0

    assert np.isfinite(
        features[FEATURE_COLUMNS].to_numpy()
    ).all()

    output = ROOT / "data" / f"features_{split}.csv"

    features.to_csv(output, index=False)

    print(f"\n===== {split.upper()} =====")
    print("Original rows:", len(subset))
    print("Prepared rows:", len(features))
    print("Removed warm-up rows:", len(subset) - len(features))
    print("ML features:", len(FEATURE_COLUMNS))
    print("Anomalies:", int(features["is_anomaly"].sum()))
    print("[PASS] Feature validation")
    print("Saved:", output)

print("\n===== FEATURE COLUMNS =====")

for col in FEATURE_COLUMNS:
    print("-", col)

print("\n===== FEATURE ENGINEERING SUCCESS =====")
