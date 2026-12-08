"""Run the two historical ledger integration tests only on a fresh, isolated Anvil."""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'backend'), str(ROOT / 'grpc_service')]
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
os.environ['POSTGRES_DB'] = 'test_tunisovereign_db'
os.environ['PHARMA_DARJA_HYBRID'] = '0'
os.environ['PHARMA_RUN_CUSTODY_E2E'] = '0'

import django
django.setup()
from django.conf import settings
from django.db import connections
from django.core.management import call_command
from web3 import Web3, HTTPProvider
from contracts import pharma_blockchain_client as blockchain
from scripts import deploy_pharma_contract as deployment

DB = 'test_tunisovereign_db'
if len(settings.DATABASES) != 1 or settings.DATABASES['default']['NAME'] != DB:
    raise RuntimeError('Isolated test database required')
settings.DATABASES['default'].setdefault('TEST', {})['NAME'] = DB
with connections['default'].cursor() as cursor:
    cursor.execute('SELECT current_database()')
    if cursor.fetchone()[0] != DB:
        raise RuntimeError('Wrong database')
connections.close_all()

# Use 31337 only for compatibility with the historical client and assertions.
# The endpoint and genesis must be different from the application chain.
URL = 'http://host.docker.internal:18547'
main_metadata = json.loads(blockchain.DEPLOYMENT.read_text())
original_rpc = HTTPProvider.make_request

def isolated_rpc(self, method, params):
    if str(self.endpoint_uri).rstrip('/') != URL:
        raise RuntimeError('Non-isolated Web3 endpoint forbidden')
    return original_rpc(self, method, params)

def block_batch(*args, **kwargs):
    raise RuntimeError('Batch Web3 RPC forbidden in isolated test')

with tempfile.TemporaryDirectory(prefix='pharma-ledger-tests-') as tmp:
    metadata = Path(tmp) / 'isolated.json'
    with patch.object(HTTPProvider, 'make_request', isolated_rpc),          patch.object(HTTPProvider, 'make_batch_request', block_batch),          patch.object(blockchain, 'RPC_URL', URL),          patch.object(blockchain, 'DEPLOYMENT', metadata),          patch.object(deployment, 'RPC_URL', URL),          patch.object(deployment, 'DEPLOYMENT', metadata):
        w3 = Web3(HTTPProvider(URL, request_kwargs={'timeout': 15}))
        if not w3.is_connected() or w3.eth.chain_id != 31337:
            raise RuntimeError('Isolated compatibility chain unavailable')
        genesis = Web3.to_hex(w3.eth.get_block(0)['hash'])
        if genesis.lower() == main_metadata['genesis_hash'].lower():
            raise RuntimeError('Genesis matches application chain; aborting')
        if w3.eth.block_number != 0:
            raise RuntimeError('A fresh test chain is required; no deployment performed')
        print('[OK] Isolated endpoint, distinct genesis and test database verified', flush=True)
        deployment.deploy()
        call_command('test',
            'tunisovereign_core.test_pharma_anchor_integration.TestPharmaAnchorIntegration.test_real_blockchain_and_postgresql',
            'tunisovereign_core.test_pharma_recovery.TestPharmaRecovery.test_real_transaction_recovery_after_interruption',
            keepdb=True, interactive=False, verbosity=2)
