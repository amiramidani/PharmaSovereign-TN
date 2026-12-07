"""Read-only verification of signed evidence against a bound Django record."""
from agent.pharma_provenance import verify_attestations
from .models import CustodyAnchorRequest
from .pharma_anchor_service import require_administrator
from .pharma_execution_evidence import inspect_execution_evidence


def inspect_signed_transfer_evidence(user, anchor_id, envelope, *, trusted_keys):
    """Trusted key registry must be supplied by server code, never by a REST caller.
    No signatures or flags are persisted and the production gate remains unchanged.
    """
    actor = require_administrator(user)
    if type(anchor_id) is not int or anchor_id <= 0:
        raise ValueError('Invalid anchor identifier')
    anchor = CustodyAnchorRequest.objects.select_related(
        'transfer__batch', 'agent_execution').get(pk=anchor_id)
    transfer = anchor.transfer
    batch = transfer.batch
    intent = anchor.agent_execution.parsed_intent_json
    proposal = intent.get('custody_proposal') if isinstance(intent,dict) else None
    if not isinstance(proposal,dict) or proposal.get('status') != 'APPROVED_FOR_REVIEW':
        raise ValueError('Approved proposal required')
    qty = intent.get('quantity')
    if (type(qty) is not int or qty <= 0 or proposal.get('requested_quantity') != qty
        or proposal.get('batch_id') != batch.pk
        or proposal.get('source_id') != str(transfer.from_node_id)
        or proposal.get('destination_id') != str(transfer.to_node_id)
        or intent.get('transfer_id') != transfer.pk
        or batch.current_node_id != transfer.from_node_id):
        raise ValueError('Current proposal binding mismatch')
    # Existing records do not establish physical provenance. Only synthetic
    # attestations are accepted by this experimental integration.
    expected = dict(schema='pharma-attestation-v1', anchor_id=anchor.pk,
                    transfer_id=transfer.pk,batch_id=batch.pk,gtin=batch.gtin,
                    lot_number=batch.lot_number,expiry_date=batch.expiry_date.isoformat(),
                    source_id=str(transfer.from_node_id),destination_id=str(transfer.to_node_id),
                    quantity=qty,synthetic=True)
    return {'signed_claims':verify_attestations(envelope,expected,trusted_keys),
            'existing_evidence':inspect_execution_evidence(actor,transfer.pk),
            'execution_allowed':False,'action_executed':False}
