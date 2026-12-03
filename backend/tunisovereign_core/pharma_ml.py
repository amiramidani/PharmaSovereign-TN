"""
PharmaSovereign-TN - Week 2
IsolationForest anomaly detection engine.
"""

import numpy as np

from sklearn.ensemble import IsolationForest

from .pharma_features import FEATURE_COLUMNS


class PharmaAnomalyEngine:

    def __init__(
        self,
        n_estimators=200,
        max_samples=512,
        random_state=42,
    ):
        self.model = IsolationForest(
            n_estimators=n_estimators,
            max_samples=max_samples,
            contamination="auto",
            random_state=random_state,
            n_jobs=-1,
        )

        self.threshold = None

    def _matrix(self, df):

        X = df[FEATURE_COLUMNS].to_numpy(
            dtype=float
        )

        if len(X) == 0:
            raise ValueError("Empty feature matrix")

        if not np.isfinite(X).all():
            raise ValueError("Invalid ML features")

        return X

    def fit(self, df):

        self.model.fit(self._matrix(df))

        return self

    def anomaly_scores(self, df):

        X = self._matrix(df)

        # Higher score means more anomalous.
        return -self.model.score_samples(X)

    def calibrate(self, train_df, quantile=0.99):

        if not 0 < quantile < 1:
            raise ValueError("Invalid quantile")

        scores = self.anomaly_scores(train_df)

        self.threshold = float(
            np.quantile(scores, quantile)
        )

        return self.threshold

    def predict(self, df):

        if self.threshold is None:
            raise RuntimeError("Model not calibrated")

        scores = self.anomaly_scores(df)

        return (scores > self.threshold).astype(int)
