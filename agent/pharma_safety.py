from datetime import date, timedelta
import math

from agent.skills.pharma_skills import (
    GS1BarcodeAndLotVerifierSkill,
    ColdChainThermalDriftSkill,
)


def assess_thermal_history(temperatures, severity):

    values = list(temperatures)

    if not values:
        return "INSUFFICIENT_HISTORY"

    for value in values:

        if (
            not math.isfinite(float(value))
            or not 2 <= float(value) <= 8
        ):
            return "THERMAL_EXCURSION"

    if severity != "LOW":
        return "THERMAL_REVIEW_REQUIRED"

    return "PRELIMINARY_CHECK_PASSED"


def assess_donor_lots(
    access,
    node_id,
    gtin,
    as_of,
):

    from tunisovereign_core.models import (
        MedicineBatch,
        ColdChainReading,
    )

    if not access.allows_node(str(node_id)):
        raise PermissionError("Unauthorized pharmacy")

    reference = date.fromisoformat(as_of)

    verifier = GS1BarcodeAndLotVerifierSkill()
    verifier.validate_gtin(gtin)

    thermal_skill = ColdChainThermalDriftSkill()

    batches = MedicineBatch.objects.filter(
        current_node_id=node_id,
        gtin=gtin,
    ).order_by("expiry_date", "pk")

    results = []

    for batch in batches:

        verification = verifier.execute(
            gtin,
            batch.lot_number,
            as_of=reference.isoformat(),
        )

        item = {
            "batch_id": batch.pk,
            "lot_number": batch.lot_number,
            "expiry_date": batch.expiry_date.isoformat(),
            "gs1_valid": verification["gtin_valid"],
            "registered": verification["registered"],
            "cryptographic_authenticity_verified": False,
            "eligible_for_execution": False,
        }

        if (
            not verification["registered"]
            or verification["expired"]
            or batch.expiry_date <= reference + timedelta(days=1)
        ):

            item["status"] = "EXPIRATION_REVIEW_REQUIRED"
            results.append(item)
            continue

        readings = ColdChainReading.objects.filter(
            batch_id=batch.pk,
            timestamp__date__lte=reference,
        ).order_by("-timestamp")

        latest = readings.first()

        if latest is None:

            item["status"] = "INSUFFICIENT_HISTORY"
            results.append(item)
            continue

        if latest.timestamp.date() != reference:

            item["status"] = "STALE_TELEMETRY"
            results.append(item)
            continue

        if readings.count() < 2:

            item["status"] = "INSUFFICIENT_HISTORY"
            results.append(item)
            continue

        temperatures = readings.values_list(
            "temperature_c",
            flat=True,
        )

        thermal = thermal_skill.execute(latest.pk)

        item["thermal_severity"] = thermal["severity"]

        item["status"] = assess_thermal_history(
            temperatures,
            thermal["severity"],
        )

        results.append(item)

    return {
        "pharmacy_node_id": str(node_id),
        "gtin": gtin,
        "as_of": reference.isoformat(),
        "lots": results,
        "registered_lots": len(results),
        "preliminary_pass_count": sum(
            row["status"] == "PRELIMINARY_CHECK_PASSED"
            for row in results
        ),
        "lot_quantity_verified": False,
        "requires_human_review": True,
        "execution_allowed": False,
    }


def enrich_rebalancing_plan(plan, access):

    if plan.get("synthetic") is not True:
        raise ValueError("Simulation required")

    if access.role != "NATIONAL_ADMIN":
        raise PermissionError("Administrator required")

    result = dict(plan)

    proposals = []

    for proposal in plan["proposals"]:

        row = dict(proposal)

        if not access.allows_node(row["to_node_id"]):
            raise PermissionError("Unauthorized recipient")

        safety = assess_donor_lots(
            access,
            row["from_node_id"],
            row["gtin"],
            plan["as_of"],
        )

        row["pharmaceutical_checks"] = safety

        row["status"] = (
            "PENDING_PHARMACEUTICAL_REVIEW"
            if safety["preliminary_pass_count"] > 0
            else "BLOCKED_PENDING_EVIDENCE"
        )

        row["execution_allowed"] = False

        proposals.append(row)

    result["proposals"] = proposals

    result["pharmaceutical_review_completed"] = True

    result["eligible_quantity_for_execution"] = 0

    result["requires_human_review"] = True
    result["execution_allowed"] = False
    result["action_executed"] = False

    return result
