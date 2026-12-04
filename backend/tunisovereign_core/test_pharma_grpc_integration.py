"""Multi-batch pharmaceutical gRPC integration tests."""

import sys
from pathlib import Path
from datetime import timedelta, datetime, timezone as dt_timezone
from concurrent import futures

import grpc

from django.test import TransactionTestCase
from django.db import connections
from django.utils import timezone

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "grpc_service"))

import tunisovereign_pb2_grpc

from server import TelemetryIngestServicer

from simulator.tunisian_simulator import (
    make_multi_batch_packets,
)

from .models import (
    PharmacyNode,
    MedicineBatch,
    ColdChainReading,
    AnomalyAndForecastEvent,
)


class PharmaGRPCIntegrationTests(TransactionTestCase):

    def setUp(self):

        class DatabaseSafeExecutor(futures.ThreadPoolExecutor):

            def submit(self, fn, /, *args, **kwargs):

                def wrapped():
                    try:
                        return fn(*args, **kwargs)
                    finally:
                        connections.close_all()

                return super().submit(wrapped)

        self.executor = DatabaseSafeExecutor(
            max_workers=4
        )

        self.server = grpc.server(self.executor)

        tunisovereign_pb2_grpc.add_TelemetryIngestServiceServicer_to_server(
            TelemetryIngestServicer(),
            self.server,
        )

        port = self.server.add_insecure_port(
            "127.0.0.1:0"
        )

        self.assertGreater(port, 0)

        self.server.start()

        self.channel = grpc.insecure_channel(
            f"127.0.0.1:{port}"
        )

        grpc.channel_ready_future(
            self.channel
        ).result(timeout=15)

        self.stub = (
            tunisovereign_pb2_grpc
            .TelemetryIngestServiceStub(self.channel)
        )

        self.configurations = []

        for index, (region, scenario) in enumerate([
            ("Tunis", "normal"),
            ("Sfax", "overheating"),
            ("Jendouba", "freezing"),
        ]):

            node = PharmacyNode.objects.create(
                name=f"gRPC Test {region}",
                governorate=region,
            )

            lot = f"GRPC-TEST-{index}"

            MedicineBatch.objects.create(
                current_node=node,
                gtin="00000090000018",
                lot_number=lot,
                expiry_date=(
                    timezone.localdate()
                    + timedelta(days=365)
                ),
                assigned_governorate=region,
            )

            self.configurations.append({
                "batch_code": (
                    f"00000090000018|{lot}"
                ),
                "governorate": region,
                "scenario": scenario,
            })

    def tearDown(self):

        self.channel.close()
        self.server.stop(0).wait()
        self.executor.shutdown(wait=True)
        connections.close_all()

        super().tearDown()

    def packets(self):

        return list(
            make_multi_batch_packets(
                self.configurations,
                n=60,
                seed=42,
                start=datetime(
                    2026, 11, 19,
                    12, 0,
                    tzinfo=dt_timezone.utc,
                ),
            )
        )

    def test_real_grpc_multi_batch_pipeline(self):

        packets = self.packets()

        self.assertEqual(len(packets), 180)

        ack = self.stub.StreamTelemetry(
            iter(packets),
            timeout=180,
        )

        self.assertEqual(
            ack.accepted_count,
            180,
        )

        self.assertTrue(
            ack.anomaly_triggered
        )

        self.assertEqual(
            ColdChainReading.objects.count(),
            180,
        )

        for batch in MedicineBatch.objects.all():

            self.assertEqual(
                ColdChainReading.objects.filter(
                    batch=batch
                ).count(),
                60,
            )

        self.assertTrue(
            AnomalyAndForecastEvent.objects.filter(
                thermal_excursion=True
            ).exists()
        )

        before = (
            AnomalyAndForecastEvent.objects.count()
        )

        replay = self.stub.StreamTelemetry(
            iter(packets),
            timeout=180,
        )

        self.assertEqual(
            replay.accepted_count,
            0,
        )

        self.assertEqual(
            ColdChainReading.objects.count(),
            180,
        )

        self.assertEqual(
            AnomalyAndForecastEvent.objects.count(),
            before,
        )

        print("[PASS] Real gRPC streaming")
        print("[PASS] Three pharmaceutical batches")
        print("[PASS] 180 PostgreSQL readings")
        print("[PASS] ML thermal events persisted")
        print("[PASS] Identical replay creates no duplicates")

    def test_tampered_signature_rejected(self):

        packet = self.packets()[0]

        packet.value += 1

        with self.assertRaises(grpc.RpcError) as error:

            self.stub.StreamTelemetry(
                iter([packet]),
                timeout=30,
            )

        self.assertEqual(
            error.exception.code(),
            grpc.StatusCode.UNAUTHENTICATED,
        )

        self.assertEqual(
            ColdChainReading.objects.count(),
            0,
        )

        print("[PASS] Tampered telemetry rejected")
