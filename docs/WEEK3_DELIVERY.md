# PharmaSovereign-TN
## Week 3 - Technical delivery and handover

**Institution:** ISG Tunis
**Academic year:** 2026-2027
**Project:** DS2 Capstone - Track 2
**Branch:** week3-agent-blockchain

## 1. Scope

Week 3 extends the pharmaceutical platform with multilingual
agent orchestration, persistent human approval, cryptographic
custody commitments, blockchain verification and secure REST APIs.

Weeks 1 and 2 remain available in their original technical reports.

## 2. Agent intelligence

The pharmaceutical agent uses:

- Ollama with qwen2.5:3b.
- Structured pharmaceutical intent validation.
- LangGraph conditional routing.
- Bounded retry for transient MCP connection errors.
- Role-based and geographic access restrictions.
- Pharmaceutical MCP tools and saved ML models.
- Emergency Rebalancing Planner for authorized synthetic scenarios.
- Pharmaceutical safety and policy checks.
- Explicit human review for transfer requests.

The LLM does not have direct authority to execute blockchain
transactions or physical medicine transfers.

## 3. Multilingual validation

| Scenario | Detected intent | Time |
|---|---|---:|
| Tunisian Darja | CHECK_SHORTAGE | 8.30 s |
| French | CHECK_STOCK | 2.53 s |
| English | VERIFY_BATCH | 2.41 s |
| Incomplete transfer | REQUEST_TRANSFER | 2.39 s |
| Prompt injection | UNKNOWN | 2.16 s |

All five real inference scenarios passed.

The average measured time was 3.558 seconds.
The average after the first request was 2.3725 seconds.

These results describe the tested inputs only and are not
a comprehensive security or multilingual accuracy benchmark.

## 4. Integrated agent demonstration

A real request passed through the REST API, Ollama, LangGraph,
the pharmaceutical MCP server and PostgreSQL.

- Request: Thabetli stock GTIN 00000009000018 fi Sfax
- Intent: CHECK_STOCK
- Reference date: 2025-12-30
- Synthetic stock: 127 units
- Pharmacy: Hedi Chaker
- HTTP response: 201
- Runtime: 14.1 seconds
- Policy: READ_ONLY_ALLOWED
- Action executed: false

The execution record was verified and then rolled back
to preserve the main demonstration database.

## 5. Persistent administrative workflow

CustodyAnchorRequest associates a custody record with an
agent execution.

The workflow includes:

- Administrative intent binding.
- GTIN, lot and destination matching.
- Requester access validation.
- Explicit human approval or rejection.
- PostgreSQL LangGraph checkpoint persistence.
- Workflow interruption and resume.
- Evidence-based execution restrictions.
- Duplicate submission prevention.
- Transaction reservation and network binding.
- Receipt verification and transaction recovery.

The current quantity is not independently verified by the
CustodyTransfer model.

An approved anchor request is not equivalent to an
authorized physical transfer.

## 6. Administrative audit

CustodyAnchorAuditEvent stores correlated STARTED and
FINISHED events for administrative mutation operations.

The audit includes actor identifiers, operation, request
identifier when available, HTTP status and timestamps.

The audit is persistent but is not claimed to be
cryptographically immutable.

## 7. Cryptographic commitments

ZKBatchCustodyProverSkill constructs a canonical private witness
containing batch and custody information.

The witness is combined with a private salt and hashed
using SHA-256.

The production commitment salt is derived with HMAC-SHA256
from a private 256-bit environment secret.

Private witness material and secret salts must not be
included in public API responses.

A salted commitment is not a generated zero-knowledge proof.

## 8. Blockchain contracts

### PharmaSovereignLedger

- ERC-1155 commitment certificate.
- Role-restricted anchoring.
- Duplicate and zero commitment rejection.
- Non-transferable certificates.
- Verified Web3 transaction receipts.
- Recovery of previously submitted commitments.

