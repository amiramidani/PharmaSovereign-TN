import unittest

import numpy as np
import pandas as pd

from backend.tunisovereign_core.pharma_features import (
    build_features,
    FEATURE_COLUMNS,
)


class TestPharmaFeatures(unittest.TestCase):

    def setUp(self):

        self.df = pd.DataFrame({
            "gtin": ["06130000123455"] * 60,
            "lot_number": ["TEST-001"] * 60,
            "timestamp": pd.date_range(
                "2026-01-01",
                periods=60,
                freq="5min",
                tz="UTC",
            ),
            "temperature_c": (
                5 + np.sin(np.arange(60) / 5)
            ),
        })

    def test_feature_dimensions(self):

        result = build_features(self.df)

        self.assertEqual(len(result), 48)
        self.assertEqual(len(FEATURE_COLUMNS), 8)

        self.assertTrue(
            np.isfinite(
                result[FEATURE_COLUMNS].to_numpy()
            ).all()
        )

    def test_no_future_leakage(self):

        original = build_features(self.df)

        modified = self.df.copy()
        modified.loc[59, "temperature_c"] = 25.0

        changed = build_features(modified)

        pd.testing.assert_frame_equal(
            original[FEATURE_COLUMNS].iloc[:-1],
            changed[FEATURE_COLUMNS].iloc[:-1],
        )

    def test_batch_independence(self):

        second = self.df.copy()
        second["lot_number"] = "TEST-002"
        second["temperature_c"] += 10

        combined = pd.concat(
            [self.df, second],
            ignore_index=True,
        )

        result = build_features(combined)

        first = result[
            result["lot_number"] == "TEST-001"
        ].reset_index(drop=True)

        expected = build_features(self.df)

        pd.testing.assert_frame_equal(first, expected)

    def test_stuck_sensor(self):

        constant = self.df.copy()
        constant["temperature_c"] = 5.0

        result = build_features(constant)

        self.assertTrue(
            result["rolling_std_12"].eq(0).all()
        )

        self.assertTrue(
            result["flat_ratio_12"].eq(1).all()
        )

        self.assertTrue(
            result["rolling_zscore"].eq(0).all()
        )

    def test_duplicate_rejection(self):

        duplicated = pd.concat(
            [self.df, self.df.iloc[[0]]],
            ignore_index=True,
        )

        with self.assertRaises(ValueError):
            build_features(duplicated)

    def test_invalid_temperature(self):

        invalid = self.df.copy()
        invalid.loc[0, "temperature_c"] = np.inf

        with self.assertRaises(ValueError):
            build_features(invalid)


if __name__ == "__main__":
    unittest.main()
