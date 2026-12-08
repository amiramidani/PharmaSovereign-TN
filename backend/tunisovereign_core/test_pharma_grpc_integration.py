"""Multi-batch pharmaceutical gRPC integration tests."""

import sys
import os
from unittest.mock import patch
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
    AgentLoopExecution,
    StakeholderUser,
    CustodyTransfer,
    OnChainZKReceipt,
)


class PharmaGRPCIntegrationTests(TransactionTestCase):

    def setUp(self):

        StakeholderUser.objects.create_user(
            username="grpc-integration-agent",
            password=None,
            role=StakeholderUser.Role.AGENT_SERVICE,
        )
        config_patch = patch.dict(os.environ, {
            "PHARMA_GRPC_AGENT_USERNAME": "grpc-integration-agent",
        })
        config_patch.start()
        self.addCleanup(config_patch.stop)
        mcp_patch = patch(
            "agent.pharma_mcp_client.PharmaMCPClient.call",
            side_effect=self.mock_mcp,
        )
        self.mcp_mock = mcp_patch.start()
        self.addCleanup(mcp_patch.stop)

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

    def mock_mcp(self, name, arguments):
        if name == "verify_medicine_batch":
            batch = MedicineBatch.objects.select_related("current_node").get(
                gtin=arguments["gtin"], lot_number=arguments["lot_number"],
            )
            return {
                "registered": True,
                "batch_id": str(batch.pk),
                "gtin": batch.gtin,
                "lot_number": batch.lot_number,
                "governorate": batch.current_node.governorate,
                "expiry_date": batch.expiry_date.isoformat(),
            }
        if name == "get_cold_chain_alerts":
            return {"alerts": []}
        raise AssertionError(f"Unexpected MCP call {name}")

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

        self.assertTrue(ack.agent_thread_id)
        executions = AgentLoopExecution.objects.filter(trigger_source="GRPC_ANOMALY")
        self.assertGreaterEqual(executions.count(), 2)
        self.assertLessEqual(executions.count(), 3)
        self.assertEqual(executions.count(), executions.values("anomaly_event__batch_id").distinct().count())
        self.assertTrue(executions.filter(thread_id=ack.agent_thread_id).exists())
        for execution in executions:
            self.assertIsNotNone(execution.anomaly_event_id)
            self.assertEqual(execution.parsed_intent_json["intent"], "CHECK_COLD_CHAIN")
            self.assertEqual(execution.parsed_intent_json["processing_status"], "CONTEXT_READY")
            self.assertFalse(execution.parsed_intent_json["action_executed"])
            self.assertFalse(execution.parsed_intent_json["execution_allowed"])
            self.assertEqual(execution.parsed_intent_json["trigger_event"]["event_id"], execution.anomaly_event_id)
            self.assertIn("verify_medicine_batch", execution.mcp_tools_invoked)
            self.assertIn("get_cold_chain_alerts", execution.mcp_tools_invoked)
        execution_count = executions.count()
        call_count = self.mcp_mock.call_count
        before = AnomalyAndForecastEvent.objects.count()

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

        self.assertEqual(replay.agent_thread_id, ack.agent_thread_id)
        self.assertEqual(executions.count(), execution_count)
        self.assertEqual(self.mcp_mock.call_count, call_count)
        self.assertEqual(CustodyTransfer.objects.count(), 0)
        self.assertEqual(OnChainZKReceipt.objects.count(), 0)
        print("[PASS] LangGraph and anomaly trace linked")
        print("[PASS] Replay creates no duplicate agent executions")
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


    def test_agent_mcp_failure_preserves_reading(self):
        self.mcp_mock.side_effect = ConnectionError("Simulated MCP outage")
        packet = next(p for p in self.packets() if p.value < 2 or p.value > 8)
        ack = self.stub.StreamTelemetry(iter([packet]), timeout=30)
        self.assertEqual(ack.accepted_count, 1)
        self.assertTrue(ack.anomaly_triggered)
        self.assertTrue(ack.agent_thread_id)
        self.assertEqual(ColdChainReading.objects.count(), 1)
        execution = AgentLoopExecution.objects.get(thread_id=ack.agent_thread_id)
        self.assertEqual(execution.parsed_intent_json["processing_status"], "CONTEXT_ERROR")
        self.assertFalse(execution.parsed_intent_json["execution_allowed"])
        self.assertEqual(CustodyTransfer.objects.count(), 0)
        self.assertEqual(OnChainZKReceipt.objects.count(), 0)

    def test_missing_service_identity_preserves_reading(self):
        packet = next(p for p in self.packets() if p.value < 2 or p.value > 8)
        with patch.dict(os.environ, {"PHARMA_GRPC_AGENT_USERNAME": ""}):
            ack = self.stub.StreamTelemetry(iter([packet]), timeout=30)
        self.assertEqual(ack.accepted_count, 1)
        self.assertTrue(ack.anomaly_triggered)
        self.assertEqual(ack.agent_thread_id, "")
        self.assertEqual(ColdChainReading.objects.count(), 1)
        self.assertEqual(AgentLoopExecution.objects.count(), 0)
        self.mcp_mock.assert_not_called()

    def test_authenticated_urgent_audit(self):
        import tunisovereign_pb2
        from rest_framework_simplejwt.tokens import AccessToken

        packet = next(p for p in self.packets() if p.value < 2 or p.value > 8)
        ack = self.stub.StreamTelemetry(iter([packet]), timeout=30)
        execution = AgentLoopExecution.objects.get(thread_id=ack.agent_thread_id)
        event = execution.anomaly_event
        payload = tunisovereign_pb2.AuditRequest(
            batch_code=packet.batch_code, reason="Verify thermal excursion",
        )
        admin = StakeholderUser.objects.create_user(
            username="urgent-admin", role="NATIONAL_ADMIN",
        )
        pharmacist = StakeholderUser.objects.create_user(
            username="urgent-pharmacist", role="PHARMACIST",
        )
        def metadata(user, identifier):
            return (("authorization", "Bearer " + str(AccessToken.for_user(user))),
                    ("x-event-id", str(identifier)))
        def denied(code, md):
            with self.assertRaises(grpc.RpcError) as error:
                self.stub.TriggerUrgentAudit(payload, metadata=md, timeout=30)
            self.assertEqual(error.exception.code(), code)
        denied(grpc.StatusCode.UNAUTHENTICATED, ())
        denied(grpc.StatusCode.PERMISSION_DENIED, metadata(pharmacist, event.pk))
        denied(grpc.StatusCode.INVALID_ARGUMENT, metadata(admin, 0))
        denied(grpc.StatusCode.NOT_FOUND, metadata(admin, event.pk + 999999))
        before = AgentLoopExecution.objects.count()
        calls = self.mcp_mock.call_count
        for _ in range(2):
            response, call = self.stub.TriggerUrgentAudit.with_call(
                payload, metadata=metadata(admin, event.pk), timeout=30,
            )
            self.assertEqual(response.status, "AUDIT_RECORDED")
            self.assertEqual(response.tx_hash, "")
            self.assertEqual(dict(call.trailing_metadata())["agent-thread-id"], ack.agent_thread_id)
        self.assertEqual(AgentLoopExecution.objects.count(), before)
        self.assertEqual(self.mcp_mock.call_count, calls)
        self.assertEqual(CustodyTransfer.objects.count(), 0)
        self.assertEqual(OnChainZKReceipt.objects.count(), 0)
