from datetime import date

from agent.pharma_rebalancing import propose_rebalancing
from agent.skills.pharma_skills import (
    GS1BarcodeAndLotVerifierSkill,
)


def build_rebalancing_plan(
    client,
    access,
    gtin,
    recipient_node_id,
    as_of,
    *,
    synthetic=False,
):

    if synthetic is not True:
        raise ValueError("Simulation mode required")

    GS1BarcodeAndLotVerifierSkill.validate_gtin(gtin)

    reference = date.fromisoformat(as_of).isoformat()
    recipient_id = str(recipient_node_id)

    if not access.allows_node(recipient_id):
        raise PermissionError("Unauthorized recipient")

    if access.role != "NATIONAL_ADMIN":
        raise PermissionError("National administrator required")

    if client.allowed_node_ids != access.node_ids:
        raise PermissionError("MCP scope mismatch")

    stock = client.call(
        "get_medicine_stock",
        {
            "gtin": gtin,
            "as_of": reference,
            "synthetic": True,
        },
    )

    if (
        stock.get("is_synthetic") is not True
        or stock.get("gtin") != gtin
        or stock.get("as_of") != reference
    ):
        raise ValueError("Invalid stock evidence")

    rows = stock["stock_records"]

    records = {}

    for row in rows:

        node_id = str(row["pharmacy_node_id"])

        if not access.allows_node(node_id):
            raise PermissionError("Unauthorized MCP result")

        if node_id in records:
            raise ValueError("Duplicate stock record")

        records[node_id] = row

    if recipient_id not in records:
        raise ValueError("Missing recipient inventory")

    forecasts = []
    unavailable = []

    for node_id, row in records.items():

        try:

            forecast = client.call(
                "forecast_medicine_shortage",
                {
                    "pharmacy_node_id": node_id,
                    "gtin": gtin,
                    "as_of": reference,
                    "confirmed_replenishment": 0,
                    "synthetic": True,
                },
            )

            if (
                str(forecast["pharmacy_node_id"]) != node_id
                or forecast["gtin"] != gtin
                or forecast["as_of"] != reference
                or forecast["is_synthetic"] is not True
                or forecast["horizon_hours"] != 24
                or forecast["available_stock"]
                    != row["available_stock"]
            ):
                raise ValueError("Inconsistent forecast")

            forecasts.append(forecast)

        except (ValueError, KeyError, RuntimeError,
                ConnectionError, TimeoutError):

            unavailable.append(node_id)

    recipient = next(
        (
            row for row in forecasts
            if str(row["pharmacy_node_id"]) == recipient_id
        ),
        None,
    )

    if recipient is None:
        raise ValueError("Recipient forecast unavailable")

    plan = propose_rebalancing(
        recipient,
        forecasts,
        access.node_ids,
    )

    plan["forecast_count"] = len(forecasts)
    plan["unavailable_forecasts"] = unavailable
    plan["coverage_complete"] = not unavailable
    plan["skills_used"] = [
        "GS1BarcodeAndLotVerifierSkill.validate_gtin",
    ]

    return plan


def run_rebalancing(
    user,
    gtin,
    recipient_node_id,
    as_of,
    *,
    synthetic=False,
):

    from agent.pharma_access import resolve_access
    from agent.pharma_mcp_client import PharmaMCPClient

    access = resolve_access(user)

    client = PharmaMCPClient(
        allowed_node_ids=access.node_ids,
    )

    result = build_rebalancing_plan(
        client,
        access,
        gtin,
        recipient_node_id,
        as_of,
        synthetic=synthetic,
    )

    if resolve_access(user) != access:
        raise PermissionError("Permissions changed")

    return result
