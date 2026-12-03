"""
Real MCP protocol integration tests over stdio.
"""

import asyncio
import json
import os
import sys

from datetime import timedelta

from django.db.models import Max

from mcp import ClientSession, StdioServerParameters

from mcp.client.stdio import stdio_client

from tunisovereign_core.models import (
    MedicineInventorySnapshot,
    MedicineBatch,
    ColdChainReading,
    AnomalyAndForecastEvent,
)


def counts():

    return (
        MedicineInventorySnapshot.objects.count(),
        MedicineBatch.objects.count(),
        ColdChainReading.objects.count(),
        AnomalyAndForecastEvent.objects.count(),
    )


before = counts()

latest = (
    MedicineInventorySnapshot.objects
    .filter(is_synthetic=True)
    .aggregate(last=Max("date"))["last"]
)

assert latest is not None

reference = latest - timedelta(days=1)

sample = (
    MedicineInventorySnapshot.objects.filter(
        date=reference,
        is_synthetic=True,
    ).first()
)

assert sample is not None

batch = MedicineBatch.objects.first()

assert batch is not None

params = StdioServerParameters(
    command=sys.executable,
    args=["-m", "mcp_server.pct_inventory_mcp"],
    env=dict(os.environ),
)


def decode(result):

    assert not result.isError, str(result)

    return json.loads(result.content[0].text)


async def main():

    async with stdio_client(params) as streams:

        async with ClientSession(*streams) as session:

            await session.initialize()

            print("[PASS] Real MCP session initialized")

            tools = await session.list_tools()

            names = {tool.name for tool in tools.tools}

            expected = {
                "get_medicine_stock",
                "forecast_medicine_shortage",
                "verify_medicine_batch",
                "get_cold_chain_alerts",
                "get_critical_shortages",
            }

            assert expected <= names

            print("[PASS] Five MCP tools registered")

            resources = await session.list_resources()

            assert any(
                str(r.uri)
                == "pct://medicines/critical-shortages"
                for r in resources.resources
            )

            print("[PASS] Required PCT resource registered")

            prompts = await session.list_prompts()

            assert any(
                p.name == "emergency_rebalancing_prompt"
                for p in prompts.prompts
            )

            print("[PASS] MCP prompt registered")

            stock = decode(
                await session.call_tool(
                    "get_medicine_stock",
                    {
                        "gtin": sample.gtin,
                        "as_of": reference.isoformat(),
                        "synthetic": True,
                    },
                )
            )

            assert stock["reporting_nodes"] == 5
            assert stock["is_synthetic"] is True

            print("[PASS] Real PostgreSQL inventory query")

            prediction = decode(
                await session.call_tool(
                    "forecast_medicine_shortage",
                    {
                        "pharmacy_node_id": str(
                            sample.pharmacy_node_id
                        ),
                        "gtin": sample.gtin,
                        "as_of": reference.isoformat(),
                        "synthetic": True,
                    },
                )
            )

            assert prediction["horizon_hours"] == 24
            assert prediction["forecasted_deficit_24h"] >= 0

            print("[PASS] Saved ML model invoked through MCP")

            shortages = decode(
                await session.call_tool(
                    "get_critical_shortages",
                    {
                        "as_of": reference.isoformat(),
                        "synthetic": True,
                    },
                )
            )

            assert shortages["analyzed_series"] == 150
            assert shortages["shortage_count"] > 0
            assert not shortages["unavailable_series"]

            print("[PASS] 150 inventory series analyzed")

            verified = decode(
                await session.call_tool(
                    "verify_medicine_batch",
                    {
                        "gtin": batch.gtin,
                        "lot_number": batch.lot_number,
                        "as_of": reference.isoformat(),
                    },
                )
            )

            assert verified["registered"] is True

            print("[PASS] Medicine batch verified")

            alerts = decode(
                await session.call_tool(
                    "get_cold_chain_alerts",
                    {
                        "batch_id": batch.pk,
                    },
                )
            )

            assert alerts["batch_id"] == batch.pk

            print("[PASS] Cold-chain alerts retrieved")

            resource = await session.read_resource(
                "pct://medicines/critical-shortages"
            )

            data = json.loads(
                resource.contents[0].text
            )

            assert data["is_synthetic"] is False

            print("[PASS] Real resource excludes synthetic data")

            prompt = await session.get_prompt(
                "emergency_rebalancing_prompt",
                {
                    "gtin": sample.gtin,
                    "as_of": reference.isoformat(),
                },
            )

            assert prompt.messages

            print("[PASS] Rebalancing prompt generated")

            invalid = await session.call_tool(
                "get_medicine_stock",
                {
                    "gtin": "INVALID",
                    "as_of": reference.isoformat(),
                },
            )

            assert invalid.isError

            print("[PASS] Invalid GTIN rejected")

            invalid = await session.call_tool(
                "forecast_medicine_shortage",
                {
                    "pharmacy_node_id": str(
                        sample.pharmacy_node_id
                    ),
                    "gtin": sample.gtin,
                    "as_of": reference.isoformat(),
                    "confirmed_replenishment": -1,
                    "synthetic": True,
                },
            )

            assert invalid.isError

            print("[PASS] Invalid replenishment rejected")

            print("\n===== MCP SUMMARY =====")
            print("Registered tools:", len(names))
            print("Analyzed series:", shortages["analyzed_series"])
            print("Predicted shortages:", shortages["shortage_count"])
            print("Resource status:", data["data_status"])

            print("\n===== SAMPLE FORECAST =====")
            print(json.dumps(prediction, indent=4))


asyncio.run(
    asyncio.wait_for(main(), timeout=180)
)

assert counts() == before

print("[PASS] Database unchanged")
print("===== ALL PCT MCP TESTS PASSED =====")
