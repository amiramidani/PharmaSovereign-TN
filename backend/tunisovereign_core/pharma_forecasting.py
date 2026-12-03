"""
PharmaSovereign-TN - Week 2
Causal statistical cold-chain forecasting.
"""

import numpy as np
import pandas as pd

HORIZONS = (3, 6, 12)
WINDOW = 12
TEMP_MIN = 2.0
TEMP_MAX = 8.0


def forecast_temperature(
    history,
    horizon=6,
    window=WINDOW,
    method="linear",
):

    values = np.asarray(history, dtype=float)

    if values.ndim != 1:
        raise ValueError("History must be one-dimensional")

    if not np.isfinite(values).all():
        raise ValueError("Invalid temperature history")

    if window < 2 or len(values) < window:
        raise ValueError("Insufficient history")

    if horizon not in HORIZONS:
        raise ValueError("Unsupported forecast horizon")

    recent = values[-window:]

    if method == "persistence":
        forecast = np.full(horizon, recent[-1])

    elif method == "moving_average":
        forecast = np.full(horizon, recent.mean())

    elif method == "linear":

        x = np.arange(window, dtype=float)

        slope, intercept = np.polyfit(x, recent, 1)

        future_x = np.arange(
            window, window + horizon
        )

        forecast = intercept + slope * future_x

    else:
        raise ValueError("Unknown forecasting method")

    crossing = np.flatnonzero(
        (forecast < TEMP_MIN)
        | (forecast > TEMP_MAX)
    )

    return {
        "method": method,
        "horizon_minutes": horizon * 5,
        "predicted_temperature_c": float(forecast[-1]),
        "forecast_path": forecast.tolist(),
        "excursion_risk": bool(len(crossing)),
        "minutes_to_excursion": (
            int((crossing[0] + 1) * 5)
            if len(crossing)
            else None
        ),
    }


def rolling_predictions(
    temperatures,
    horizon=6,
    window=WINDOW,
):

    if horizon not in HORIZONS:
        raise ValueError("Unsupported horizon")

    if window < 2:
        raise ValueError("Invalid window")

    values = np.asarray(temperatures, dtype=float)

    if values.ndim != 1:
        raise ValueError("Invalid temperature dimensions")

    if not np.isfinite(values).all():
        raise ValueError("Invalid temperatures")

    s = pd.Series(values)

    x = np.arange(window, dtype=float)
    centered = x - x.mean()
    denominator = np.sum(centered ** 2)

    slope = s.rolling(window).apply(
        lambda y: np.dot(centered, y) / denominator,
        raw=True,
    )

    average = s.rolling(window).mean()

    result = pd.DataFrame({
        "current_temperature": s,
        "actual": s.shift(-horizon),
        "persistence": s,
        "moving_average": average,
        "linear": (
            average
            + slope * (
                window - 1 + horizon - x.mean()
            )
        ),
    })

    return result.dropna().reset_index(drop=True)
