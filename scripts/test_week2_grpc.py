"""
PharmaSovereign-TN - Week 2
End-to-end gRPC and ML integration test.
"""

import os
import sys
from datetime import timedelta

import grpc

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/grpc_service")

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE", "config.settings"
)

import django
django.setup()

from django.utils import timezone

from tunisovereign_core.models import (
    MedicineBatch,
    ColdChainReading,
    AnomalyAndForecastEvent,
)

from security import sign_packet

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc


batch = MedicineBatch.objects.get(
    lot_number="LOT-001"
)

before_readings = ColdChainReading.objects.count()
before_events = AnomalyAndForecastEvent.objects.count()

latest = ColdChainReading.objects.filter(
    batch=batch
).order_by("-timestamp").first()

start = timezone.now() - timedelta(minutes=300)

if latest:
    start = max(
        start,
        latest.timestamp + timedelta(minutes=5)
    )


def make_packet(ts, value):

    packet = pb.TelemetryPacket(
        batch_code=f"{batch.gtin}|{batch.lot_number}",
        governorate=batch.current_node.governorate,
        metric_type="TEMP",
        value=value,
        iso_timestamp=ts.isoformat(),
    )

    packet.signature_hmac = sign_packet(packet)

    return packet


packets = []

for i in range(60):

    temperature = (
        10.0 if 40 <= i < 50
        else 5.0 + (i % 5) * 0.1
    )

    packets.append(
        make_packet(
            start + timedelta(minutes=5 * i),
            temperature,
        )
    )


with grpc.insecure_channel(
    "grpc-service:50051"
) as channel:

    stub = pb_grpc.TelemetryIngestServiceStub(channel)

    # 1. Automatic ingestion

    ack = stub.StreamTelemetry(
        iter(packets),
        timeout=120,
    )

    assert ack.accepted_count == 60, ack
    assert ack.anomaly_triggered is True

    print("[PASS] 60 readings accepted")
    print("[PASS] Anomaly notification returned")

    # 2. Database verification

    readings = ColdChainReading.objects.filter(
        batch=batch,
        timestamp__gte=start,
        timestamp__lte=start + timedelta(minutes=295),
    )

    assert readings.count() == 60

    events = AnomalyAndForecastEvent.objects.filter(
        source_reading__in=readings
    )

    assert events.filter(
        thermal_excursion=True
    ).count() == 10

    assert events.filter(
        detection_method="HYBRID_OR",
        isolation_forest_score__isnull=False,
    ).count() > 0

    assert events.exclude(
        temperature_forecast_json={}
    ).count() > 0

    print("[PASS] PostgreSQL ingestion verified")
    print("[PASS] All 10 thermal excursions recorded")
    print("[PASS] Automatic ML analysis verified")
    print("[PASS] Automatic forecasts verified")

    after_readings = ColdChainReading.objects.count()
    after_events = AnomalyAndForecastEvent.objects.count()

    assert after_readings == before_readings + 60

    # 3. Duplicate protection

    replay = stub.StreamTelemetry(
        iter(packets),
        timeout=120,
    )

    assert replay.accepted_count == 0
    assert ColdChainReading.objects.count() == after_readings
    assert AnomalyAndForecastEvent.objects.count() == after_events

    print("[PASS] Duplicate readings prevented")
    print("[PASS] Duplicate events prevented")

    # 4. RPC rejection helper

    def expect_error(packet, expected):

        try:
            stub.StreamTelemetry(
                iter([packet]),
                timeout=15,
            )

        except grpc.RpcError as exc:
            assert exc.code() == expected, exc

        else:
            raise AssertionError(
                f"Expected rejection: {expected}"
            )

    # 5. Invalid HMAC signature

    tampered = make_packet(
        start + timedelta(minutes=300),
        5.0,
    )

    tampered.value = 99.0

    expect_error(
        tampered,
        grpc.StatusCode.UNAUTHENTICATED,
    )

    print("[PASS] Invalid HMAC rejected")

    # 6. Conflicting measurement

    conflict = make_packet(start, 7.5)

    expect_error(
        conflict,
        grpc.StatusCode.ALREADY_EXISTS,
    )

    print("[PASS] Conflicting reading rejected")

    # 7. Out-of-order measurement

    late = make_packet(
        start + timedelta(minutes=2),
        5.0,
    )

    expect_error(
        late,
        grpc.StatusCode.FAILED_PRECONDITION,
    )

    print("[PASS] Out-of-order reading rejected")

    # 8. Final database integrity

    assert ColdChainReading.objects.count() == after_readings

    assert (
        AnomalyAndForecastEvent.objects.count()
        == after_events
    )

    print("[PASS] Database integrity preserved")


print("\n===== INTEGRATION SUMMARY =====")

print("Previous readings:", before_readings)
print("New readings:", 60)
print("Total readings:", after_readings)

print("Previous events:", before_events)
print("New events:", after_events - before_events)
print("Total events:", after_events)

print("\n===== ALL GRPC ML TESTS PASSED =====")
