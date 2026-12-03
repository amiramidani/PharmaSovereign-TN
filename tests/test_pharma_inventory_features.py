"""
PharmaSovereign-TN - Week 2.
Unit tests for causal inventory forecasting features.
"""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import joblib
import sklearn


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "backend"))

from tunisovereign_core.pharma_inventory_features import (
    FEATURE_COLUMNS,
    build_inventory_features,
)


class TestPharmaInventoryFeatures(unittest.TestCase):

    def setUp(self):

        dates = pd.date_range(
            "2024-01-01",
            periods=60,
            freq="D",
        )

        self.df = pd.DataFrame({
            "pharmacy_node_id": ["PHARMACY-A"] * 60,
            "gtin": ["00000090000148"] * 60,
            "date": dates,
            "demand_quantity": np.arange(
                1, 61, dtype=float
            ),
            "split": ["train"] * 60,
        })


    def test_feature_dimensions(self):

        result = build_inventory_features(self.df)

        self.assertEqual(len(FEATURE_COLUMNS), 13)
        self.assertEqual(len(result), 32)

        self.assertTrue(
            np.isfinite(
                result[FEATURE_COLUMNS].to_numpy()
            ).all()
        )


    def test_lag_values(self):

        result = build_inventory_features(self.df)

        first = result.iloc[0]

        self.assertEqual(first["target_demand"], 29)
        self.assertEqual(first["demand_lag_1"], 28)
        self.assertEqual(first["demand_lag_7"], 22)
        self.assertEqual(first["demand_lag_14"], 15)
        self.assertEqual(first["demand_lag_28"], 1)


    def test_rolling_average(self):

        result = build_inventory_features(self.df)

        first = result.iloc[0]

        self.assertAlmostEqual(
            first["demand_mean_7"], 25.0
        )

        self.assertAlmostEqual(
            first["demand_mean_28"], 14.5
        )


    def test_no_future_leakage(self):

        original = build_inventory_features(self.df)

        modified = self.df.copy()

        modified.loc[
            modified.index >= 40,
            "demand_quantity"
        ] += 1000

        changed = build_inventory_features(modified)

        cutoff = self.df.loc[40, "date"]

        before = original["date"] <= cutoff

        np.testing.assert_allclose(
            original.loc[
                before, FEATURE_COLUMNS
            ].to_numpy(),
            changed.loc[
                before, FEATURE_COLUMNS
            ].to_numpy(),
        )


    def test_current_target_not_in_features(self):

        original = build_inventory_features(self.df)

        modified = self.df.copy()

        modified.loc[28, "demand_quantity"] = 9999

        changed = build_inventory_features(modified)

        np.testing.assert_allclose(
            original.iloc[0][FEATURE_COLUMNS]
            .to_numpy(dtype=float),

            changed.iloc[0][FEATURE_COLUMNS]
            .to_numpy(dtype=float),
        )

        self.assertNotEqual(
            original.iloc[0]["target_demand"],
            changed.iloc[0]["target_demand"],
        )


    def test_pharmacy_independence(self):

        second = self.df.copy()

        second["pharmacy_node_id"] = "PHARMACY-B"
        second["demand_quantity"] += 1000

        combined = pd.concat(
            [self.df, second],
            ignore_index=True,
        )

        result = build_inventory_features(combined)

        first = result[
            result["pharmacy_node_id"]
            == "PHARMACY-A"
        ].reset_index(drop=True)

        expected = build_inventory_features(self.df)

        np.testing.assert_allclose(
            first[FEATURE_COLUMNS].to_numpy(),
            expected[FEATURE_COLUMNS].to_numpy(),
        )


    def test_medicine_independence(self):

        second = self.df.copy()

        second["gtin"] = "00000090000247"
        second["demand_quantity"] += 500

        combined = pd.concat(
            [self.df, second],
            ignore_index=True,
        )

        result = build_inventory_features(combined)

        first = result[
            result["gtin"] == "00000090000148"
        ].reset_index(drop=True)

        expected = build_inventory_features(self.df)

        np.testing.assert_allclose(
            first[FEATURE_COLUMNS].to_numpy(),
            expected[FEATURE_COLUMNS].to_numpy(),
        )


    def test_duplicate_rejection(self):

        invalid = pd.concat(
            [self.df, self.df.iloc[[0]]],
            ignore_index=True,
        )

        with self.assertRaises(ValueError):

            build_inventory_features(invalid)


    def test_negative_demand_rejection(self):

        invalid = self.df.copy()

        invalid.loc[10, "demand_quantity"] = -1

        with self.assertRaises(ValueError):

            build_inventory_features(invalid)


    def test_invalid_demand_rejection(self):

        invalid = self.df.copy()

        invalid.loc[10, "demand_quantity"] = np.inf

        with self.assertRaises(ValueError):

            build_inventory_features(invalid)


    def test_missing_value_rejection(self):

        invalid = self.df.copy()

        invalid.loc[10, "demand_quantity"] = np.nan

        with self.assertRaises(ValueError):

            build_inventory_features(invalid)


    def test_missing_column_rejection(self):

        invalid = self.df.drop(
            columns=["gtin"]
        )

        with self.assertRaises(ValueError):

            build_inventory_features(invalid)


    def test_non_daily_history_rejection(self):

        invalid = self.df.drop(index=10)

        with self.assertRaises(ValueError):

            build_inventory_features(invalid)


    def test_saved_model_compatibility(self):

        artifact = joblib.load(
            ROOT / "artifacts"
            / "pharma_demand_forecast.joblib"
        )

        self.assertEqual(
            artifact["sklearn_version"],
            sklearn.__version__,
        )

        self.assertEqual(
            artifact["features"],
            FEATURE_COLUMNS,
        )

        self.assertEqual(
            artifact["horizon_days"], 1
        )


    def test_saved_model_predictions(self):

        artifact = joblib.load(
            ROOT / "artifacts"
            / "pharma_demand_forecast.joblib"
        )

        result = build_inventory_features(self.df)

        model = artifact["best_ml_model"]

        predictions = np.maximum(
            model.predict(
                result[FEATURE_COLUMNS]
            ),
            0,
        )

        self.assertEqual(
            len(predictions), len(result)
        )

        self.assertTrue(
            np.isfinite(predictions).all()
        )

        self.assertTrue(
            (predictions >= 0).all()
        )


if __name__ == "__main__":

    unittest.main()
