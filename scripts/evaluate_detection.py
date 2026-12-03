"""
Compare cold-chain detection methods.
Validation data only.
"""

from pathlib import Path
import sys
import json

import numpy as np
import pandas as pd
import joblib
import sklearn

from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.tunisovereign_core.pharma_detection import (
    fixed_threshold,
    rolling_zscore_detection,
    hybrid_detection,
)

from backend.tunisovereign_core.pharma_features import (
    FEATURE_COLUMNS,
)

val = pd.read_csv(
    ROOT / "data/features_validation.csv",
    dtype={"gtin": str},
)

assert set(val["split"]) == {"validation"}
assert len(val) == 13916
assert val["is_anomaly"].sum() == 1170

saved = joblib.load(
    ROOT / "artifacts/pharma_isolation_forest.joblib"
)

assert saved["features"] == FEATURE_COLUMNS
assert saved["sklearn_version"] == sklearn.__version__

X = val[FEATURE_COLUMNS].to_numpy(dtype=float)
y = val["is_anomaly"].to_numpy()

ml_scores = -saved["model"].score_samples(X)

ml_pred = (
    ml_scores > saved["threshold"]
).astype(int)

results = []
predictions = {}


def evaluate(name, pred, threshold=None):

    tn, fp, fn, tp = confusion_matrix(
        y, pred, labels=[0, 1]
    ).ravel()

    row = {
        "method": name,
        "z_threshold": threshold,
        "precision": float(
            precision_score(y, pred, zero_division=0)
        ),
        "recall": float(
            recall_score(y, pred, zero_division=0)
        ),
        "f1_score": float(
            f1_score(y, pred, zero_division=0)
        ),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }

    results.append(row)
    predictions[(name, threshold)] = pred.copy()


# Individual methods
evaluate("Fixed threshold", fixed_threshold(val))
evaluate("IsolationForest", ml_pred)

# Statistical and hybrid configurations
for threshold in [2.0, 2.5, 3.0, 3.5, 4.0, 5.0]:

    z_pred = rolling_zscore_detection(
        val, threshold
    )

    evaluate(
        "Rolling Z-score",
        z_pred,
        threshold,
    )

    for mode in ["or", "and"]:

        pred = hybrid_detection(
            val,
            ml_pred,
            z_threshold=threshold,
            mode=mode,
        )

        # Never suppress thermal safety alerts.
        assert np.all(
            pred[fixed_threshold(val) == 1] == 1
        )

        evaluate(
            f"Hybrid {mode.upper()}",
            pred,
            threshold,
        )

ranking = pd.DataFrame(results).sort_values(
    ["f1_score", "recall", "precision"],
    ascending=False,
)

assert len(results) == 20

print("===== DETECTION COMPARISON =====")

print(
    ranking.round(4).to_string(index=False)
)

# Best configuration for each method.
best_rows = []

for method in ranking["method"].unique():

    candidates = [
        r for r in results
        if r["method"] == method
    ]

    best = max(
        candidates,
        key=lambda r: (
            r["f1_score"],
            r["recall"],
            r["precision"],
        ),
    )

    best_rows.append(best)

best_methods = pd.DataFrame(best_rows).sort_values(
    "f1_score", ascending=False
)

print("\n===== BEST METHOD CONFIGURATIONS =====")

print(
    best_methods.round(4).to_string(index=False)
)

# Detection performance by anomaly type.
details = []

for row in best_rows:

    pred = predictions[
        (row["method"], row["z_threshold"])
    ]

    for anomaly in sorted(
        val["anomaly_type"].unique()
    ):

        if anomaly == "normal":
            continue

        mask = val["anomaly_type"].eq(
            anomaly
        ).to_numpy()

        details.append({
            "method": row["method"],
            "anomaly_type": anomaly,
            "observations": int(mask.sum()),
            "detected": int(pred[mask].sum()),
            "recall": float(pred[mask].mean()),
        })

reports = ROOT / "reports"
reports.mkdir(exist_ok=True)

ranking.to_csv(
    reports / "detection_search.csv",
    index=False,
)

best_methods.to_csv(
    reports / "detection_comparison.csv",
    index=False,
)

pd.DataFrame(details).to_csv(
    reports / "detection_by_anomaly.csv",
    index=False,
)

best_overall = max(
    results,
    key=lambda r: (
        r["f1_score"],
        r["recall"],
        r["precision"],
    ),
)

with open(
    reports / "detection_validation.json",
    "w",
) as f:

    json.dump({
        "evaluation_split": "validation",
        "configurations_tested": len(results),
        "best_overall": best_overall,
        "best_by_method": best_rows,
    }, f, indent=4)

print("\n===== BEST OVERALL =====")
print(json.dumps(best_overall, indent=4))

print("\n[PASS] 20 configurations evaluated")
print("[PASS] Thermal safety alerts preserved")
print("[PASS] Final test data not used")
print("===== DETECTION EVALUATION SUCCESS =====")
