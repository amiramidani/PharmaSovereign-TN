import math


def validated_number(value):

    if isinstance(value, bool):
        raise ValueError("Invalid numeric value")

    number = float(value)

    if not math.isfinite(number) or number < 0:
        raise ValueError("Invalid inventory value")

    return number


def propose_rebalancing(
    recipient,
    donors,
    allowed_node_ids,
    safety_ratio=0.20,
):

    ratio = validated_number(safety_ratio)

    if ratio > 1:
        raise ValueError("Invalid safety ratio")

    allowed = {
        str(node_id)
        for node_id in allowed_node_ids
    }

    recipient_id = str(
        recipient["pharmacy_node_id"]
    )

    if recipient_id not in allowed:
        raise PermissionError(
            "Recipient outside authorized scope"
        )

    if recipient.get("is_synthetic") is not True:
        raise ValueError(
            "Only synthetic simulation supported"
        )

    gtin = recipient["gtin"]
    reference = recipient["as_of"]

    deficit = math.ceil(
        validated_number(
            recipient["forecasted_deficit_24h"]
        )
    )

    remaining = deficit
    candidates = []
    seen = set()

    for donor in donors:

        donor_id = str(
            donor["pharmacy_node_id"]
        )

        if donor_id not in allowed:
            continue

        if donor_id == recipient_id:
            continue

        if donor_id in seen:
            raise ValueError("Duplicate donor")

        if donor["gtin"] != gtin:
            continue

        if donor["as_of"] != reference:
            continue

        if donor.get("is_synthetic") is not True:
            continue

        if donor.get("horizon_hours") != 24:
            continue

        seen.add(donor_id)

        stock = validated_number(
            donor["available_stock"]
        )

        demand = validated_number(
            donor["predicted_demand"]
        )

        reserve = math.ceil(
            demand * ratio
        )

        surplus = max(
            0,
            math.floor(
                stock - demand - reserve
            ),
        )

        if surplus > 0:

            candidates.append({
                "node_id": donor_id,
                "pharmacy": donor["pharmacy"],
                "available_stock": stock,
                "predicted_demand": demand,
                "safety_stock": reserve,
                "surplus": surplus,
            })

    candidates.sort(
        key=lambda row: (
            -row["surplus"],
            row["node_id"],
        )
    )

    proposals = []

    for donor in candidates:

        if remaining <= 0:
            break

        quantity = min(
            remaining,
            donor["surplus"],
        )

        proposals.append({
            "gtin": gtin,
            "from_node_id": donor["node_id"],
            "from_pharmacy": donor["pharmacy"],
            "to_node_id": recipient_id,
            "to_pharmacy": recipient["pharmacy"],
            "quantity": quantity,
            "donor_stock_after":
                donor["available_stock"] - quantity,
            "donor_predicted_demand":
                donor["predicted_demand"],
            "donor_safety_stock":
                donor["safety_stock"],
            "status": "SIMULATION_ONLY",
        })

        remaining -= quantity

    return {
        "gtin": gtin,
        "as_of": reference,
        "initial_deficit": deficit,
        "proposed_quantity": deficit - remaining,
        "remaining_deficit": remaining,
        "proposals": proposals,
        "synthetic": True,
        "requires_human_review": True,
        "execution_allowed": False,
        "action_executed": False,
        "lot_verification_required": True,
        "cold_chain_verification_required": True,
    }
