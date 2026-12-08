"""Explicit integration tests on a fresh dedicated Anvil; never on the application chain."""
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend"), str(ROOT / "grpc_service")]
os.environ.update(DJANGO_SETTINGS_MODULE="config.settings", POSTGRES_DB="test_tunisovereign_db", PHARMA_RUN_ISOLATED_E2E="1", PHARMA_DARJA_HYBRID="0", PHARMA_ISOLATED_TEST_RPC="http://host.docker.internal:18548")
import django
django.setup()
from django.conf import settings
from django.db import connections
from django.core.management import call_command
from web3 import Web3, HTTPProvider
from contracts import pharma_blockchain_client as blockchain
from tunisovereign_core import pharma_test_blockchain as isolated

DB = "test_tunisovereign_db"
if len(settings.DATABASES) != 1 or settings.DATABASES["default"]["NAME"] != DB:
    raise RuntimeError("Isolated DB required")
settings.DATABASES["default"].setdefault("TEST", {})["NAME"] = DB
with connections["default"].cursor() as cursor:
    cursor.execute("SELECT current_database()")
    if cursor.fetchone()[0] != DB:
        raise RuntimeError("Wrong database")
connections.close_all()
URL = os.environ["PHARMA_ISOLATED_TEST_RPC"]
original_rpc = HTTPProvider.make_request

def checked_rpc(self, method, params):
    if str(self.endpoint_uri).rstrip("/") != URL:
        raise RuntimeError("Non-isolated endpoint forbidden")
    return original_rpc(self, method, params)

def no_batch(*args, **kwargs):
    raise RuntimeError("Batch RPC forbidden")

with tempfile.TemporaryDirectory(prefix="pharma-full-e2e-") as tmp:
    with patch.object(HTTPProvider, "make_request", checked_rpc), patch.object(HTTPProvider, "make_batch_request", no_batch), patch.object(isolated, "ROOT", Path(tmp)):
        w3 = Web3(HTTPProvider(URL, request_kwargs={"timeout": 15}))
        if not w3.is_connected() or w3.eth.chain_id != 31338 or w3.eth.block_number != 0:
            raise RuntimeError("Fresh isolated chain 31338 required")
        artifact = json.loads(blockchain.ARTIFACT.read_text())
        sender = w3.eth.accounts[0]
        factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"]["object"])
        receipt = w3.eth.wait_for_transaction_receipt(factory.constructor(sender).transact({"from": sender}), timeout=60)
        if receipt["status"] != 1:
            raise RuntimeError("Test deployment failed")
        address = receipt["contractAddress"]
        contract = w3.eth.contract(address=address, abi=artifact["abi"])
        # Historical fixtures expect exactly one pre-existing synthetic certificate.
        baseline = secrets.token_bytes(32)
        tx = contract.functions.anchorCustodyCommitment(baseline).transact({"from": sender})
        if w3.eth.wait_for_transaction_receipt(tx, timeout=60)["status"] != 1 or contract.functions.totalAnchored().call() != 1:
            raise RuntimeError("Baseline setup failed")
        metadata = Path(tmp) / "contracts/deployments/anvil.commitment-test.local.json"
        metadata.parent.mkdir(parents=True)
        metadata.write_text(json.dumps({"chain_id": 31338, "genesis_hash": Web3.to_hex(w3.eth.get_block(0)["hash"]), "contract_address": address, "verifier": sender, "runtime_code_hash": Web3.to_hex(Web3.keccak(w3.eth.get_code(address)))}))
        print("[OK] Dedicated chain and synthetic baseline verified", flush=True)
        call_command("test", "tunisovereign_core.test_pharma_end_to_end.TestPharmaEndToEnd", keepdb=True, interactive=False, verbosity=2)
