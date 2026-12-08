# Diagrammes de travail — PharmaSovereign-TN
Ces diagrammes Mermaid sont des propositions issues des sources `models.py` exportées lors de W3.12–13 et des corrections ultérieures documentées. Ils doivent être comparés à la version finale avant inclusion dans les slides. Les attributs techniques non essentiels ne sont pas tous représentés. Aucun UML final complet n'a été fourni pour vérification.

## 1. UML de classes métier

```mermaid
classDiagram
class StakeholderUser {
  role: TextChoices
  governorate: str
  wallet_address: str?
  preferred_dialect: str
}
class PharmacyNode {
  id: UUID
  name: str
  node_type: TextChoices
  governorate: str
  contract_address: str
}
class MedicineBatch {
  gtin: str
  lot_number: str
  expiry_date: date
  assigned_governorate: str
}
class ColdChainReading {
  timestamp: datetime
  temperature_c: float
}
class CustodyTransfer {
  timestamp: datetime
}
class AnomalyAndForecastEvent {
  anomaly_type: str
  severity: TextChoices
  isolation_forest_score: float?
  rolling_zscore: float?
  forecasted_deficit_24h: float
  thermal_excursion: bool
  temperature_forecast_json: JSON
}
class AgentLoopExecution {
  thread_id: str
  trigger_source: str
  darja_transcript: text
  parsed_intent_json: JSON
  mcp_tools_invoked: JSON
  skills_executed: JSON
  final_recommendation: text
  confidence_score: float
}
class OnChainZKReceipt {
  zk_commitment_hash: str unique
  tx_hash: str unique
  block_number: int
  network_name: str
  public_inputs_json: JSON
  is_verified_on_chain: bool
}
class MedicineInventorySnapshot {
  gtin: str
  date: date
  opening_stock: int
  received_quantity: int
  demand_quantity: int
  dispensed_quantity: int
  closing_stock: int
  is_synthetic: bool
}
class CustodyAnchorRequest {
  status: TextChoices
  commitment_hash: str?
  tx_hash: str?
  chain_id: int?
  contract_address: str
  approved_at: datetime?
}
class CustodyAnchorAuditEvent {
  correlation_id: UUID
  actor_id: int
  request_id: int?
  operation: str
  phase: TextChoices
  http_status: int?
}
PharmacyNode "0..1" -- "0..*" StakeholderUser : staff
PharmacyNode "1" -- "0..*" MedicineBatch : current_node
MedicineBatch "1" -- "0..*" ColdChainReading : readings
MedicineBatch "1" -- "0..*" AnomalyAndForecastEvent : anomalies
ColdChainReading "0..1" -- "0..1" AnomalyAndForecastEvent : source_reading
MedicineBatch "1" -- "0..*" CustodyTransfer : history
PharmacyNode "1" -- "0..*" CustodyTransfer : from_node
PharmacyNode "1" -- "0..*" CustodyTransfer : to_node
PharmacyNode "1" -- "0..*" MedicineInventorySnapshot : snapshots
AnomalyAndForecastEvent "0..1" -- "0..*" AgentLoopExecution : trigger
AgentLoopExecution "1" -- "0..1" OnChainZKReceipt : receipt
AgentLoopExecution "1" -- "0..1" CustodyAnchorRequest : binding
CustodyTransfer "1" -- "0..1" CustodyAnchorRequest : transfer
StakeholderUser "0..1" -- "0..*" CustodyAnchorRequest : approved_by
CustodyAnchorAuditEvent ..> CustodyAnchorRequest : request_id logique
CustodyAnchorAuditEvent ..> StakeholderUser : actor_id logique
```
Note : les champs d'audit actor_id et request_id sont numériques, non des clés étrangères. La proposition W3.18 est stockée dans parsed_intent_json de la trace, et n'est pas une nouvelle classe persistante. Les snapshots stock ne sont pas liés à un lot particulier. Contraintes importantes : (gtin,lot_number), (batch,timestamp), (pharmacy_node,gtin,date) uniques ; cohérence stock final et quantités ; reçus et commitments uniques.

