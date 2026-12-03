"""
PharmaSovereign-TN - Week 2
Statistical and hybrid cold-chain detection.
"""

import numpy as np


def fixed_threshold(df):
    temperature = df["temperature_c"].to_numpy()

    return (
        (temperature < 2.0)
        | (temperature > 8.0)
    ).astype(int)


def rolling_zscore_detection(df, threshold=3.0):

    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Invalid Z-score threshold")

    scores = df["rolling_zscore"].to_numpy(
        dtype=float
    )

    if not np.isfinite(scores).all():
        raise ValueError("Invalid Z-score values")

    return (
        np.abs(scores) >= threshold
    ).astype(int)


def hybrid_detection(
    df,
    ml_predictions,
    z_threshold=3.0,
    mode="or",
):

    ml = np.asarray(ml_predictions)

    if ml.shape != (len(df),):
        raise ValueError("Prediction length mismatch")

    if not np.isin(ml, [0, 1]).all():
        raise ValueError("Predictions must be binary")

    safety = fixed_threshold(df).astype(bool)

    statistical = rolling_zscore_detection(
        df, z_threshold
    ).astype(bool)

    ml = ml.astype(bool)

    if mode == "or":
        combined = safety | ml | statistical

    elif mode == "and":
        combined = safety | (ml & statistical)

    else:
        raise ValueError("Unknown hybrid mode")

    return combined.astype(int)
