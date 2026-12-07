"""
gRPC cold-chain ingestion server for PharmaSovereign-TN (Week 1 version).
Saves each temperature packet as a ColdChainReading in PostgreSQL.
Week 2: automatic ML analysis and event persistence.
"""
import os
import logging
import sys
import time
from concurrent import futures
from datetime import datetime

import grpc
import math
from security import verify_packet

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, ROOT)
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
from tunisovereign_core.pharma_grpc_trigger import dispatch_grpc_anomaly
from tunisovereign_core.pharma_diversion import record_geographic_diversion

logger = logging.getLogger(__name__)
MAX_AGENT_BATCHES_PER_STREAM = 3

import tunisovereign_pb2
import tunisovereign_pb2_grpc

TEMP_MIN_C = 2.0
TEMP_MAX_C = 8.0


class TelemetryIngestServicer(tunisovereign_pb2_grpc.TelemetryIngestServiceServicer):
    def StreamTelemetry(self, request_iterator, context):
        accepted = 0
        anomaly = False
        selected_events = {}
        limit_reached = False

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

                # HMAC was verified above. Reject malformed location claims.
                if not packet.governorate.strip() or len(packet.governorate) > 64:
                    continue

                diversion = record_geographic_diversion(
                    locked_batch, packet.governorate, ts
                )
                if diversion is not None:
                    anomaly = True
                    # Never treat an out-of-scope claim as a genuine cold-chain reading.
                    # Do not send it through the thermal-only agent dispatcher.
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
                    if outcome["event_id"] and locked_batch.pk not in selected_events:
                        if len(selected_events) < MAX_AGENT_BATCHES_PER_STREAM:
                            selected_events[locked_batch.pk] = outcome["event_id"]
                        else:
                            limit_reached = True

        # Dispatch only after telemetry transactions have committed.
        # A context failure must not roll back accepted readings.
        thread_ids = []
        for event_id in selected_events.values():
            try:
                thread_ids.append(dispatch_grpc_anomaly(event_id))
            except Exception as exc:
                logger.warning("gRPC anomaly dispatch failed for event %s: %s",
                               event_id, type(exc).__name__)
        if limit_reached:
            logger.warning("gRPC agent dispatch limit reached; all telemetry retained")

        return tunisovereign_pb2.IngestAck(
            accepted_count=accepted,
            anomaly_triggered=anomaly,
            agent_thread_id=thread_ids[0] if thread_ids else "",
        )

    def TriggerUrgentAudit(self, request, context):
        # Development RPC: explicit authenticated admin request for a
        # persisted anomaly. It never authorizes or broadcasts a transaction.
        from rest_framework_simplejwt.authentication import JWTAuthentication
        from rest_framework.exceptions import APIException
        from tunisovereign_core.pharma_anchor_service import require_administrator
        from agent.pharma_access import resolve_access
        from tunisovereign_core.models import AnomalyAndForecastEvent, AgentLoopExecution

        metadata = list(context.invocation_metadata())
        auth = [value for key, value in metadata if key == "authorization"]
        if len(auth) != 1 or not auth[0].startswith("Bearer "):
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "Bearer JWT required")
        try:
            jwt = JWTAuthentication()
            actor = jwt.get_user(jwt.get_validated_token(auth[0][7:]))
        except (APIException, ValueError, TypeError):
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid access token")
        try:
            actor = require_administrator(actor)
            access = resolve_access(actor)
        except PermissionError:
            context.abort(grpc.StatusCode.PERMISSION_DENIED, "Administrator required")

        event_ids = [value for key, value in metadata if key == "x-event-id"]
        if (len(event_ids) != 1 or not event_ids[0].isascii()
                or not event_ids[0].isdigit() or len(event_ids[0]) > 18
                or int(event_ids[0]) <= 0):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Explicit anomaly event ID required")
        if not request.reason.strip() or len(request.reason) > 500:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Audit reason required (max 500 characters)")
        event = AnomalyAndForecastEvent.objects.select_related("batch__current_node").filter(
            pk=int(event_ids[0]), source_reading__isnull=False,
            anomaly_type__in=["THERMAL_EXCURSION", "COLD_CHAIN_ANOMALY"],
        ).first()
        if (event is None or not access.allows_node(event.batch.current_node_id)
                or request.batch_code != f"{event.batch.gtin}|{event.batch.lot_number}"):
            context.abort(grpc.StatusCode.NOT_FOUND, "Matching anomaly not found")
        try:
            thread = dispatch_grpc_anomaly(event.pk)
            execution = AgentLoopExecution.objects.get(
                anomaly_event=event, thread_id=thread, trigger_source="GRPC_ANOMALY",
            )
            status = execution.parsed_intent_json.get("processing_status")
        except Exception as exc:
            logger.warning("Urgent audit failed: actor=%s event=%s type=%s",
                           actor.pk, event.pk, type(exc).__name__)
            context.abort(grpc.StatusCode.UNAVAILABLE, "Audit unavailable")
        logger.warning("Urgent audit requested: actor=%s event=%s thread=%s",
                       actor.pk, event.pk, thread)
        context.set_trailing_metadata((("agent-thread-id", thread),))
        return tunisovereign_pb2.AuditResponse(
            status="AUDIT_RECORDED" if status == "CONTEXT_READY" else "REVIEW_REQUIRED",
            tx_hash="",
        )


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
