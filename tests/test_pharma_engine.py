import unittest

import numpy as np
import pandas as pd

from backend.tunisovereign_core.ml_anomaly import (
    PharmaAnomalyEngine,
    TunisianTelemetryAnomalyEngine,
    EXPECTED_FEATURES,
)


class TestPharmaEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.engine = PharmaAnomalyEngine()

        cls.df = pd.DataFrame(
            [
                [5.0, 0.1, 0.2, 5.0, 0.2, 0.8, 0.0, 0.0],
                [12.0, 7.0, 7.0, 5.5, 2.0, 7.0, 6.0, 0.0],
                [0.0, -5.0, -5.0, 4.5, 1.5, 5.0, -5.0, 0.0],
            ],
            columns=EXPECTED_FEATURES,
        )

    def test_model_loaded(self):

        self.assertEqual(
            type(self.engine.model).__name__,
            "IsolationForest",
        )

        self.assertEqual(len(self.engine.features), 8)

    def test_scores(self):

        scores = self.engine.anomaly_scores(self.df)

        self.assertEqual(len(scores), 3)
        self.assertTrue(np.isfinite(scores).all())

    def test_prediction_binary(self):

        result = self.engine.predict(self.df)

        self.assertTrue(
            np.isin(result, [0, 1]).all()
        )

    def test_thermal_safety(self):

        result = self.engine.analyze(self.df)

        self.assertEqual(
            result["is_detected_anomaly"].iloc[1], 1
        )

        self.assertEqual(
            result["is_detected_anomaly"].iloc[2], 1
        )

    def test_missing_features(self):

        invalid = self.df.drop(
            columns=["rolling_zscore"]
        )

        with self.assertRaises(ValueError):
            self.engine.predict(invalid)

    def test_invalid_values(self):

        invalid = self.df.copy()
        invalid.loc[0, "temperature_c"] = np.inf

        with self.assertRaises(ValueError):
            self.engine.predict(invalid)

    def test_saved_metrics(self):

        metrics = self.engine.get_evaluation_metrics()

        self.assertEqual(metrics["method"], "Hybrid OR")
        self.assertEqual(metrics["samples"], 15904)
        self.assertEqual(metrics["true_positives"], 1162)

        self.assertAlmostEqual(
            metrics["f1_score"], 0.7470, places=3
        )

    def test_dashboard_compatibility(self):

        legacy = TunisianTelemetryAnomalyEngine()

        self.assertEqual(
            legacy.fit_and_evaluate_synthetic_benchmark(),
            self.engine.get_evaluation_metrics(),
        )


if __name__ == "__main__":
    unittest.main()
