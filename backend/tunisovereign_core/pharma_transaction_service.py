"""
Durable blockchain transaction identity persistence.

No transaction is broadcast by this module.
"""

import re

from django.db import transaction
from web3 import Web3

from tunisovereign_core.models import (
    CustodyAnchorRequest,
)

from tunisovereign_core.pharma_anchor_service import (
    require_administrator,
    rebuild_approved_commitment,
)


def validate_transaction_hash(tx_hash):

    if not isinstance(tx_hash, str):
        raise ValueError("Invalid transaction hash")

    if not re.fullmatch(r"0x[0-9a-fA-F]{64}", tx_hash):
        raise ValueError("Invalid transaction hash")

    if int(tx_hash[2:], 16) == 0:
        raise ValueError("Zero transaction hash")

    return tx_hash.lower()


def persist_submission_hash(
    user,
    request_id,
    *,
    commitment,
    tx_hash,
    chain_id,
    contract_address,
):

    actor = require_administrator(user)

    if type(request_id) is not int or request_id <= 0:
        raise ValueError("Invalid request identifier")

    tx_hash = validate_transaction_hash(tx_hash)

    if type(chain_id) is not int or chain_id <= 0:
        raise ValueError("Invalid blockchain chain ID")

    if (
        not isinstance(contract_address, str)
        or not Web3.is_address(contract_address)
    ):
        raise ValueError("Invalid contract address")

    if int(contract_address[2:], 16) == 0:
        raise ValueError("Zero contract address")

    contract_address = Web3.to_checksum_address(
        contract_address
    )

    with transaction.atomic(durable=True):

        request = (
            CustodyAnchorRequest.objects
            .select_for_update()
            .get(pk=request_id)
        )

        require_administrator(actor)

        if request.status not in {
            CustodyAnchorRequest.Status.SUBMITTED,
            CustodyAnchorRequest.Status.ANCHORED,
        }:
            raise PermissionError(
                "Durable reservation required"
            )

        expected = rebuild_approved_commitment(
            request
        )

        if commitment != expected:
            raise ValueError("Commitment mismatch")

        if (
            request.chain_id is not None
            and request.chain_id != chain_id
        ):
            raise ValueError("Chain mismatch")

        if (
            request.contract_address
            and request.contract_address.lower()
            != contract_address.lower()
        ):
            raise ValueError("Contract mismatch")

        if request.tx_hash:

            if request.tx_hash.lower() != tx_hash:
                raise ValueError(
                    "Conflicting transaction hash"
                )

            if (
                request.chain_id != chain_id
                or not request.contract_address
            ):
                raise ValueError(
                    "Incomplete existing transaction identity"
                )

            return {
                "request_id": request.pk,
                "tx_hash": request.tx_hash,
                "status": request.status,
                "created": False,
            }

        if request.status == "ANCHORED":
            raise ValueError(
                "Anchored request has no transaction hash"
            )

        request.tx_hash = tx_hash
        request.chain_id = chain_id
        request.contract_address = contract_address

        request.save(
            update_fields=[
                "tx_hash",
                "chain_id",
                "contract_address",
                "updated_at",
            ]
        )

        return {
            "request_id": request.pk,
            "tx_hash": request.tx_hash,
            "status": request.status,
            "created": True,
        }
