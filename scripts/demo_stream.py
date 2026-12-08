"""Send a new SYNTHETIC overheating sequence for LOT-001, slowly, over gRPC."""
import os
import time
from datetime import timedelta

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

import grpc
import tunisovereign_pb2_grpc
from simulator.tunisian_simulator import make_scenario_packets
from tunisovereign_core.models import ColdChainReading

last = (ColdChainReading.objects.filter(batch__lot_number="LOT-001")
        .order_by("-timestamp").first())
start = last.timestamp + timedelta(minutes=5) if last else None


def packets():
    for packet in make_scenario_packets("06130000123455|LOT-001", "Tunis", "overheating",
                                        n=30, start=start, fault_start=15, fault_len=8):
        time.sleep(1)
        yield packet


stub = tunisovereign_pb2_grpc.TelemetryIngestServiceStub(
    grpc.insecure_channel("grpc-service:50051"))
print(stub.StreamTelemetry(packets()))
