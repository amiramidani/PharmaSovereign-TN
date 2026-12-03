"""
gRPC cold-chain ingestion server for PharmaSovereign-TN (Week 1 version).
Saves each temperature packet as a ColdChainReading in PostgreSQL.
Week 2: automatic ML analysis and event persistence.
"""
import os
import sys
import time
from concurrent import futures
from datetime import datetime

import grpc
import math
from security import verify_packet

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.utils import timezone
from django.db import transaction
from tunisovereign_core.pharma_service import (
    persist_reading_analysis,
    get_engine,
)


from tunisovereign_core.models import ColdChainReading, MedicineBatch

import tunisovereign_pb2
import tunisovereign_pb2_grpc

TEMP_MIN_C = 2.0
TEMP_MAX_C = 8.0


class TelemetryIngestServicer(tunisovereign_pb2_grpc.TelemetryIngestServiceServicer):
    def StreamTelemetry(self, request_iterator, context):
        accepted = 0
        anomaly = False

        for packet in request_iterator:
            if packet.metric_type != "TEMP":
                continue

            if not math.isfinite(packet.value):
                continue

            if not verify_packet(packet):
                context.abort(
                    grpc.StatusCode.UNAUTHENTICATED,
                    "Invalid telemetry signature"
                )

            try:
                gtin, lot = packet.batch_code.split("|")
                batch = MedicineBatch.objects.get(gtin=gtin, lot_number=lot)
                if packet.governorate != batch.current_node.governorate:
                    continue

                ts = datetime.fromisoformat(packet.iso_timestamp)
                if timezone.is_naive(ts):
                    ts = timezone.make_aware(ts)
            except (ValueError, MedicineBatch.DoesNotExist):
                continue  # unknown batch or bad packet: skip it

            with transaction.atomic():

                locked_batch = (
                    MedicineBatch.objects.select_for_update()
                    .get(pk=batch.pk)
                )

                if (
                    packet.governorate
                    != locked_batch.current_node.governorate
                ):
                    continue

                reading = ColdChainReading.objects.filter(
                    batch=locked_batch,
                    timestamp=ts,
                ).first()

                if reading is not None:

                    if float(reading.temperature_c) != float(packet.value):
                        context.abort(
                            grpc.StatusCode.ALREADY_EXISTS,
                            "Conflicting reading for this timestamp",
                        )

                    outcome = persist_reading_analysis(reading.pk)

                else:

                    if ColdChainReading.objects.filter(
                        batch=locked_batch,
                        timestamp__gt=ts,
                    ).exists():
                        context.abort(
                            grpc.StatusCode.FAILED_PRECONDITION,
                            "Out-of-order telemetry",
                        )

                    reading = ColdChainReading.objects.create(
                        batch=locked_batch,
                        timestamp=ts,
                        temperature_c=packet.value,
                    )

                    outcome = persist_reading_analysis(reading.pk)

                    accepted += 1

                if outcome["analysis"]["is_detected_anomaly"]:
                    anomaly = True

        return tunisovereign_pb2.IngestAck(
            accepted_count=accepted,
            anomaly_triggered=anomaly,
            agent_thread_id="",
        )

    def TriggerUrgentAudit(self, request, context):
        # The real audit (LangGraph + blockchain) comes in Week 3.
        context.abort(grpc.StatusCode.UNIMPLEMENTED, "Available in Week 3")


def serve(port: int = 50051):
    get_engine()

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    tunisovereign_pb2_grpc.add_TelemetryIngestServiceServicer_to_server(
        TelemetryIngestServicer(), server
    )
    server.add_insecure_port(f"[::]:{port}")
    server.start()
    print(f"[PharmaSovereign gRPC Server] Listening on port {port}...")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    serve()