"""Verify independently signed batch and custody claims; never authorize execution."""
import base64
import binascii
import json
from datetime import datetime, timedelta, timezone
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROLES = ('MANUFACTURER', 'CUSTODIAN')
FIELDS = {'schema', 'anchor_id', 'transfer_id', 'batch_id', 'gtin', 'lot_number',
          'expiry_date', 'source_id', 'destination_id', 'quantity', 'synthetic',
          'issued_at', 'expires_at'}


def canonical_payload(claim, role, key_id):
    return b'PharmaSovereign:attestation:v1\x00' + json.dumps(
        {'claim': claim, 'role': role, 'key_id': key_id},
        sort_keys=True, separators=(',', ':'), ensure_ascii=False,
        allow_nan=False).encode('utf-8')


def _date(value):
    if not isinstance(value, str):
        raise ValueError('Invalid timestamp')
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('Timezone required')
    return result.astimezone(timezone.utc)


def verify_attestations(envelope, expected, trusted_keys, *, now=None):
    """Expected fields and trusted keys must originate on the server, not the client.

    Registry: {key_id: {'role': ..., 'public_key': base64_raw_ed25519,
                       'source_id': ... (custodian only)}}.
    A signature authenticates claims, not physical drugs or a ZK proof.
    """
    result = {'signatures_verified': False, 'claims_match': False,
              'synthetic': None, 'verified_roles': [], 'execution_allowed': False,
              'action_executed': False, 'zk_proof_generated': False}
    try:
        if not isinstance(envelope, dict) or set(envelope) != {'claim', 'signatures'}:
            raise ValueError('Invalid envelope')
        claim, signatures = envelope['claim'], envelope['signatures']
        if not isinstance(claim, dict) or set(claim) != FIELDS:
            raise ValueError('Invalid claim fields')
        if (claim['schema'] != 'pharma-attestation-v1' or
                type(claim['synthetic']) is not bool or
                type(claim['quantity']) is not int or claim['quantity'] <= 0):
            raise ValueError('Invalid claim values')
        if set(expected) != FIELDS - {'issued_at', 'expires_at'}:
            raise ValueError('Incomplete server binding')
        if any(type(claim[k]) is not type(v) or claim[k] != v for k,v in expected.items()):
            raise ValueError('Claim differs from server record')
        result['claims_match'] = True
        result['synthetic'] = claim['synthetic']
        now = now or datetime.now(timezone.utc)
        issued, expires = _date(claim['issued_at']), _date(claim['expires_at'])
        if not issued <= now < expires or expires-issued > timedelta(hours=24):
            raise ValueError('Attestation expired or invalid validity interval')
        if not isinstance(signatures, list) or len(signatures) != 2:
            raise ValueError('Two signatures required')
        roles, public_keys = set(), set()
        for signature in signatures:
            if not isinstance(signature, dict) or set(signature) != {'role','key_id','signature'}:
                raise ValueError('Invalid signature record')
            role, key_id = signature['role'], signature['key_id']
            if role not in ROLES or role in roles or not isinstance(key_id,str):
                raise ValueError('Distinct authority roles required')
            key = trusted_keys.get(key_id)
            if not isinstance(key,dict) or key.get('role') != role:
                raise ValueError('Untrusted authority')
            if role == 'CUSTODIAN' and key.get('source_id') != claim['source_id']:
                raise ValueError('Custodian not authorized for source')
            # Manufacturer trust must be scoped to this product, not merely a role.
            if role == 'MANUFACTURER' and claim['gtin'] not in key.get('gtins', []):
                raise ValueError('Manufacturer not authorized for product')
            raw = base64.b64decode(key['public_key'], validate=True)
            if raw in public_keys:
                raise ValueError('Independent keys required')
            Ed25519PublicKey.from_public_bytes(raw).verify(
                base64.b64decode(signature['signature'], validate=True),
                canonical_payload(claim, role, key_id))
            roles.add(role); public_keys.add(raw)
        result.update(signatures_verified=True, verified_roles=sorted(roles),
                      status='SIGNED_CLAIMS_VERIFIED_ONLY')
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError,
            binascii.Error, InvalidSignature):
        result['status'] = 'ATTESTATION_REJECTED'
    return result
