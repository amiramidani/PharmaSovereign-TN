import unittest

import numpy as np

from backend.tunisovereign_core.pharma_forecasting import (
    forecast_temperature,
    rolling_predictions,
)


class TestPharmaForecasting(unittest.TestCase):

    def test_constant_temperature(self):

        result = forecast_temperature(
            np.full(20, 5.0)
        )

        self.assertAlmostEqual(
            result["predicted_temperature_c"], 5.0
        )

        self.assertFalse(result["excursion_risk"])

    def test_rising_temperature(self):

        result = forecast_temperature(
            np.linspace(4, 7.8, 12),
            horizon=6,
        )

        self.assertTrue(result["excursion_risk"])
        self.assertEqual(
            result["minutes_to_excursion"], 5
        )

    def test_freezing_risk(self):

        result = forecast_temperature(
            np.linspace(5, 2.2, 12),
            horizon=6,
        )

        self.assertTrue(result["excursion_risk"])

    def test_insufficient_history(self):

        with self.assertRaises(ValueError):
            forecast_temperature([5, 5, 5])

    def test_invalid_temperature(self):

        with self.assertRaises(ValueError):
            forecast_temperature(
                [5.0] * 11 + [np.nan]
            )

    def test_invalid_horizon(self):

        with self.assertRaises(ValueError):
            forecast_temperature(
                [5.0] * 12, horizon=0
            )

    def test_linear_forecast_accuracy(self):

        values = np.arange(60, dtype=float) * 0.1

        result = rolling_predictions(
            values, horizon=6
        )

        np.testing.assert_allclose(
            result["linear"],
            result["actual"],
            atol=1e-9,
        )

    def test_no_future_leakage(self):

        values = np.linspace(4, 6, 60)

        original = rolling_predictions(
            values, horizon=6
        )

        modified = values.copy()
        modified[30:] += 20

        changed = rolling_predictions(
            modified, horizon=6
        )

        columns = [
            "persistence",
            "moving_average",
            "linear",
        ]

        np.testing.assert_allclose(
            original[columns].iloc[:19].to_numpy(),
            changed[columns].iloc[:19].to_numpy(),
        )

    def test_live_and_rolling_consistency(self):

        values = np.linspace(4, 6, 60)

        rolling = rolling_predictions(
            values, horizon=6
        )

        for method in [
            "persistence",
            "moving_average",
            "linear",
        ]:

            live = forecast_temperature(
                values[:12],
                horizon=6,
                method=method,
            )

            self.assertAlmostEqual(
                live["predicted_temperature_c"],
                rolling.iloc[0][method],
            )


if __name__ == "__main__":
    unittest.main()
