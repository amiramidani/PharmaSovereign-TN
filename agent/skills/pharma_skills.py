"""
PharmaSovereign-TN - Week 2.
Reusable pharmaceutical agent skills.

No inventory transfers or blockchain transactions
are executed by these skills.
"""

import hashlib
import json
import secrets

from dataclasses import dataclass
from datetime import date


@dataclass
class GS1BarcodeAndLotVerifierSkill:

    skill_name: str = "GS1BarcodeAndLotVerifierSkill"

    @staticmethod
    def validate_gtin(gtin):

        if (
            not isinstance(gtin, str)
            or len(gtin) != 14
            or not gtin.isascii()
            or not gtin.isdigit()
        ):
            raise ValueError("Invalid GTIN format")

        checksum = sum(
            int(digit) * (3 if i % 2 == 0 else 1)
            for i, digit in enumerate(gtin[:-1])
        )

        expected = (10 - checksum % 10) % 10

        if expected != int(gtin[-1]):
            raise ValueError("Invalid GTIN checksum")

        return True

    def execute(self, gtin, lot_number, as_of=None):

        from tunisovereign_core.models import MedicineBatch

        self.validate_gtin(gtin)

        if (
            not isinstance(lot_number, str)
            or not lot_number.strip()
            or len(lot_number) > 32
        ):
            raise ValueError("Invalid lot number")

        reference = (
            date.fromisoformat(as_of)
            if as_of is not None
            else date.today()
        )

        batch = MedicineBatch.objects.filter(
            gtin=gtin,
            lot_number=lot_number,
        ).select_related("current_node").first()

        result = {
            "skill": self.skill_name,
            "gtin": gtin,
            "lot_number": lot_number,
            "gtin_valid": True,
            "registered": batch is not None,
            "as_of": reference.isoformat(),
            "cryptographic_authenticity_verified": False,
        }

        if batch is None:
            result.update({
                "status": "UNKNOWN_BATCH",
                "expired": None,
                "eligible_for_review": False,
            })

            return result

        expired = batch.expiry_date <= reference

        result.update({
            "batch_id": batch.pk,
            "expiry_date": batch.expiry_date.isoformat(),
            "expired": expired,
            "current_node": batch.current_node.name,
            "governorate": batch.current_node.governorate,
            "status": (
                "EXPIRED"
                if expired
                else "REGISTERED_NOT_EXPIRED"
            ),
            "eligible_for_review": not expired,
        })

        return result


@dataclass
class ColdChainThermalDriftSkill:

    skill_name: str = "ColdChainThermalDriftSkill"

    def execute(self, reading_id):

        from tunisovereign_core.pharma_service import (
            analyze_reading,
        )

        result = analyze_reading(reading_id)

        if result["thermal_excursion"]:
            severity = "CRITICAL"
            recommendation = (
                "Quarantine batch for pharmacist review."
            )

        elif result["is_detected_anomaly"]:
            severity = "MEDIUM"
            recommendation = (
                "Investigate abnormal cold-chain telemetry."
            )

        elif result["forecast_excursion_risk"]:
            severity = "MEDIUM"
            recommendation = (
                "Review predicted temperature excursion."
            )

        elif result["ml_anomaly"] is None:
            severity = "UNKNOWN"
            recommendation = (
                "Insufficient history for full ML assessment."
            )

        else:
            severity = "LOW"
            recommendation = (
                "Continue cold-chain monitoring."
            )

        return {
            "skill": self.skill_name,
            **result,
            "severity": severity,
            "recommendation": recommendation,
            "human_review_required": severity != "LOW",
        }


@dataclass
class ZKBatchCustodyProverSkill:

    skill_name: str = "ZKBatchCustodyProverSkill"

    def execute(self, transfer_id, salt=None):

        from tunisovereign_core.models import CustodyTransfer

        transfer = CustodyTransfer.objects.select_related(
            "batch",
            "from_node",
            "to_node",
        ).get(pk=transfer_id)

        if transfer.from_node_id == transfer.to_node_id:
            raise ValueError("Invalid custody transfer")

        GS1BarcodeAndLotVerifierSkill.validate_gtin(
            transfer.batch.gtin
        )

        if salt is None:
            salt = secrets.token_hex(32)

        if (
            not isinstance(salt, str)
            or len(salt) != 64
            or any(c not in "0123456789abcdef" for c in salt)
        ):
            raise ValueError("Invalid commitment salt")

        witness = {
            "schema": "pharma-custody-v1",
            "transfer_id": transfer.pk,
            "batch_id": transfer.batch_id,
            "gtin": transfer.batch.gtin,
            "lot_number": transfer.batch.lot_number,
            "from_node": str(transfer.from_node_id),
            "to_node": str(transfer.to_node_id),
            "timestamp": transfer.timestamp.isoformat(),
        }

        payload = json.dumps(
            {
                "witness": witness,
                "salt": salt,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

        commitment = "0x" + hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

        return {
            "skill": self.skill_name,
            "commitment_hash": commitment,
            "commitment_algorithm": "SHA-256",
            "status": "COMMITMENT_PREPARED",
            "zk_proof_generated": False,
            "is_verified_on_chain": False,
            "tx_hash": None,
            "block_number": None,
            "public_inputs": {
                "schema": "pharma-custody-v1",
                "commitment_hash": commitment,
            },
            "private_material": {
                "witness": witness,
                "salt": salt,
            },
        }


from tunisovereign_core.pharma_darja import DarjaPharmaIntentParserSkill
