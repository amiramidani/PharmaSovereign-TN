# PharmaSovereign-TN
## Weeks 1 and 2 - Technical Delivery

### 1. Project objective

PharmaSovereign-TN is a pharmaceutical supply-chain
monitoring platform combining medicine traceability,
cold-chain monitoring, machine learning, shortage
forecasting and pharmaceutical agent tools.

### 2. Technical architecture

- Django backend
- PostgreSQL database
- Redis
- Docker Compose
- REST API with JWT authentication and RBAC
- GraphQL with DataLoaders
- gRPC telemetry ingestion
- IsolationForest anomaly detection
- HistGradientBoosting demand forecasting
- FastMCP server
- Pharmaceutical agent skills
- LangGraph compatibility

### 3. Week 1 deliverables

- Pharmaceutical Django domain models
- Medicine batches and pharmacy nodes
- GS1 GTIN checksum validation
- Barcode and lot verification
- Custody transfer tracking
- REST and GraphQL interfaces
- Role-based access control
- gRPC telemetry ingestion
- Docker infrastructure
- UML documentation

### 4. Week 2 deliverables

#### Cold-chain monitoring

- Fixed thermal safety thresholds: 2 to 8 C
- Rolling Z-score detection
- IsolationForest anomaly detection
- Hybrid OR and AND detection
- Causal feature engineering
- Temperature forecasts at 15, 30 and 60 minutes
- PostgreSQL persistence
- Automatic gRPC analysis
- Duplicate prevention

The thermal thresholds represent the scenario
implemented in this academic project and are not
universal storage requirements for all medicines.

#### Pharmaceutical inventory

- 109500 synthetic inventory observations
- 30 medicines
- 5 pharmacy nodes
- 4 governorates
- 150 inventory time series
- 730 days of daily observations
- Chronological training, validation and test splits
- Inventory database constraints
- Reproducible synthetic data generation

#### Demand and shortage forecasting

Selected model: HistGradientBoostingRegressor.

Forecast horizon: 24 hours.

The shortage calculation compares predicted demand
with available stock and confirmed replenishment.

Future unconfirmed deliveries are excluded.

### 5. Machine learning results

#### Cold-chain anomaly detection - final test

| Metric | Value |
|---|---:|
| Observations | 15904 |
| Precision | 64.81% |
| Recall | 88.16% |
| F1-score | 74.70% |
| True positives | 1162 |
| False positives | 631 |
| False negatives | 156 |
| True negatives | 13955 |

#### Demand forecasting

| Metric | Validation | Final test |
|---|---:|---:|
| MAE | 7.4972 | 9.7998 |
| RMSE | 16.7529 | 22.9286 |
| WAPE | 16.79% | 16.64% |

#### Shortage prediction

| Metric | Validation | Final test |
|---|---:|---:|
| Precision | 94.48% | 95.35% |
| Recall | 94.43% | 95.40% |
| F1-score | 94.46% | 95.38% |
| Deficit MAE | 1.0540 | 2.8302 |

These results concern synthetic data and the
no-confirmed-replenishment evaluation scenario.
They do not establish performance on real-world
pharmaceutical shortages.

### 6. Pharmaceutical MCP server

Implemented tools:

- get_medicine_stock
- forecast_medicine_shortage
- verify_medicine_batch
- get_cold_chain_alerts
- get_critical_shortages

The server exposes two MCP resources and a prompt
for pharmaceutical rebalancing recommendations.

Synthetic inventory data is excluded from resources
intended for current real-world shortage reporting.

### 7. Pharmaceutical agent skills

- GS1BarcodeAndLotVerifierSkill
- ColdChainThermalDriftSkill
- ZKBatchCustodyProverSkill

The custody skill prepares a cryptographic commitment.
A commitment alone is not a zero-knowledge proof
or evidence of successful blockchain verification.

The legacy agent is temporarily retained for
backward compatibility. Full pharmaceutical agent
orchestration requires subsequent integration.

### 8. Starting the infrastructure

    docker compose build backend grpc-service

    docker compose up -d db redis

    docker compose run --rm backend python backend/manage.py migrate

    docker compose up -d backend grpc-service

    docker compose ps

### 9. Running unit tests

    docker compose run --rm --no-deps -v "$PWD:/workspace" -w /workspace backend python -m unittest discover -s tests -p "test_pharma_*.py" -v

### 10. Django checks

    docker compose run --rm --no-deps -v "$PWD:/app" -w /app backend python backend/manage.py check

    docker compose run --rm --no-deps -v "$PWD:/app" -w /app backend python backend/manage.py makemigrations --check --dry-run

### 11. UML documentation

- [Class diagram](uml/01_class_diagram.md)
- [Traceability sequences](uml/02_traceability_sequence.md)
- [ML and MCP sequences](uml/03_ml_mcp_sequence.md)

The original Week 1 PNG diagrams remain available.

### 12. Scientific reports

Machine learning evaluation reports are available
in the reports directory.

Fourteen scientific figures are available in
reports/figures.

Saved ML artifacts:

- artifacts/pharma_isolation_forest.joblib
- artifacts/pharma_demand_forecast.joblib

### 13. Validation summary

- 68 ML and pharmaceutical skill unit tests passed
- REST and GraphQL functional tests passed
- MCP integration tests passed
- gRPC and ML integration tests passed
- Database integrity checks passed
- Django system checks passed
- No pending model migrations detected

Validated local database snapshot:

- 5 pharmacy nodes
- 5 medicine batches
- 120 cold-chain readings
- 98 anomaly and forecast events
- 109500 inventory snapshots

Database contents are local demonstration data.
They are not transferred automatically by Git.

### 14. Handover to subsequent weeks

Reuse the pharmaceutical models, saved ML artifacts,
MCP tools, resources and agent skills.

Do not replace them with the agricultural placeholder
implementations from the original starter template.

Preserve existing migrations and database volumes.

Complete the remaining LangGraph orchestration,
blockchain integration and dashboard requirements
according to the official assignment.

### 15. Security and limitations

- Do not commit the .env file or private keys.
- Do not disable authentication or role restrictions.
- Keep synthetic and real-world observations separate.
- Load only trusted joblib artifacts.
- Do not claim blockchain verification without
  a verified transaction.
- This academic prototype is not validated for
  clinical or operational pharmaceutical decisions.
