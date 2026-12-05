from django.db import transaction

from tunisovereign_core.models import (
    CustodyAnchorRequest,
    OnChainZKReceipt,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
    rebuild_approved_commitment,
)

from contracts.pharma_blockchain_client import (
    PharmaBlockchainClient,
)


@transaction.atomic
def reconcile_anchor_receipt(user, request_id, tx_hash):

    require_administrator(user)

    request = (
        CustodyAnchorRequest.objects
        .select_for_update()
        .get(pk=request_id)
    )

    if request.status not in {
        CustodyAnchorRequest.Status.APPROVED,
        CustodyAnchorRequest.Status.SUBMITTED,
        CustodyAnchorRequest.Status.ANCHORED,
    }:
        raise PermissionError("Human approval required")

    commitment = rebuild_approved_commitment(request)

    client = PharmaBlockchainClient()

    if request.contract_address:
        if request.contract_address.lower() != client.address.lower():
            raise ValueError("Contract mismatch")

    if request.chain_id is not None:
        if request.chain_id != client.w3.eth.chain_id:
            raise ValueError("Chain mismatch")

    result = client.verify_receipt(
        commitment,
        tx_hash,
    )

    if result["is_verified_on_chain"] is not True:
        raise ValueError("Unverified blockchain receipt")

    if result["commitment_hash"] != commitment:
        raise ValueError("Commitment mismatch")

    if request.tx_hash and request.tx_hash != result["tx_hash"]:
        raise ValueError("Transaction mismatch")

    values = {
        "zk_commitment_hash": commitment,
        "tx_hash": result["tx_hash"],
        "block_number": result["block_number"],
        "network_name": result["network_name"],
        "is_verified_on_chain": True,
        "public_inputs_json": {
            "schema": "pharma-custody-v1",
            "commitment_hash": commitment,
            "contract_address": result["contract_address"],
            "chain_id": result["chain_id"],
            "token_id": result["token_id"],
            "zk_proof_generated": False,
        },
    }

    receipt, created = OnChainZKReceipt.objects.get_or_create(
        agent_execution_id=request.agent_execution_id,
        defaults=values,
    )

    if not created:
        for field, expected in values.items():
            if getattr(receipt, field) != expected:
                raise ValueError("Conflicting existing receipt")

    request.tx_hash = result["tx_hash"]
    request.contract_address = result["contract_address"]
    request.chain_id = result["chain_id"]
    request.status = CustodyAnchorRequest.Status.ANCHORED

    request.save(
        update_fields=[
            "tx_hash",
            "contract_address",
            "chain_id",
            "status",
            "updated_at",
        ]
    )

    return receipt
