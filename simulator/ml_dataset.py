"""
PharmaSovereign-TN - Week 2
Reproducible synthetic cold-chain dataset.
"""

from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
N_BATCHES = 50
READINGS_PER_BATCH = 2000

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "pharma_cold_chain.csv"

PHARMACIES = [
    ("PCT Tunis", "Tunis"),
    ("Charles Nicolle", "Tunis"),
    ("Hedi Chaker", "Sfax"),
    ("Hopital Jendouba", "Jendouba"),
    ("Hopital Tataouine", "Tataouine"),
]

ANOMALIES = [
    "refrigeration_failure",
    "accidental_freezing",
    "thermal_drift",
    "stuck_sensor",
    "thermal_spike",
    "noisy_sensor",
]


def generate_dataset():
    rng = np.random.default_rng(SEED)
    frames = []

    for batch_idx in range(N_BATCHES):

        pharmacy, governorate = PHARMACIES[
            batch_idx % len(PHARMACIES)
        ]

        if batch_idx < 35:
            split = "train"
        elif batch_idx < 42:
            split = "validation"
        else:
            split = "test"

        # Different seasonal conditions
        month = 1 + batch_idx % 12

        start = pd.Timestamp(
            year=2026,
            month=month,
            day=1,
            tz="UTC",
        )

        timestamps = pd.date_range(
            start=start,
            periods=READINGS_PER_BATCH,
            freq="5min",
        )

        hours = np.arange(READINGS_PER_BATCH) / 12

        seasonal = 0.35 * np.cos(
            2 * np.pi * (month - 7) / 12
        )

        daily_cycle = 0.7 * np.sin(
            2 * np.pi * hours / 24
        )

        batch_offset = rng.uniform(-0.4, 0.4)

        noise = rng.normal(
            0, 0.18, READINGS_PER_BATCH
        )

        temperature = (
            5.0
            + seasonal
            + daily_cycle
            + batch_offset
            + noise
        )

        # Normal short door-opening events
        for _ in range(10):
            pos = rng.integers(
                20, READINGS_PER_BATCH - 10
            )
            temperature[pos:pos + 6] += np.linspace(
                rng.uniform(0.3, 1.0), 0, 6
            )

        labels = np.zeros(
            READINGS_PER_BATCH, dtype=int
        )

        anomaly_types = np.full(
            READINGS_PER_BATCH,
            "normal",
            dtype=object,
        )

        # Training uses normal observations only.
        # Validation and test contain injected faults.
        if split != "train":

            for j, anomaly in enumerate(ANOMALIES):

                pos = int(
                    100 + j * 280 + rng.integers(0, 80)
                )

                length = int(rng.integers(20, 45))

                if anomaly == "thermal_spike":
                    length = int(rng.integers(1, 5))

                end = pos + length

                if anomaly == "refrigeration_failure":
                    temperature[pos:end] += rng.uniform(
                        3.0, 6.0
                    )

                elif anomaly == "accidental_freezing":
                    temperature[pos:end] -= rng.uniform(
                        3.5, 6.0
                    )

                elif anomaly == "thermal_drift":
                    temperature[pos:end] += np.linspace(
                        0.2, rng.uniform(3.0, 5.0), length
                    )

                elif anomaly == "stuck_sensor":
                    temperature[pos:end] = temperature[pos]

                elif anomaly == "thermal_spike":
                    temperature[pos:end] += rng.uniform(
                        4.0, 7.0
                    )

                elif anomaly == "noisy_sensor":
                    temperature[pos:end] += rng.normal(
                        0, 2.5, length
                    )

                labels[pos:end] = 1
                anomaly_types[pos:end] = anomaly

        frame = pd.DataFrame({
            "timestamp": timestamps,
            "gtin": "06130000123455",
            "lot_number": f"ML-LOT-{batch_idx + 1:03d}",
            "pharmacy_node": pharmacy,
            "governorate": governorate,
            "temperature_c": np.round(temperature, 3),
            "anomaly_type": anomaly_types,
            "is_anomaly": labels,
            "split": split,
        })

        frames.append(frame)

    return pd.concat(frames, ignore_index=True)


def validate_dataset(df):
    assert len(df) == 100000
    assert df.isna().sum().sum() == 0
    assert np.isfinite(df["temperature_c"]).all()

    assert not df.duplicated(
        subset=["lot_number", "timestamp"]
    ).any()

    assert df["lot_number"].nunique() == 50

    assert set(df["is_anomaly"].unique()) == {0, 1}

    train = df[df["split"] == "train"]
    val = df[df["split"] == "validation"]
    test = df[df["split"] == "test"]

    assert train["is_anomaly"].sum() == 0

    assert set(train["lot_number"]).isdisjoint(
        val["lot_number"]
    )

    assert set(train["lot_number"]).isdisjoint(
        test["lot_number"]
    )

    assert set(val["lot_number"]).isdisjoint(
        test["lot_number"]
    )

    assert val["is_anomaly"].sum() > 0
    assert test["is_anomaly"].sum() > 0

    print("[PASS] Dataset validation")
    print("[PASS] No missing values")
    print("[PASS] No duplicate readings")
    print("[PASS] Independent batch splits")
    print("[PASS] Labeled synthetic anomalies")


if __name__ == "__main__":
    df = generate_dataset()
    validate_dataset(df)

    OUTPUT.parent.mkdir(
        parents=True, exist_ok=True
    )

    df.to_csv(OUTPUT, index=False)

    print("\n===== DATASET SUMMARY =====")
    print("Observations:", len(df))
    print("Columns:", len(df.columns))
    print("Batches:", df["lot_number"].nunique())
    print("Pharmacies:", df["pharmacy_node"].nunique())
    print("Governorates:", df["governorate"].nunique())

    print("\n===== DATA SPLITS =====")
    print(df.groupby("split").size())

    print("\n===== ANOMALY DISTRIBUTION =====")
    print(df["anomaly_type"].value_counts())

    print("\n===== TEMPERATURE STATISTICS =====")
    print(df["temperature_c"].describe())

    print("\nDataset saved:", OUTPUT)
    print("===== SUCCESS =====")
