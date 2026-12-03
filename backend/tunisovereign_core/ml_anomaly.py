"""
PharmaSovereign-TN - Week 2
Operational pharmaceutical cold-chain anomaly engine.

Uses the previously trained IsolationForest model.
No retraining is performed during inference.
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from sklearn.ensemble import IsolationForest

from .pharma_detection import hybrid_detection

ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    ROOT / "artifacts" / "pharma_isolation_forest.joblib"
)

REPORT_PATH = (
    ROOT / "reports" / "final_detection_metrics.csv"
)

Z_THRESHOLD = 5.0

EXPECTED_FEATURES = [
    "temperature_c",
    "delta_1",
    "delta_6",
    "rolling_mean_12",
    "rolling_std_12",
    "rolling_range_12",
    "rolling_zscore",
    "flat_ratio_12",
]


class PharmaAnomalyEngine:

    def __init__(self, model_path=MODEL_PATH):

        self.model_path = Path(model_path)

        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"Trained model not found: {self.model_path}"
            )

        artifact = joblib.load(self.model_path)

        required_keys = {
            "model",
            "threshold",
            "features",
            "sklearn_version",
        }

        if not required_keys.issubset(artifact):
            raise ValueError("Invalid model artifact")

        if artifact["sklearn_version"] != sklearn.__version__:
            raise RuntimeError(
                "Scikit-learn version mismatch"
            )

        self.model = artifact["model"]
        self.threshold = float(artifact["threshold"])
        self.features = list(artifact["features"])

        if not isinstance(self.model, IsolationForest):
            raise TypeError("Expected an IsolationForest model")

        if self.features != EXPECTED_FEATURES:
            raise ValueError("Unexpected model features")

        if not np.isfinite(self.threshold):
            raise ValueError("Invalid model threshold")

        if self.model.n_features_in_ != len(self.features):
            raise ValueError("Model feature count mismatch")

    def anomaly_scores(self, df):

        if df.empty:
            raise ValueError("Empty feature dataset")

        missing = [
            name for name in self.features
            if name not in df.columns
        ]

        if missing:
            raise ValueError(
                f"Missing features: {missing}"
            )

        X = df[self.features].to_numpy(dtype=float)

        if not np.isfinite(X).all():
            raise ValueError("Invalid feature values")

        return -self.model.score_samples(X)

    def predict(self, df):

        scores = self.anomaly_scores(df)

        return (
            scores > self.threshold
        ).astype(int)

    def analyze(self, df):

        scores = self.anomaly_scores(df)

        ml_predictions = (
            scores > self.threshold
        ).astype(int)

        hybrid_predictions = hybrid_detection(
            df,
            ml_predictions,
            z_threshold=Z_THRESHOLD,
            mode="or",
        )

        result = df.copy()

        result["anomaly_score"] = scores
        result["ml_anomaly"] = ml_predictions
        result["is_detected_anomaly"] = hybrid_predictions

        result["thermal_excursion"] = (
            (result["temperature_c"] < 2.0)
            | (result["temperature_c"] > 8.0)
        )

        return result

    def get_evaluation_metrics(self):

        metrics = pd.read_csv(REPORT_PATH)

        selected = metrics.loc[
            metrics["method"] == "Hybrid OR"
        ]

        if len(selected) != 1:
            raise ValueError("Invalid evaluation report")

        row = selected.iloc[0]

        return {
            "method": "Hybrid OR",
            "evaluation_split": "test",
            "precision": float(row["precision"]),
            "recall": float(row["recall"]),
            "f1_score": float(row["f1_score"]),
            "samples": int(
                row["tn"] + row["fp"]
                + row["fn"] + row["tp"]
            ),
            "injected_anomalies": int(
                row["tp"] + row["fn"]
            ),
            "detected_anomalies": int(
                row["tp"] + row["fp"]
            ),
            "true_positives": int(row["tp"]),
            "false_positives": int(row["fp"]),
            "false_negatives": int(row["fn"]),
            "true_negatives": int(row["tn"]),
        }


# Temporary compatibility with the existing Week 4 dashboard.
# This method reads saved test metrics instead of retraining.

class TunisianTelemetryAnomalyEngine(PharmaAnomalyEngine):

    def fit_and_evaluate_synthetic_benchmark(self):
        return self.get_evaluation_metrics()


if __name__ == "__main__":

    engine = PharmaAnomalyEngine()

    print("Model:", type(engine.model).__name__)
    print("Threshold:", engine.threshold)
    print("Features:", engine.features)
    print("Evaluation:", engine.get_evaluation_metrics())
