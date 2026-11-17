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
