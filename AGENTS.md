# PharmaSovereign-TN — Agent Architecture

## Project

ISG Tunis — DS2 2026/2027

Pharmaceutical inventory monitoring, cold-chain
anomaly detection and shortage forecasting.

## Week 2 components

- Django and PostgreSQL pharmaceutical services.
- IsolationForest and rolling statistical Z-score.
- Hybrid cold-chain anomaly detection.
- Temperature forecasts at 15, 30 and 60 minutes.
- Pharmaceutical demand forecasting at 24 hours.
- Shortage and deficit estimation.
- FastMCP pharmaceutical inventory server.
- Four reusable pharmaceutical agent skills.

## Agent skills

1. GS1BarcodeAndLotVerifierSkill
2. ColdChainThermalDriftSkill
3. ZKBatchCustodyProverSkill
4. DarjaPharmaIntentParserSkill

Implementation:

agent/skills/pharma_skills.py

## MCP server

mcp_server/pct_inventory_mcp.py

Tools:

- get_medicine_stock
- forecast_medicine_shortage
- verify_medicine_batch
- get_cold_chain_alerts
- get_critical_shortages

Resources:

- pct://medicines/critical-shortages
- pct://medicines/cold-chain-policy

Prompt:

- emergency_rebalancing_prompt

## Operational rules

- Never invent inventory quantities.
- Never invent confirmed replenishments.
- Separate synthetic and real inventory.
- Reject invalid GTIN checksums.
- Check medicine expiration.
- Preserve critical thermal alerts.
- Require human review for pharmaceutical decisions.
- Do not execute unauthorized stock transfers.
- Never claim blockchain verification without
  a genuine verified transaction.
- Never expose private commitment witnesses or salts.
- Do not retrain models during agent inference.

## Week 3 integration

Week 3 implements the cyclic LangGraph StateGraph,
persistent agent state, policy gates and actual
blockchain integration.

The original generic agent is retained temporarily
for backward compatibility only.

## Week 4 integration

The dashboard consumes pharmaceutical services,
saved evaluation reports and agent execution traces.

The dashboard must clearly identify synthetic data.


## Legacy template migration

The agricultural starter modules are deprecated.

The active pharmaceutical MCP implementation is
`mcp_server/pct_inventory_mcp.py`.

The active pharmaceutical skills are implemented in
`agent/skills/pharma_skills.py`.

Do not use agricultural quota calculations for pharmaceutical
decisions.

Do not interpret simulated transactions as blockchain receipts.

The Week 3 pharmaceutical agent must replace the legacy agent
before obsolete modules are removed.

See `docs/LEGACY_TEMPLATE.md`.