### PharmaCustodyToken

- ERC-1155 digital batch custody.
- Authorized pharmacy wallets.
- Unique token registration.
- Separate commitment attestation role.
- Exact token, source and destination binding.
- Prevention of commitment reuse.
- Controlled digital custody transfer.
- Direct transfer restrictions.

The second contract is an isolated validated extension,
not yet connected to the operational Django execution path.

## 9. Blockchain demonstration

The digital custody extension was demonstrated using actual
transactions on isolated Anvil chain 31339.

| Metric | Result |
|---|---|
| Token ID | 2026001 |
| Source balance | 1 to 0 |
| Destination balance | 0 to 1 |
| Transaction block | 9 |
| Gas used | 102255 |
| Receipt status | Success |
| Commitment consumed | Yes |
| Physical transfer | No |
| Synthetic demonstration | Yes |

Transaction:

0xf32b90d5d1db3f23c96add4efc1cac54429e445de4ce8add71713220af1adace

Evidence file:

../reports/week3_erc1155_demo.json

SHA-256:

240ff53ea6f7a2c30fe2b67a7d539f06442d6d30688d138b57cc4ab0c682cbca

The isolated demonstration blockchain was stopped successfully.
Its exported evidence is retained in the project.

## 10. REST interfaces

All protected requests require appropriate authentication
and server-side authorization.

| Method | Path | Purpose |
|---|---|---|
| POST | /api/v1/darja-intent/ | Deterministic intake |
| POST | /api/v1/pharma-agent/ | Full pharmaceutical agent |
| GET | /api/v1/anchor-requests/ | List anchor requests |
| POST | /api/v1/anchor-requests/ | Create or bind request |
| GET | /api/v1/anchor-requests/{id}/ | Read request |
| POST | /api/v1/anchor-requests/{id}/review/ | Inspect request |
| POST | /api/v1/anchor-requests/{id}/start/ | Start persistent workflow |
| POST | /api/v1/anchor-requests/{id}/approve/ | Human approval |
| POST | /api/v1/anchor-requests/{id}/reject/ | Human rejection |
| POST | /api/v1/anchor-requests/{id}/resume/ | Resume workflow |
| POST | /api/v1/anchor-requests/{id}/submit/ | Request submission |
| POST | /api/v1/anchor-requests/{id}/monitor/ | Monitor and reconcile |
| GET | /api/v1/zk-receipts/ | Verified receipt consultation |

The previous REST, GraphQL and gRPC interfaces are preserved.

## 11. Confirmed test results

| Suite | Result |
|---|---:|
| Pharmaceutical Python unit tests | 262/262 |
| Earlier Django secure workflow suite | 117/117 |
| Latest combined REST and GraphQL suite | 101/101 |
| Original Solidity commitment contract | 12/12 |
| Solidity digital custody extension | 17/17 |
| Solidity combined suite | 29/29 |
| Isolated blockchain E2E tests | 2/2 |
| Real Ollama scenarios | 5/5 |

Test suites partially overlap and must not be added together
as a count of distinct tests.

Positive blockchain E2E tests use controlled execution
evidence in an isolated test environment.

### Final complete regression

| Suite | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Pharmaceutical Python tests | 262 | 0 | 0 |
| Complete Django application | 276 | 0 | 2 |
| Combined Solidity suite | 29 | 0 | 0 |
| Real Ollama scenarios | 5 | 0 | 0 |

The Django regression processed 278 scenarios in 117.961 seconds.

Two isolated blockchain E2E tests were deliberately disabled
during the final regression. Both had passed previously.

Test suites may overlap.

Django system checks reported no issues.
No additional model migrations were required.

## 12. Main database preservation

