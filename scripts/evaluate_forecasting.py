"""
Evaluate statistical thermal forecasting.
Validation split only.
"""

from pathlib import Path
import sys
import json

import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.tunisovereign_core.pharma_forecasting import (
    rolling_predictions,
    HORIZONS,
    WINDOW,
)

df = pd.read_csv(
    ROOT / "data/pharma_cold_chain.csv",
    dtype={"gtin": str},
    parse_dates=["timestamp"],
)

val = df[df["split"] == "validation"].copy()

assert len(val) == 14000

methods = [
    "persistence",
    "moving_average",
    "linear",
]

results = []
all_predictions = []

print("===== THERMAL FORECASTING =====")

for horizon in HORIZONS:

    frames = []

    for (gtin, lot), group in val.groupby(
        ["gtin", "lot_number"]
    ):

        group = group.sort_values("timestamp")

        intervals = group["timestamp"].diff().dropna()

        assert intervals.eq(
            pd.Timedelta(minutes=5)
        ).all()

        predictions = rolling_predictions(
            group["temperature_c"].to_numpy(),
            horizon=horizon,
        )

        expected = len(group) - WINDOW + 1 - horizon
        assert len(predictions) == expected

        predictions["gtin"] = gtin
        predictions["lot_number"] = lot
        predictions["horizon_minutes"] = horizon * 5

        predictions["origin_timestamp"] = (
            group["timestamp"]
            .iloc[WINDOW - 1:len(group) - horizon]
            .to_numpy()
        )

        frames.append(predictions)

    evaluation = pd.concat(
        frames, ignore_index=True
    )

    actual = evaluation["actual"]

    for method in methods:

        pred = evaluation[method]

        mae = mean_absolute_error(actual, pred)

        rmse = np.sqrt(
            mean_squared_error(actual, pred)
        )

        results.append({
            "method": method,
            "horizon_minutes": horizon * 5,
            "observations": len(evaluation),
            "mae": float(mae),
            "rmse": float(rmse),
        })

    all_predictions.append(evaluation)

ranking = pd.DataFrame(results).sort_values(
    ["horizon_minutes", "mae", "rmse"]
)

print(ranking.round(4).to_string(index=False))

best = ranking.groupby(
    "horizon_minutes", sort=True
).head(1)

print("\n===== BEST FORECAST BY HORIZON =====")
print(best.round(4).to_string(index=False))

reports = ROOT / "reports"
reports.mkdir(exist_ok=True)

ranking.to_csv(
    reports / "forecasting_comparison.csv",
    index=False,
)

pd.concat(
    all_predictions, ignore_index=True
).to_csv(
    reports / "forecasting_predictions.csv",
    index=False,
)

summary = {
    "evaluation_split": "validation",
    "selection_metric": "MAE",
    "window": WINDOW,
    "interval_minutes": 5,
    "best_by_horizon": best.to_dict(
        orient="records"
    ),
}

with open(
    reports / "forecasting_validation.json",
    "w",
) as f:
    json.dump(summary, f, indent=4)

assert len(results) == 9

print("\n[PASS] 9 forecasting configurations evaluated")
print("[PASS] Forecasts calculated separately per batch")
print("[PASS] Final test data not used")
print("===== FORECASTING SUCCESS =====")
