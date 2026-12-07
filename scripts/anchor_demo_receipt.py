"""Anchor a salted commitment of one SYNTHETIC anomaly audit on local Anvil.

Not a custody transfer, not an authorization and not a zero-knowledge proof.
The custody execution gate is not used or modified.
"""
import hashlib
import hmac
import json
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from contracts.pharma_blockchain_client import PharmaBlockchainClient
from tunisovereign_core.models import AgentLoopExecution, OnChainZKReceipt


def main():
    run = (AgentLoopExecution.objects
           .filter(trigger_source="GRPC_ANOMALY", anomaly_event__isnull=False)
           .order_by("-pk").first())
    if run is None:
        print("No gRPC anomaly audit found. Trigger one first.")
        return

    receipt = OnChainZKReceipt.objects.filter(agent_execution=run).first()
    if receipt:
        print("Receipt already recorded:", receipt.tx_hash)
        return

    key = bytes.fromhex(os.environ["PHARMA_COMMITMENT_SECRET"])
    if len(key) != 32:
        raise RuntimeError("A 256-bit commitment secret is required")
    salt = hmac.new(key, f"pharma-audit-demo-v1:{run.pk}".encode(), hashlib.sha256).hexdigest()
    witness = {
        "execution_id": run.pk,
        "thread_id": run.thread_id,
        "event": run.parsed_intent_json.get("trigger_event"),
    }
    payload = json.dumps({"witness": witness, "salt": salt},
                         sort_keys=True, separators=(",", ":"))
    commitment = "0x" + hashlib.sha256(payload.encode()).hexdigest()

    client = PharmaBlockchainClient()
    result = (client.recover_anchor(commitment)
              if client.is_anchored(commitment) else client.anchor(commitment))
    if result["is_verified_on_chain"] is not True:
        raise RuntimeError("Receipt not verified")

    OnChainZKReceipt.objects.create(
        agent_execution=run,
        zk_commitment_hash=commitment,
        tx_hash=result["tx_hash"],
        block_number=result["block_number"],
        network_name=result["network_name"],
        is_verified_on_chain=True,
        public_inputs_json={
            "schema": "pharma-audit-demo-v1",
            "synthetic": True,
            "custody_transfer": False,
            "zk_proof_generated": False,
            "contract_address": result["contract_address"],
            "chain_id": result["chain_id"],
        },
    )
    print("Receipt recorded for execution", run.pk)
    print("tx_hash:", result["tx_hash"])
    print("block:", result["block_number"])


main()
