"""
PharmaSovereign-TN - Week 2
Scientific Machine Learning visualizations.
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

FIGURES.mkdir(parents=True, exist_ok=True)

plt.style.use("ggplot")

metrics = pd.read_csv(
    REPORTS / "final_detection_metrics.csv"
)

forecasting = pd.read_csv(
    REPORTS / "final_forecasting_metrics.csv"
)

details = pd.read_csv(
    REPORTS / "final_detection_by_anomaly.csv"
)

# 1. Detection performance comparison

ax = metrics.set_index("method")[
    ["precision", "recall", "f1_score"]
].plot(
    kind="bar",
    figsize=(12, 6),
    color=["#2563eb", "#059669", "#f59e0b"],
)

ax.set_title("PharmaSovereign-TN - Final Detection Performance")
ax.set_ylabel("Score")
ax.set_xlabel("Detection method")
ax.set_ylim(0, 1.08)

plt.xticks(rotation=20, ha="right")
plt.tight_layout()

plt.savefig(
    FIGURES / "01_detection_comparison.png",
    dpi=300,
)

plt.close()

# 2. Hybrid OR confusion matrix

row = metrics.loc[
    metrics["method"] == "Hybrid OR"
].iloc[0]

matrix = np.array([
    [row["tn"], row["fp"]],
    [row["fn"], row["tp"]],
], dtype=int)

fig, ax = plt.subplots(figsize=(7, 6))

image = ax.imshow(matrix, cmap="Blues")

for i in range(2):
    for j in range(2):
        ax.text(
            j, i, str(matrix[i, j]),
            ha="center",
            va="center",
            fontsize=16,
            color=(
                "white"
                if matrix[i, j] > matrix.max() / 2
                else "black"
            ),
        )

ax.set_xticks([0, 1], ["Normal", "Anomaly"])
ax.set_yticks([0, 1], ["Normal", "Anomaly"])

ax.set_xlabel("Predicted")
ax.set_ylabel("Actual")
ax.set_title("Hybrid OR - Test Confusion Matrix")

fig.colorbar(image)
fig.tight_layout()

fig.savefig(
    FIGURES / "02_confusion_matrix.png",
    dpi=300,
)

plt.close(fig)

# 3. Recall by anomaly type

pivot = details.pivot(
    index="anomaly_type",
    columns="method",
    values="recall",
)

ax = pivot[
    ["Fixed threshold", "IsolationForest", "Hybrid OR"]
].plot(
    kind="barh",
    figsize=(12, 7),
    color=["#64748b", "#2563eb", "#059669"],
)

ax.set_xlim(0, 1.05)
ax.set_xlabel("Recall")
ax.set_ylabel("Anomaly type")
ax.set_title("Detection by Pharmaceutical Anomaly Type")

plt.tight_layout()

plt.savefig(
    FIGURES / "03_anomaly_recall.png",
    dpi=300,
)

plt.close()

# 4. Thermal forecasting errors

forecasting = forecasting.sort_values(
    "horizon_minutes"
)

fig, ax = plt.subplots(figsize=(9, 5))

ax.plot(
    forecasting["horizon_minutes"],
    forecasting["mae"],
    marker="o",
    color="#2563eb",
    label="MAE",
)

ax.plot(
    forecasting["horizon_minutes"],
    forecasting["rmse"],
    marker="s",
    color="#f59e0b",
    label="RMSE",
)

ax.set_xticks([15, 30, 60])
ax.set_xlabel("Forecast horizon (minutes)")
ax.set_ylabel("Error (degrees Celsius)")
ax.set_title("Cold-Chain Forecasting Errors")
ax.legend()

fig.tight_layout()

fig.savefig(
    FIGURES / "04_forecasting_errors.png",
    dpi=300,
)

plt.close(fig)

print("===== FIGURES GENERATED =====")

for path in sorted(FIGURES.glob("*.png")):
    print(path.name)

print("===== SUCCESS =====")
