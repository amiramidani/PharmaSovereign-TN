import hashlib
import hmac
import json
import os


def sign_packet(packet):
    secret = os.environ["GRPC_HMAC_SECRET"]

    payload = json.dumps(
        [
            packet.batch_code,
            packet.governorate,
            packet.metric_type,
            packet.value,
            packet.iso_timestamp,
        ],
        separators=(",", ":"),
        allow_nan=False,
    )

    return hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()


def verify_packet(packet):
    return hmac.compare_digest(
        packet.signature_hmac,
        sign_packet(packet),
    )
