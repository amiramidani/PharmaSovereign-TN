"""Real gRPC transport / PostgreSQL tests for geographic anomaly intake."""
from concurrent import futures
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
import os
import sys

import grpc
from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "grpc_service"))
import tunisovereign_pb2
import tunisovereign_pb2_grpc
from security import sign_packet
from server import TelemetryIngestServicer
from .models import (PharmacyNode, MedicineBatch, ColdChainReading,
                     AnomalyAndForecastEvent, CustodyTransfer, OnChainZKReceipt,
                     StakeholderUser)


class ClosingExecutor(futures.ThreadPoolExecutor):
    def submit(self, fn, /, *args, **kwargs):
        def wrapped():
            try:
                return fn(*args, **kwargs)
            finally:
                connections.close_all()
        return super().submit(wrapped)


class TestGeographicDiversion(TransactionTestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"GRPC_HMAC_SECRET": "isolated-diversion-test-key"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.executor = ClosingExecutor(max_workers=2)
        self.addCleanup(self.executor.shutdown, wait=True)
        self.server = grpc.server(self.executor)
        tunisovereign_pb2_grpc.add_TelemetryIngestServiceServicer_to_server(
            TelemetryIngestServicer(), self.server)
        port = self.server.add_insecure_port("127.0.0.1:0")
        self.assertGreater(port, 0)
        self.server.start()
        self.addCleanup(lambda: self.server.stop(0).wait())
        self.channel = grpc.insecure_channel(f"127.0.0.1:{port}")
        self.addCleanup(self.channel.close)
        grpc.channel_ready_future(self.channel).result(timeout=15)
        self.stub = tunisovereign_pb2_grpc.TelemetryIngestServiceStub(self.channel)
        self.node = PharmacyNode.objects.create(name="Diversion test", governorate="Sfax")
        self.batch = MedicineBatch.objects.create(
            current_node=self.node, gtin="00000009000018", lot_number="DIVERSION-TEST",
            expiry_date=timezone.localdate() + timedelta(days=365), assigned_governorate="Sfax")
        self.when = timezone.now()

    def packet(self, region):
        p = tunisovereign_pb2.TelemetryPacket(
            batch_code=f"{self.batch.gtin}|{self.batch.lot_number}", governorate=region,
            metric_type="TEMP", value=5.0, iso_timestamp=self.when.isoformat())
        p.signature_hmac = sign_packet(p)
        return p

    def send(self, packet):
        return self.stub.StreamTelemetry(iter([packet]), timeout=30)

    def test_authenticated_wrong_region_persists_critical_alert(self):
        ack = self.send(self.packet("Tunis"))
        self.assertEqual(ack.accepted_count, 0)
        self.assertTrue(ack.anomaly_triggered)
        self.assertEqual(ack.agent_thread_id, "")
        event = AnomalyAndForecastEvent.objects.get(batch=self.batch)
        self.assertEqual(event.anomaly_type, "GEOGRAPHIC_DIVERSION")
        self.assertEqual(event.severity, "CRITICAL")
        self.assertEqual(event.detection_method, "GEOGRAPHIC_RULE")
        self.assertEqual(event.diversion_evidence_json["reported_governorate"], "Tunis")
        self.assertEqual(event.diversion_evidence_json["assigned_governorate_at_ingestion"], "Sfax")
        self.assertFalse(event.diversion_evidence_json["physical_location_verified"])
        self.assertIsNone(event.source_reading_id)
        self.assertIsNone(event.isolation_forest_score)
        self.assertFalse(ColdChainReading.objects.exists())
        self.assertFalse(CustodyTransfer.objects.exists())
        self.assertFalse(OnChainZKReceipt.objects.exists())
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.current_node_id, self.node.pk)
        self.assertEqual(self.batch.assigned_governorate, "Sfax")
        admin = StakeholderUser.objects.create_user(username="diversion-admin", role="NATIONAL_ADMIN")
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer " + str(AccessToken.for_user(admin)))
        response = client.get(f"/api/v1/anomalies/{event.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["diversion_evidence_json"]["reported_governorate"], "Tunis")

    def test_replay_does_not_duplicate_alert(self):
        packet = self.packet("Tunis")
        self.assertTrue(self.send(packet).anomaly_triggered)
        self.assertTrue(self.send(packet).anomaly_triggered)
        self.assertEqual(AnomalyAndForecastEvent.objects.count(), 1)

    def test_bad_signature_never_creates_alert(self):
        packet = self.packet("Sfax")
        packet.governorate = "Tunis"
        with self.assertRaises(grpc.RpcError) as error:
            self.send(packet)
        self.assertEqual(error.exception.code(), grpc.StatusCode.UNAUTHENTICATED)
        self.assertFalse(AnomalyAndForecastEvent.objects.exists())
        self.assertFalse(ColdChainReading.objects.exists())

    def test_assigned_region_inconsistency_also_detected(self):
        MedicineBatch.objects.filter(pk=self.batch.pk).update(assigned_governorate="Tunis")
        ack = self.send(self.packet("Sfax"))
        self.assertTrue(ack.anomaly_triggered)
        self.assertEqual(ack.accepted_count, 0)
        self.assertEqual(AnomalyAndForecastEvent.objects.count(), 1)
        self.assertFalse(ColdChainReading.objects.exists())

    def test_valid_region_keeps_normal_ingestion(self):
        ack = self.send(self.packet("Sfax"))
        self.assertEqual(ack.accepted_count, 1)
        self.assertFalse(ack.anomaly_triggered)
        self.assertEqual(ColdChainReading.objects.count(), 1)
        self.assertFalse(AnomalyAndForecastEvent.objects.filter(anomaly_type="GEOGRAPHIC_DIVERSION").exists())
