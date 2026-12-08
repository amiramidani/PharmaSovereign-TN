import asyncio
from uuid import UUID
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class PharmaMCPClient:

    ALLOWED_TOOLS = {
        "get_medicine_stock",
        "forecast_medicine_shortage",
        "verify_medicine_batch",
        "get_cold_chain_alerts",
        "get_critical_shortages",
    }

    def __init__(self, allowed_node_ids=None, *, timeout_seconds=60):

        self.timeout_seconds = timeout_seconds

        self.allowed_node_ids = (
            None if allowed_node_ids is None
            else frozenset(
                str(UUID(str(value)))
                for value in allowed_node_ids
            )
        )

    def server_environment(self):

        env = dict(os.environ)
        # A one-row prediction does not benefit from dozens of BLAS/OpenMP threads.
        env.update(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")

        if self.allowed_node_ids is not None:

            env["PHARMA_MCP_NODE_IDS"] = json.dumps(
                sorted(self.allowed_node_ids)
            )

        return env

    async def _call(self, name, arguments):

        if name not in self.ALLOWED_TOOLS:
            raise ValueError("Unauthorized MCP tool")

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.pct_inventory_mcp"],
            env=self.server_environment(),
        )

        async with stdio_client(params) as streams:

            async with ClientSession(*streams) as session:

                await session.initialize()

                result = await session.call_tool(
                    name,
                    arguments,
                )

                if result.isError:
                    raise RuntimeError("MCP tool execution failed")

                data = getattr(
                    result,
                    "structuredContent",
                    None,
                )

                if data is None:
                    data = json.loads(
                        result.content[0].text
                    )

                if not isinstance(data, dict):
                    raise ValueError("Invalid MCP response")

                return data

    def call(self, name, arguments):

        return asyncio.run(
            asyncio.wait_for(
                self._call(name, arguments),
                timeout=self.timeout_seconds,
            )
        )
