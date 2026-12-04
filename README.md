# PharmaSovereign-TN (DS2 Capstone, Track 2)

Django 6 multi-protocol platform for drug authenticity and cold-chain
monitoring between the Pharmacie Centrale de Tunisie (PCT) depots and
regional hospital pharmacies. ISG Tunis, 2026-2027.

## Domain model
| Class | Role |
|---|---|
| StakeholderUser | Custom user, 4 roles: PHARMACIST, REGIONAL_AUDITOR, NATIONAL_ADMIN, AGENT_SERVICE |
| PharmacyNode | PCT depot or hospital pharmacy |
| MedicineBatch | One lot of a medicine (GTIN + lot number), held by one node |
| ColdChainReading | Temperature reading of a batch |
| CustodyTransfer | Append-only log of batch handovers between nodes |
| AnomalyAndForecastEvent, AgentLoopExecution, OnChainZKReceipt | Used from Weeks 2-3 |

UML diagrams are in `docs/`.

## Security
JWT (SimpleJWT) with role, governorate and wallet address inside the token.
Everyone who registers starts as PHARMACIST; roles can only be raised by an admin.
Secrets are read from `.env` (see `.env.example`).

## APIs
- REST: `/api/auth/register|login|refresh/`, `/api/v1/pharmacy-nodes|batches|custody-transfers|readings/`
- GraphQL: `/graphql/` (JWT required, DataLoader avoids N+1 queries)
- gRPC: `protos/tunisovereign.proto`, server on port 50051, fed by `simulator/tunisian_simulator.py`

## Run locally
```
copy .env.example .env
docker compose up -d db redis anvil-blockchain n8n-boundary
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python backend\manage.py migrate
python backend\manage.py runserver
python grpc_service\server.py
python simulator\tunisian_simulator.py
```

## Status
- Week 1: models, JWT roles, REST, GraphQL, gRPC + simulator (done)


## PharmaSovereign-TN - Weeks 1 and 2

### Technical documentation

- [Weeks 1 and 2 delivery guide](docs/WEEK1_WEEK2_DELIVERY.md)
- [Week 1 audit](docs/WEEK1_AUDIT.md)
- [Week 2 report](docs/WEEK2_REPORT.md)
- [Updated UML class diagram](docs/uml/01_class_diagram.md)
- [Pharmaceutical traceability](docs/uml/02_traceability_sequence.md)
- [Machine learning and MCP sequences](docs/uml/03_ml_mcp_sequence.md)

### Implemented pharmaceutical components

- Cold-chain anomaly detection and forecasting
- Medicine inventory and 24-hour shortage forecasting
- REST, GraphQL and gRPC integration
- Five pharmaceutical MCP tools
- Two MCP resources
- Three pharmaceutical agent skills
- PostgreSQL persistence and integrity constraints

See the delivery guide for startup commands,
evaluation results, limitations and handover notes.


## Weeks 1 and 2 - Complementary corrections

See [the corrections and technical handover guide](docs/WEEK1_WEEK2_CORRECTIONS.md).

This document explains the additional API, GraphQL,
Agent Skills, simulator and integration improvements
completed before Week 3.

## Fresh installation and reproducible demonstration

Run all commands from the repository root.

1. Configure the local environment:

       test -f .env || cp .env.example .env

   Replace development secrets before deployment.

2. Build the Docker images:

       docker compose build backend grpc-service dashboard

3. Start PostgreSQL and Redis:

       docker compose up -d db redis

4. Once PostgreSQL is ready, apply migrations:

       docker compose run --rm --no-deps backend python backend/manage.py migrate

5. Create the demonstration data:

       docker compose run --rm --no-deps -T backend python backend/manage.py shell < scripts/seed_demo.py

6. Import the synthetic pharmaceutical inventory:

       docker compose run --rm --no-deps -T backend python backend/manage.py shell < scripts/import_inventory.py

7. Start backend and gRPC:

       docker compose up -d backend grpc-service

8. Run the telemetry simulator:

       docker compose run --rm --no-deps -T -e GRPC_TARGET=grpc-service:50051 backend python simulator/tunisian_simulator.py

9. Start the remaining services:

       docker compose up -d anvil-blockchain n8n-boundary dashboard

Expected inventory:

- 5 pharmacy nodes.
- 30 synthetic medicine GTINs.
- 109500 daily inventory snapshots.

The seed uses the canonical UUIDs from the inventory CSV.
Existing conflicting identities are rejected, not overwritten.
Repeated seed and import operations must not create duplicates.

The dashboard displays pharmaceutical evaluation reports and a local Darja parser demonstration.

The saved ML models and versioned datasets are reused.
Retraining is not required for the standard demonstration.

### Reproducibility tests

       docker compose run --rm --no-deps backend python backend/manage.py test tunisovereign_core.test_pharma_bootstrap --noinput

These tests use a separate Django test database.
