import unittest

import numpy as np
import pandas as pd

from backend.tunisovereign_core.pharma_detection import (
    fixed_threshold,
    rolling_zscore_detection,
    hybrid_detection,
)


class TestPharmaDetection(unittest.TestCase):

    def setUp(self):

        self.df = pd.DataFrame({
            "temperature_c": [5, 12, 0, 6, 5],
            "rolling_zscore": [0, 0, 0, 4, 0],
        })

        self.ml = np.array([0, 0, 0, 1, 1])

    def test_fixed_threshold(self):

        np.testing.assert_array_equal(
            fixed_threshold(self.df),
            [0, 1, 1, 0, 0],
        )

    def test_zscore(self):

        np.testing.assert_array_equal(
            rolling_zscore_detection(self.df, 3),
            [0, 0, 0, 1, 0],
        )

    def test_hybrid_or(self):

        np.testing.assert_array_equal(
            hybrid_detection(
                self.df, self.ml, mode="or"
            ),
            [0, 1, 1, 1, 1],
        )

    def test_hybrid_and(self):

        np.testing.assert_array_equal(
            hybrid_detection(
                self.df, self.ml, mode="and"
            ),
            [0, 1, 1, 1, 0],
        )

    def test_safety_alerts_preserved(self):

        for mode in ["or", "and"]:

            pred = hybrid_detection(
                self.df,
                np.zeros(5),
                mode=mode,
            )

            self.assertEqual(pred[1], 1)
            self.assertEqual(pred[2], 1)

    def test_invalid_threshold(self):

        with self.assertRaises(ValueError):
            rolling_zscore_detection(self.df, -1)

    def test_invalid_predictions(self):

        with self.assertRaises(ValueError):
            hybrid_detection(self.df, [0, 1])

    def test_invalid_mode(self):

        with self.assertRaises(ValueError):
            hybrid_detection(
                self.df, self.ml, mode="invalid"
            )


if __name__ == "__main__":
    unittest.main()
