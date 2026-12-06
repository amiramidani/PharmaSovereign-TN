"""Regression excluding explicit live-chain integration suites; fail closed on real Web3 HTTP calls."""
import os
import sys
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
from web3 import HTTPProvider

DB = 'test_tunisovereign_db'
# Both the parent and subprocesses must target only the existing isolated test database.
assert settings.DATABASES['default']['NAME'] == DB, 'Unexpected DB configuration; aborting'
assert len(settings.DATABASES) == 1, 'Unexpected additional database'
settings.DATABASES['default'].setdefault('TEST', {})['NAME'] = DB
with connections['default'].cursor() as cursor:
    cursor.execute('SELECT current_database()')
    assert cursor.fetchone()[0] == DB, 'Not the test database'
connections.close_all()
print('[OK] Only test_tunisovereign_db configured', flush=True)

def block_rpc(*args, **kwargs):
    raise RuntimeError('Real Web3 HTTP RPC forbidden in regression run')

excluded = {'test_pharma_anchor_integration', 'test_pharma_end_to_end', 'test_pharma_custody_e2e'}
labels = []
for path in sorted((ROOT / 'backend/tunisovereign_core').glob('test_*.py')):
    if path.stem not in excluded:
        labels.append('tunisovereign_core.' + path.stem)
print('Excluded real-chain suites:', ', '.join(sorted(excluded)), flush=True)
if '--bootstrap' in sys.argv[1:]:
    labels = ['tunisovereign_core.test_pharma_bootstrap']
elif '--transfer-proposal' in sys.argv[1:]:
    labels = ['tunisovereign_core.test_pharma_transfer_proposal']
elif '--week1-custody' in sys.argv[1:]:
    labels = ['tunisovereign_core.test_week2_api.PharmaAPITests.test_09_custody_transfer']
elif '--week1-security' in sys.argv[1:]:
    labels = ['tunisovereign_core.test_week2_api.PharmaAPITests',
              'tunisovereign_core.test_pharma_registration_security']
print('Django test labels:', len(labels), flush=True)
# Any further real Web3 call will fail, rather than touching the main chain.
with patch.object(HTTPProvider, 'make_request', block_rpc):
    if '--unit' in sys.argv[1:]:
        import unittest
        suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'), pattern='test_*.py')
        outcome = unittest.TextTestRunner(verbosity=2).run(suite)
        sys.exit(0 if outcome.wasSuccessful() else 1)
    # Imported TestCase subclasses can bring real-chain tests back into discovery.
    # Mark only the observed live-chain methods skipped, preserving every other test.
    import unittest
    from tunisovereign_core.test_pharma_anchor_integration import TestPharmaAnchorIntegration
    from tunisovereign_core.test_pharma_recovery import TestPharmaRecovery
    for cls, method in (
        (TestPharmaAnchorIntegration, 'test_real_blockchain_and_postgresql'),
        (TestPharmaRecovery, 'test_real_transaction_recovery_after_interruption'),
    ):
        setattr(cls, method, unittest.skip('Run separately on isolated Anvil')(getattr(cls, method)))
    call_command('test', *labels, keepdb=True, interactive=False, verbosity=2)
