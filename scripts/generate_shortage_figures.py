"""
PharmaSovereign-TN - Week 2
Final inventory forecasting and shortage visualizations.
"""

from pathlib import Path
import json

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

FIGURES.mkdir(parents=True, exist_ok=True)

comparison = pd.read_csv(
    REPORTS / "shortage_test_comparison.csv"
)

predictions = pd.read_csv(
    REPORTS / "shortage_test_predictions.csv",
    dtype={
        "gtin": str,
        "pharmacy_node_id": str,
    },
    parse_dates=["date"],
)

with open(
    REPORTS / "shortage_test_summary.json"
) as f:
    summary = json.load(f)

with open(
    REPORTS / "shortage_validation_summary.json"
) as f:
    validation = json.load(f)

assert summary["evaluation_split"] == "test"
assert len(predictions) == 16500

metrics = summary["selected_metrics"]

assert sum(
    metrics[k] for k in ["tn", "fp", "fn", "tp"]
) == len(predictions)

plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 14,
    "axes.labelsize": 11,
    "figure.facecolor": "white",
})

BLUE = "#2563EB"
GREEN = "#0F9D85"
ORANGE = "#F59E0B"
RED = "#DC2626"

generated = []


def save_figure(fig, filename):
    fig.tight_layout()
    path = FIGURES / filename
    fig.savefig(
        path,
        dpi=200,
        bbox_inches="tight",
    )
    plt.close(fig)
    generated.append(path)
    print("[PASS] Figure generated:", filename)


# 1. Model comparison

labels = [
    "Gradient Boosting"
    if m.startswith("HGB")
    else m
    for m in comparison["method"]
]

x = np.arange(len(labels))
width = 0.24

fig, ax = plt.subplots(figsize=(12, 6))

for i, (metric, color) in enumerate([
    ("precision", BLUE),
    ("recall", GREEN),
    ("f1_score", ORANGE),
]):
    bars = ax.bar(
        x + (i - 1) * width,
        comparison[metric] * 100,
        width,
        label=metric,
        color=color,
    )

    ax.bar_label(
        bars,
        fmt="%.1f",
        fontsize=8,
    )

ax.set_xticks(x)
ax.set_xticklabels(labels)
ax.set_ylim(0, 110)
ax.set_ylabel("Performance (%)")
ax.set_title(
    "24-hour shortage prediction - Final test"
)
ax.legend()
ax.grid(axis="y", alpha=0.2)

save_figure(
    fig,
    "10_shortage_model_comparison.png",
)


# 2. Confusion matrix

matrix = np.array([
    [metrics["tn"], metrics["fp"]],
    [metrics["fn"], metrics["tp"]],
])

fig, ax = plt.subplots(figsize=(7, 6))

im = ax.imshow(matrix, cmap="Blues")

for i in range(2):
    for j in range(2):
        ax.text(
            j,
            i,
            f"{matrix[i, j]:,}",
            ha="center",
            va="center",
            fontsize=18,
            color=(
                "white"
                if matrix[i, j] > matrix.max() / 2
                else "black"
            ),
        )

ax.set_xticks([0, 1])
ax.set_yticks([0, 1])

ax.set_xticklabels([
    "No shortage", "Shortage"
])

ax.set_yticklabels([
    "No shortage", "Shortage"
])

ax.set_xlabel("Predicted class")
ax.set_ylabel("Reference class")
ax.set_title(
    "Shortage confusion matrix\n"
    "No confirmed replenishment scenario"
)

fig.colorbar(im, ax=ax)

save_figure(
    fig,
    "11_shortage_confusion_matrix.png",
)


# 3. Deficit estimation errors

fig, ax = plt.subplots(figsize=(11, 5))

bars = ax.bar(
    x - 0.18,
    comparison["deficit_mae"],
    0.36,
    color=BLUE,
    label="MAE",
)

ax.bar_label(bars, fmt="%.2f")

bars = ax.bar(
    x + 0.18,
    comparison["deficit_rmse"],
    0.36,
    color=ORANGE,
    label="RMSE",
)

ax.bar_label(bars, fmt="%.2f")

ax.set_xticks(x)
ax.set_xticklabels(labels)
ax.set_ylabel("Medicine units")
ax.set_title(
    "Pharmaceutical deficit estimation errors"
)
ax.legend()
ax.grid(axis="y", alpha=0.2)
ax.margins(y=0.15)

save_figure(
    fig,
    "12_shortage_deficit_errors.png",
)


# 4. Actual versus predicted daily demand

daily = predictions.groupby("date").agg(
    actual_demand=("target_demand", "sum"),
    predicted_demand=("predicted_demand", "sum"),
).sort_index()

fig, ax = plt.subplots(figsize=(13, 5))

ax.plot(
    daily.index,
    daily["actual_demand"],
    color=BLUE,
    label="Simulated demand",
    linewidth=1.7,
)

ax.plot(
    daily.index,
    daily["predicted_demand"],
    color=GREEN,
    label="Predicted demand",
    linestyle="--",
    linewidth=1.7,
)

ax.set_title(
    "Actual versus predicted daily demand"
)
ax.set_ylabel("Total medicine units")
ax.set_xlabel("Date")
ax.legend()
ax.grid(alpha=0.2)

fig.autofmt_xdate()

save_figure(
    fig,
    "13_inventory_demand_forecast.png",
)


# 5. Validation versus final test

metric_names = [
    "precision",
    "recall",
    "f1_score",
]

validation_values = [
    validation["selected_metrics"][k] * 100
    for k in metric_names
]

test_values = [
    metrics[k] * 100
    for k in metric_names
]

x2 = np.arange(3)

fig, ax = plt.subplots(figsize=(9, 5))

bars = ax.bar(
    x2 - 0.18,
    validation_values,
    0.36,
    color=BLUE,
    label="Validation",
)

ax.bar_label(bars, fmt="%.2f")

bars = ax.bar(
    x2 + 0.18,
    test_values,
    0.36,
    color=GREEN,
    label="Final test",
)

ax.bar_label(bars, fmt="%.2f")

ax.set_xticks(x2)
ax.set_xticklabels([
    "Precision", "Recall", "F1-score"
])

ax.set_ylim(0, 110)
ax.set_ylabel("Performance (%)")
ax.set_title(
    "Validation versus independent final test"
)
ax.legend()
ax.grid(axis="y", alpha=0.2)

save_figure(
    fig,
    "14_shortage_validation_vs_test.png",
)

assert len(generated) == 5

assert all(
    p.exists() and p.stat().st_size > 0
    for p in generated
)

print("[PASS] Five shortage figures generated")
print("[PASS] Final test results reused")
print("===== SHORTAGE FIGURES SUCCESS =====")
