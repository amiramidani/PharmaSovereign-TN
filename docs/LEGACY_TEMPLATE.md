# Legacy template migration

## Active pharmaceutical implementation

| Component | Active module |
|---|---|
| Agent Skills | agent/skills/pharma_skills.py |
| MCP server | mcp_server/pct_inventory_mcp.py |
| Thermal ML | backend/tunisovereign_core/pharma_ml.py |
| Stock forecasting | backend/tunisovereign_core/pharma_inventory_service.py |
| Telemetry | grpc_service/server.py |
| Simulator | simulator/tunisian_simulator.py |

## Legacy components

The following files belong to the original agricultural
starter template:

- agent/skills/tunisovereign_skills.py
- mcp_server/tunisovereign_mcp.py
- agent/langgraph_agent.py

They are retained temporarily for backward compatibility.

They are not the pharmaceutical production pipeline.

The agricultural quota calculations, simulated transactions
and fallback MCP implementation are not pharmaceutical
business results.

## Week 3 migration plan

1. Implement pharmaceutical Darja intent parsing.
2. Implement the pharmaceutical LangGraph StateGraph.
3. Connect the graph to the real pharmaceutical MCP server.
4. Integrate the three pharmaceutical skills.
5. Implement policy gates and persistent execution traces.
6. Integrate genuine blockchain transaction verification.
7. Update all dependent entry points and workflows.
8. Remove obsolete agricultural modules after regression tests.

## Safety rules

- Never interpret agricultural quota results as medicine stock.
- Never present simulated transactions as verified blockchain receipts.
- Never mix synthetic inventories with real pharmaceutical data.
- Preserve the validated Week 1 and Week 2 services.

## Pharmaceutical dashboard transition

The default Streamlit command center now displays
pharmaceutical evaluation reports and a read-only
Darja parsing demonstration.

It no longer imports or executes the agricultural agent.

The historical agricultural modules remain temporarily
available for compatibility with existing template imports.

They must not be presented as pharmaceutical features.

Their final removal is planned after the Week 3
LangGraph pharmaceutical agent replaces all dependencies.

No legacy simulated blockchain receipt constitutes
evidence of an actual blockchain transaction.