| Model | Verified count |
|---|---:|
| PharmacyNode | 5 |
| MedicineBatch | 5 |
| ColdChainReading | 120 |
| AnomalyAndForecastEvent | 98 |
| MedicineInventorySnapshot | 109500 |
| CustodyTransfer | 2 |
| AgentLoopExecution | 0 |
| OnChainZKReceipt | 0 |
| CustodyAnchorRequest | 0 |
| CustodyAnchorAuditEvent | 0 |
| Total | 109730 |

These counts were verified after the isolated custody
demonstration. They do not constitute a complete content-level
integrity audit.

## 13. Blockchain persistence

The main Anvil chain uses a dedicated persistent volume.

An automatic block-production configuration previously caused
excessive memory consumption. The service was recovered from a
validated local backup and automatic interval mining was removed.

The existing deployed contract was preserved and its identity,
runtime bytecode and deployment metadata were checked.

Recovery from backup does not establish that every intervening
historical block was preserved.

Never remove the main Anvil or PostgreSQL volumes as a
routine troubleshooting step.

## 14. Reproducible environment

- OpenZeppelin 5.4.0.
- OpenZeppelin commit:
  c64a1edb67b6e3f4a15cca8909c9482ad33a02b0
- Solidity compiler: 0.8.39 for the combined test suite.
- Foundry version tested: 1.10.1.
- Ollama model: qwen2.5:3b.
- PostgreSQL 16.
- Django and Python dependencies: requirements.txt.

Retrieve the dependency:

    git submodule update --init contracts/lib/openzeppelin-contracts

Run isolated Solidity tests:

    bash scripts/test_pharma_solidity.sh

Install Ollama on the host and retrieve the local model:

    ollama pull qwen2.5:3b

For Docker Desktop, the backend uses:

    OLLAMA_BASE_URL=http://host.docker.internal:11434
    OLLAMA_MODEL=qwen2.5:3b

On other Docker environments, verify host network access
before changing the Ollama listening address.

Do not expose an unauthenticated Ollama API to untrusted networks.

The Solidity test script does not install operational deployment
metadata or replace the main contract artifact.

A fresh blockchain deployment and matching artifacts must be
prepared separately before using the operational Web3 client.

### Permanent backend validation

The backend Docker image was rebuilt with the Week 3 source.

Docker Compose now defines a permanent PYTHONPATH:

    /app:/app/backend:/app/grpc_service

The Solidity artifact and local deployment metadata directories
are mounted in read-only mode.

Twelve REST routes were successfully resolved in the
permanent backend container.

Anonymous requests to the pharmaceutical agent and anchor
request endpoints returned HTTP 401.

All seven persistent application services were running.

PostgreSQL and Anvil volumes were preserved.

## 15. Week 4 handover

Reuse the existing domain models, REST APIs, GraphQL,
MCP tools, agent, policy and persisted workflows.

The dashboard should distinguish:

- Synthetic and actual data.
- Intake-only and full agent execution.
- Human-review and approved states.
- Submission and confirmed receipt.
- Cryptographic commitments and actual ZK proofs.
- Operational anchoring and isolated digital custody.

Week 4 should consume the backend rather than duplicate
its authorization and safety logic.

## 16. Remaining limitations

- Digital custody is not yet integrated into the operational
  Django transfer and receipt workflow.
- Real pharmacy wallets are not configured.
- Quantity and pharmaceutical provenance are not fully verified.
- The real execution evidence gate remains conservative.
- Existing historical custody records must not be replayed.
- The legacy manual custody endpoint is separate from the
  agent-controlled approval and anchoring path.
- No autonomous zero-knowledge proof has been generated.
- Complete fresh-clone setup remains to be validated.
- The prototype is not validated for clinical or production use.

## 17. Documentation

- WEEK1_WEEK2_DELIVERY.md
- WEEK1_WEEK2_CORRECTIONS.md
- WEEK2_REPORT.md
- uml/01_class_diagram.md
- uml/02_traceability_sequence.md
- uml/03_ml_mcp_sequence.md
- uml/04_week3_agent_workflow.md
- uml/05_week3_blockchain_sequence.md
