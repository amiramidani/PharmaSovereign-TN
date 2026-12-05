"""
Fail-closed pharmaceutical execution gate.

This module never broadcasts blockchain transactions.
Synthetic and unknown evidence cannot authorize
real pharmaceutical operations.
"""

from tunisovereign_core.pharma_execution_evidence import (
    inspect_execution_evidence,
)


class ExecutionBlocked(PermissionError):
    pass


def require_execution_evidence(user, transfer_id):

    evidence = inspect_execution_evidence(
        user,
        transfer_id,
    )

    if evidence.get("transfer_id") != transfer_id:
        raise ExecutionBlocked(
            "Transfer evidence mismatch"
        )

    if evidence.get("execution_allowed") is not True:
        raise ExecutionBlocked(
            "Pharmaceutical execution not authorized"
        )

    if evidence.get("expired") is not False:
        raise ExecutionBlocked(
            "Expiration verification required"
        )

    if evidence.get("location_valid") is not True:
        raise ExecutionBlocked(
            "Custody location verification required"
        )

    if evidence.get("thermal_status") != "VERIFIED":
        raise ExecutionBlocked(
            "Complete cold-chain verification required"
        )

    required = (
        "provenance_verified",
        "authenticity_verified",
        "quantity_verified",
    )

    for field in required:

        if evidence.get(field) is not True:
            raise ExecutionBlocked(
                f"Missing verified evidence: {field}"
            )

    if evidence.get("provenance") != "VERIFIED":
        raise ExecutionBlocked(
            "Trusted provenance required"
        )

    if evidence.get("blocking_reasons") != []:
        raise ExecutionBlocked(
            "Unresolved pharmaceutical restrictions"
        )

    return evidence
