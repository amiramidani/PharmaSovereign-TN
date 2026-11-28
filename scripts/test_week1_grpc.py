import sys
import grpc

sys.path.insert(0, "/app/grpc_service")
sys.path.insert(0, "/app")

from simulator.tunisian_simulator import make_packets
import tunisovereign_pb2_grpc

channel = grpc.insecure_channel("grpc-service:50051")
stub = tunisovereign_pb2_grpc.TelemetryIngestServiceStub(channel)

packet = next(make_packets())

# Modification de la temperature apres signature
packet.value = 99.0

try:
    stub.StreamTelemetry(iter([packet]), timeout=10)
except grpc.RpcError as exc:
    assert exc.code() == grpc.StatusCode.UNAUTHENTICATED, exc
    print("[PASS] Tampered packet rejected")
else:
    raise AssertionError("Invalid signature accepted")
finally:
    channel.close()

print("===== HMAC TEST PASSED =====")
