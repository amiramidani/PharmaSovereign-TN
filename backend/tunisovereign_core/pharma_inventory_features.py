"""
PharmaSovereign-TN - Week 2.
Causal inventory features for next-day demand forecasting.
"""

import numpy as np
import pandas as pd


GROUP_KEYS = [
    "pharmacy_node_id",
    "gtin",
]

FEATURE_COLUMNS = [
    "demand_lag_1",
    "demand_lag_7",
    "demand_lag_14",
    "demand_lag_28",
    "demand_mean_7",
    "demand_mean_14",
    "demand_mean_28",
    "demand_std_7",
    "demand_std_28",
    "weekday",
    "weekend",
    "season_sin",
    "season_cos",
]


def build_inventory_features(df):

    required = GROUP_KEYS + [
        "date",
        "demand_quantity",
        "split",
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    data = df.copy()

    data["date"] = pd.to_datetime(data["date"])

    if data[required].isna().any().any():
        raise ValueError("Missing inventory values")

    values = data["demand_quantity"].to_numpy(
        dtype=float
    )

    if not np.isfinite(values).all():
        raise ValueError("Non-finite demand values")

    if (values < 0).any():
        raise ValueError("Negative demand")

    if data.duplicated(
        GROUP_KEYS + ["date"]
    ).any():
        raise ValueError("Duplicate inventory rows")

    data = data.sort_values(
        GROUP_KEYS + ["date"]
    ).reset_index(drop=True)

    groups = data.groupby(
        GROUP_KEYS,
        sort=False,
    )

    gaps = groups["date"].diff().dropna()

    if not gaps.eq(pd.Timedelta(days=1)).all():
        raise ValueError("Non-daily inventory history")

    # Every feature uses demand observed before
    # the target date.

    for lag in [1, 7, 14, 28]:

        data[f"demand_lag_{lag}"] = (
            groups["demand_quantity"].shift(lag)
        )

    for window in [7, 14, 28]:

        data[f"demand_mean_{window}"] = (
            groups["demand_quantity"].transform(
                lambda s: s.shift(1).rolling(
                    window
                ).mean()
            )
        )

    for window in [7, 28]:

        data[f"demand_std_{window}"] = (
            groups["demand_quantity"].transform(
                lambda s: s.shift(1).rolling(
                    window
                ).std()
            )
        )

    data["weekday"] = data["date"].dt.day_of_week

    data["weekend"] = (
        data["weekday"] >= 5
    ).astype(int)

    day = data["date"].dt.day_of_year

    data["season_sin"] = np.sin(
        2 * np.pi * day / 365.25
    )

    data["season_cos"] = np.cos(
        2 * np.pi * day / 365.25
    )

    data["target_demand"] = (
        data["demand_quantity"].astype(float)
    )

    result = data.dropna(
        subset=FEATURE_COLUMNS
    ).reset_index(drop=True)

    assert np.isfinite(
        result[FEATURE_COLUMNS].to_numpy()
    ).all()

    return result


def next_day_inventory_features(dates, demands, forecast_date):
    """Compute only tomorrow's row, without ever reading tomorrow's demand.

    For a contiguous single series this is mathematically equivalent to the
    last row of build_inventory_features with a dummy future observation.
    """
    dates = pd.DatetimeIndex(pd.to_datetime(list(dates)))
    y = np.asarray(demands, dtype=float)
    tomorrow = pd.Timestamp(forecast_date)
    if len(dates) != len(y) or len(y) < 28 or dates.hasnans or pd.isna(tomorrow):
        raise ValueError("Insufficient inventory history")
    if not np.isfinite(y).all() or (y < 0).any():
        raise ValueError("Invalid historical demand")
    if not (dates[1:] - dates[:-1] == pd.Timedelta(days=1)).all() or tomorrow - dates[-1] != pd.Timedelta(days=1):
        raise ValueError("Non-daily inventory history")
    row = {f"demand_lag_{k}": float(y[-k]) for k in (1, 7, 14, 28)}
    row.update({f"demand_mean_{k}": float(y[-k:].mean()) for k in (7, 14, 28)})
    row.update({f"demand_std_{k}": float(y[-k:].std(ddof=1)) for k in (7, 28)})
    row.update(weekday=tomorrow.dayofweek, weekend=int(tomorrow.dayofweek >= 5),
               season_sin=np.sin(2*np.pi*tomorrow.dayofyear/365.25),
               season_cos=np.cos(2*np.pi*tomorrow.dayofyear/365.25))
    return pd.DataFrame([row], columns=FEATURE_COLUMNS)
