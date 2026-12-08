"""
Cold-chain temperature simulator for PharmaSovereign-TN.
Sends 60 readings (one every 5 simulated minutes) over gRPC.
Normal: 3-7 C with a daily wave. Injected fault: 10 readings run too warm.
"""
import math
import os
import random
import sys
from datetime import datetime, timedelta, timezone

import grpc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "grpc_service"))

import tunisovereign_pb2
import tunisovereign_pb2_grpc
from dotenv import load_dotenv
from security import sign_packet

load_dotenv(os.path.join(ROOT, ".env"))

BATCH_CODE = "06130000123455|LOT-001"
GOVERNORATE = "Tunis"

# random.seed(42)  # same seed = same data every run (reproducible)


def make_packets(n=60, fault_start=40, fault_len=10):
    rng = random.Random(42)
    start = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)
    for i in range(n):
        ts = start + timedelta(minutes=5 * i)
        hour = ts.hour + ts.minute / 60
        temp = 5.0 + 1.5 * math.sin(2 * math.pi * (hour - 8) / 24)
        temp += rng.gauss(0, 0.2)
        if fault_start <= i < fault_start + fault_len:
            temp += 6.0  # fridge failure
        packet = tunisovereign_pb2.TelemetryPacket(
            batch_code=BATCH_CODE,
            governorate=GOVERNORATE,
            metric_type="TEMP",
            value=round(temp, 2),
            iso_timestamp=ts.isoformat(),
            signature_hmac="",
        )
        packet.signature_hmac = sign_packet(packet)
        yield packet



SCENARIOS = (
    "normal",
    "overheating",
    "freezing",
    "drift",
    "spike",
    "stuck_sensor",
)


def make_scenario_packets(
    batch_code,
    governorate,
    scenario="normal",
    n=60,
    seed=42,
    start=None,
    fault_start=40,
    fault_len=10,
):

    if scenario not in SCENARIOS:
        raise ValueError("Unknown scenario")

    if n <= 0 or fault_start < 0 or fault_len <= 0:
        raise ValueError("Invalid simulation parameters")

    if not batch_code or "|" not in batch_code:
        raise ValueError("Invalid batch code")

    if not governorate:
        raise ValueError("Governorate is required")

    rng = random.Random(seed)

    if start is None:
        start = datetime(
            2026, 11, 19, 12, 0,
            tzinfo=timezone.utc,
        )

    if start.utcoffset() is None:
        raise ValueError("Timezone required")

    for i in range(n):

        ts = start + timedelta(minutes=5 * i)

        hour = ts.hour + ts.minute / 60

        temp = (
            5.0
            + 1.5 * math.sin(
                2 * math.pi * (hour - 8) / 24
            )
            + rng.gauss(0, 0.2)
        )

        temp = max(3.0, min(7.0, temp))

        active = (
            fault_start <= i
            < fault_start + fault_len
        )

        if active:

            if scenario == "overheating":
                temp += 6.0

            elif scenario == "freezing":
                temp -= 7.0

            elif scenario == "drift":
                temp += 0.7 * (i - fault_start + 1)

            elif scenario == "spike":
                if i == fault_start:
                    temp += 9.0

            elif scenario == "stuck_sensor":
                temp = 5.0

        packet = tunisovereign_pb2.TelemetryPacket(
            batch_code=batch_code,
            governorate=governorate,
            metric_type="TEMP",
            value=round(temp, 2),
            iso_timestamp=ts.isoformat(),
            signature_hmac="",
        )

        packet.signature_hmac = sign_packet(packet)

        yield packet


def make_multi_batch_packets(
    configurations,
    n=60,
    seed=42,
    start=None,
):

    for index, config in enumerate(configurations):

        yield from make_scenario_packets(
            batch_code=config["batch_code"],
            governorate=config["governorate"],
            scenario=config["scenario"],
            n=n,
            seed=seed + index,
            start=start,
        )


if __name__ == "__main__":
    channel = grpc.insecure_channel(os.getenv("GRPC_TARGET", "localhost:50051"))
    stub = tunisovereign_pb2_grpc.TelemetryIngestServiceStub(channel)
    ack = stub.StreamTelemetry(make_packets())
    print(ack)
