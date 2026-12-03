"""
PharmaSovereign-TN - Week 2
Causal cold-chain feature engineering.
"""

import numpy as np
import pandas as pd

WINDOW = 12

FEATURE_COLUMNS = [
    "temperature_c",
    "delta_1",
    "delta_6",
    "rolling_mean_12",
    "rolling_std_12",
    "rolling_range_12",
    "rolling_zscore",
    "flat_ratio_12",
]


def build_features(df):

    required = [
        "gtin",
        "lot_number",
        "timestamp",
        "temperature_c",
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    data = df.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"], utc=True
    )

    data["temperature_c"] = pd.to_numeric(
        data["temperature_c"], errors="raise"
    )

    if not np.isfinite(data["temperature_c"]).all():
        raise ValueError("Invalid temperature values")

    keys = ["gtin", "lot_number"]

    if data.duplicated(keys + ["timestamp"]).any():
        raise ValueError("Duplicate batch timestamps")

    data = data.sort_values(
        keys + ["timestamp"]
    ).reset_index(drop=True)

    groups = data.groupby(keys)

    # Short-term and medium-term variations.
    data["delta_1"] = groups["temperature_c"].diff()

    data["delta_6"] = groups["temperature_c"].diff(6)

    # Rolling statistics including the current reading.
    data["rolling_mean_12"] = groups[
        "temperature_c"
    ].transform(
        lambda s: s.rolling(WINDOW).mean()
    )

    data["rolling_std_12"] = groups[
        "temperature_c"
    ].transform(
        lambda s: s.rolling(WINDOW).std(ddof=0)
    )

    data["rolling_range_12"] = groups[
        "temperature_c"
    ].transform(
        lambda s: (
            s.rolling(WINDOW).max()
            - s.rolling(WINDOW).min()
        )
    )

    # Historical statistics: strictly past readings.
    past_mean = groups["temperature_c"].transform(
        lambda s: s.shift(1).rolling(WINDOW).mean()
    )

    past_std = groups["temperature_c"].transform(
        lambda s: s.shift(1).rolling(WINDOW).std(ddof=0)
    )

    # Minimum standard deviation avoids division by zero.
    data["rolling_zscore"] = (
        data["temperature_c"] - past_mean
    ) / past_std.clip(lower=0.05)

    # Proportion of nearly identical consecutive readings.
    data["flat_ratio_12"] = groups[
        "temperature_c"
    ].transform(
        lambda s: (
            s.diff().abs().le(0.01)
            .astype(float)
            .rolling(WINDOW)
            .mean()
        )
    )

    # Remove warm-up rows with insufficient history.
    data = data.dropna(
        subset=FEATURE_COLUMNS
    ).reset_index(drop=True)

    if not np.isfinite(
        data[FEATURE_COLUMNS].to_numpy()
    ).all():
        raise ValueError("Non-finite ML features")

    return data