## 2. UML de séquence — flux de consultation et anomalie

```mermaid
sequenceDiagram
    participant S as Simulateur
    participant G as gRPC
    participant D as Django / PostgreSQL
    participant M as ML
    participant A as LangGraph
    participant C as FastMCP / Skills
    participant U as Pharmacien
    S->>G: StreamTelemetry (protobuf + HMAC)
    G->>G: Vérifier signature, identité, ordre
    G->>D: Persister lecture sous verrou du lot
    G->>M: Analyse historique / prévision
    M->>D: Persister événement
    alt Anomalie admissible
        G->>A: Dispatch après persistance
        A->>C: Contexte autorisé / vérification
        C->>D: Lecture selon scope
        C-->>A: Preuves et état
        A->>D: Trace liée à événement
    end
    G-->>S: IngestAck
    U->>D: POST darja-intent (JWT)
    D->>A: Intent structuré et scope
    A->>C: Stock / lot / chaîne du froid
    C-->>A: Contexte
    A->>A: Policy gate, correction bornée
    A->>D: Trace et recommandation
    D-->>U: Réponse sans transfert automatique
```

## 3. UML de séquence — proposition et démonstration distincte

```mermaid
sequenceDiagram
    participant P as Pharmacien
    participant D as API / PostgreSQL
    participant H as Administrateur
    participant B as Gate métier
    P->>D: POST transfer-proposals
    D->>D: Vérifier intention, lot, scope, destination
    D-->>P: Proposition persistée
    H->>D: POST transfer-proposals/id/decision
    D->>D: Vérifier droits et état actuel
    D-->>H: Approuvée pour examen ou rejetée
    Note over D,B: Proposition non reliée à la soumission réelle
    Note over B: Provenance / authenticité / quantité inconnues = refus
```

Démonstration E2E séparée sur 31340, non route de production :
```mermaid
sequenceDiagram
    participant T as Test Django isolé
    participant A as Approbation / commitment
    participant L as Ledger Solidity
    participant C as CustodyToken ERC1155
    participant D as PostgreSQL de test
    T->>A: Créer fixtures et approuver
    A-->>T: Commitment salé
    T->>L: anchorCustodyCommitment
    L-->>T: Reçu vérifié
    T->>C: bindCommitment(lot, source, destination)
    T->>C: transferCustody
    C-->>T: Event + reçu confirmé
    T->>T: Vérifier événement, détenteur, soldes
    T->>D: Mettre à jour le détenteur synthétique
```

## 4. Architecture multiprotocole

```mermaid
flowchart LR
    U[Pharmacien / Auditeur / Admin] -->|REST JWT| D[Django 6 + RBAC]
    U -->|GraphQL| D
    S[Simulateur] -->|gRPC + HMAC| G[gRPC server]
    G --> D
    D <--> P[(PostgreSQL)]
    D <--> R[(Redis)]
    D --> ML[Isolation Forest / Z-score / forecasts]
    ML --> P
    D --> A[LangGraph]
    A --> O[Ollama Qwen2.5:3b]
    A --> H[NLP supervisé optionnel]
    A --> M[FastMCP + Skills]
    M --> P
    A --> K[Policy gate + human review]
    K --> E[Commitment / ancrage sécurisé]
    E --> B[Anvil / Web3.py]
    B -->|Receipt| D
    K -->|Preuves insuffisantes| X[Refus / clarification]
    W[Dashboard Week 4] -.->|REST GraphQL / live| D
    N[n8n Week 4] -.->|Boundary alerts| D
```
Les liens pointillés désignent des intégrations à finaliser en Week 4. L'ancrage réel reste bloqué lorsque les preuves métier sont insuffisantes ; les E2E synthétiques n'utilisent pas la chaîne métier.
