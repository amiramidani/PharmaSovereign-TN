# PharmaSovereign-TN (DS2 Capstone, Track 2)

<!-- PHARMA FINAL DELIVERY -->
## Version finale — Weeks 1 à 4

**Démarrage :** [guide d’installation final](docs/final/08_INSTALLATION_FINALE.md).
**Validation :** [26/26 contrôles locaux](docs/final/07_FINAL_ACCEPTANCE.md), [bootstrap PostgreSQL isolé](reports/fresh_bootstrap_smoke.json) et [UML final](docs/uml/07_final_models_and_week4_sequences.md).
Dashboard pharmaceutique, assistant Darja/français/anglais, prévisions, SSE, alertes n8n et vérification de commitments sur Anvil. La voix est expérimentale et désactivée par défaut. Les sections suivantes constituent un historique et ne remplacent pas le guide final.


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

Use the Docker-based fresh installation guide below.

Project branches must be cloned with their Solidity dependency:

    git submodule update --init contracts/lib/openzeppelin-contracts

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


## Week 3 - Agent and blockchain

Implemented components:

- Multilingual Ollama Qwen 2.5 3B pharmaceutical agent.
- Cyclic LangGraph with bounded MCP retry.
- Emergency Rebalancing Planner for synthetic scenarios.
- Pharmaceutical policy and scoped data access.
- Persistent PostgreSQL human approval checkpoints.
- Administrative intent-to-custody binding.
- SHA-256 commitments and verified blockchain receipts.
- Transaction reservation, monitoring and recovery.
- Administrative audit events.
- Secure agent and anchor REST APIs.
- Separately validated ERC-1155 digital custody extension.

### Week 3 documentation

- [Technical delivery and handover](docs/WEEK3_DELIVERY.md)
- [Updated domain model](docs/uml/01_class_diagram.md)
- [Agent workflow](docs/uml/04_week3_agent_workflow.md)
- [Blockchain and approval sequences](docs/uml/05_week3_blockchain_sequence.md)
- [ERC-1155 demonstration evidence](reports/week3_erc1155_demo.json)

### Local LLM

Install Ollama on the host:

    ollama pull qwen2.5:3b

Configure the backend environment:

    OLLAMA_BASE_URL=http://host.docker.internal:11434
    OLLAMA_MODEL=qwen2.5:3b

Do not commit .env or private commitment secrets.

### Agent endpoints

- POST /api/v1/pharma-agent/
- POST /api/v1/darja-intent/
- GET and POST /api/v1/anchor-requests/
- Administrative review, start, approve, reject, resume,
  submit and monitor actions.
- GET /api/v1/zk-receipts/

Example authenticated agent payload:

```json
{
    "text": "Thabetli stock GTIN 00000009000018 fi Sfax",
    "synthetic": true,
    "as_of": "2025-12-30",
    "enable_rebalancing": false
}
```

Synthetic mode requires national administrator access.

### Solidity validation

    git submodule update --init contracts/lib/openzeppelin-contracts
    bash scripts/test_pharma_solidity.sh

The combined Solidity suite contains 29 tests.

### Important limitations

The operational blockchain workflow uses PharmaSovereignLedger.
PharmaCustodyToken was demonstrated separately on an isolated
Anvil network and is not yet integrated with the operational
Django custody path.

The cryptographic mechanism is a salted SHA-256 commitment,
not a generated zero-knowledge proof.

Insufficient pharmaceutical evidence blocks operational
blockchain submission.

Never replay historical transfers as new operations.

Do not use docker compose down -v to troubleshoot this project.
Preserve PostgreSQL and Anvil persistent volumes.

See the Week 3 delivery report for detailed results,
fresh-environment requirements and Week 4 handover notes.

<!-- PHARMA V4 RELEASE -->
## Livraison V4 — Weeks 1 à 3

- [Guide de livraison et configuration](docs/final/00_RELEASE_V4.md)
- [UML et séquences à jour](docs/uml/06_v4_current_models_and_sequences.md)
- [Preuves et résultats de validation](reports/week3_hardening_validation.json)

Les anciens documents restent disponibles comme historique. Les contrats renforcés ont été validés sur une chaîne isolée ; ne pas remplacer les artefacts d'un déploiement actif.
