# PharmaSovereign-TN - Weeks 1 and 2 corrections

## Objective

Complete the technical foundation before Week 3.

## Completed improvements

| Correction | Implementation |
|---|---|
| C1 | Complementary technical audit |
| C2 | Extended execution tests for the three pharmaceutical skills |
| C3 | REST anomalies and ZK receipt endpoints |
| C4.1 | GraphQL anomalies and DataLoader batching |
| C4.2 | GraphQL agent traces and ZK receipts |
| C5 | Reproducible multi-batch thermal simulator |
| C6 | Legacy agricultural modules identified and documented |
| C7 | Technical integration and delivery verification |

## Automated verification

- 98 pharmaceutical unit tests.
- 41 REST and GraphQL functional tests.
- 2 additional gRPC integration tests.
- Database connection cleanup in gRPC test workers.
- Isolated Django test database.

## Simulator scenarios

- Normal temperature.
- Overheating.
- Freezing.
- Progressive thermal drift.
- Sudden temperature spike.
- Stuck sensor.

## Machine learning

- IsolationForest and rolling Z-score.
- Hybrid anomaly detection.
- Temperature forecasting.
- Pharmaceutical demand forecasting.
- Shortage forecasting at 24 hours.
- Chronological training, validation and test splits.

The shortage model achieved an F1 score of approximately
95.38% on synthetic test data under the scenario without
confirmed replenishment.

This is not a clinical or real-world performance guarantee.

## MCP

The active pharmaceutical MCP server is:

mcp_server/pct_inventory_mcp.py

It provides five tools, two resources and one prompt.

## Database

- 5 pharmacies.
- 5 medicine batches.
- 120 thermal readings.
- 98 anomaly and forecast events.
- 109500 synthetic inventory snapshots.

Existing demonstration data is preserved.

## Week 3 continuation

- Pharmaceutical Darja intent parsing.
- Pharmaceutical LangGraph agent orchestration.
- Integration with the active MCP server.
- Integration of pharmaceutical skills.
- Agent policy gates and persistent execution traces.
- Genuine blockchain integration and verification.
- Replacement of inherited agricultural entry points.

## Limitations

The agricultural modules remain temporarily for backward
compatibility.

Synthetic inventory data must not be presented as real
pharmaceutical stock.

A cryptographic commitment is not proof of blockchain
verification.

The full Week 3 agent and blockchain integration remain
to be implemented.


## gRPC configuration

After cloning, copy `.env.example` to `.env`
if no local environment file exists.

The GRPC_HMAC_SECRET variable is required by
the telemetry simulator and gRPC server.

Generate a unique secret with:

    python3 -c "import secrets; print(secrets.token_hex(32))"

Replace the development placeholder in `.env`.

The simulator and server must use the same secret.

Never commit the real `.env` file.
