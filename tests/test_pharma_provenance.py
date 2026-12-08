import base64
import copy
import unittest
from datetime import datetime, timedelta, timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from agent.pharma_provenance import canonical_payload, verify_attestations


def b64(raw):
    return base64.b64encode(raw).decode('ascii')


class TestSignedClaims(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,7,12,tzinfo=timezone.utc)
        self.expected = dict(schema='pharma-attestation-v1', anchor_id=1,
            transfer_id=2,batch_id=3,gtin='00000090000010',lot_number='LOT-1',
            expiry_date='2027-12-07',source_id='source',destination_id='dest',
            quantity=10,synthetic=True)
        self.claim = dict(self.expected, issued_at=self.now.isoformat(),
                          expires_at=(self.now+timedelta(hours=1)).isoformat())
        self.keys = {r: Ed25519PrivateKey.generate() for r in ('MANUFACTURER','CUSTODIAN')}
        self.registry = {r:{'role':r,'public_key':b64(k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)),
                            'source_id':'source','gtins':['00000090000010']} for r,k in self.keys.items()}

    def envelope(self):
        return {'claim':copy.deepcopy(self.claim),'signatures':[
            {'role':r,'key_id':r,'signature':b64(k.sign(canonical_payload(self.claim,r,r)))}
            for r,k in self.keys.items()]}

    def verify(self, envelope=None, registry=None, now=None):
        result = verify_attestations(envelope if envelope is not None else self.envelope(),
                                     self.expected, self.registry if registry is None else registry,
                                     now=now or self.now)
        self.assertFalse(result['execution_allowed'])
        self.assertFalse(result['action_executed'])
        self.assertFalse(result['zk_proof_generated'])
        return result['signatures_verified']

    def test_valid_two_authorities(self): self.assertTrue(self.verify())
    def test_tampered_quantity(self):
        e=self.envelope(); e['claim']['quantity']=11; self.assertFalse(self.verify(e))
    def test_tampered_destination(self):
        e=self.envelope(); e['claim']['destination_id']='other'; self.assertFalse(self.verify(e))
    def test_tampered_signature(self):
        e=self.envelope(); e['signatures'][0]['signature']=b64(bytes(64)); self.assertFalse(self.verify(e))
    def test_unknown_issuer(self): self.assertFalse(self.verify(registry={}))
    def test_expired(self): self.assertFalse(self.verify(now=self.now+timedelta(hours=2)))
    def test_future_issued(self): self.assertFalse(self.verify(now=self.now-timedelta(seconds=1)))
    def test_wrong_scope(self):
        self.registry['CUSTODIAN']['source_id']='other'; self.assertFalse(self.verify())
    def test_wrong_manufacturer(self):
        self.registry['MANUFACTURER']['gtins']=[]; self.assertFalse(self.verify())
    def test_missing_signature(self):
        e=self.envelope(); e['signatures'].pop(); self.assertFalse(self.verify(e))
    def test_same_key_two_roles(self):
        self.keys['CUSTODIAN']=self.keys['MANUFACTURER']
        self.registry['CUSTODIAN']['public_key']=self.registry['MANUFACTURER']['public_key']
        self.assertFalse(self.verify())
    def test_synthetic_flag_cannot_be_changed(self):
        self.claim['synthetic']=False; self.assertFalse(self.verify())
    def test_boolean_quantity(self):
        self.claim['quantity']=True; self.assertFalse(self.verify())
    def test_replay_other_transfer(self):
        self.expected['transfer_id']=4; self.assertFalse(self.verify())
