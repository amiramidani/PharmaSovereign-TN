# UML final — PharmaSovereign-TN

Métadonnées des modèles Django actuels, y compris migration 0009. Les modèles externes sont représentés sans leurs attributs.

```mermaid
classDiagram
class AgentLoopExecution {
  +BigAutoField id
  +ForeignKey anomaly_event
  +CharField thread_id
  +CharField trigger_source
  +TextField darja_transcript
  +JSONField parsed_intent_json
  +JSONField mcp_tools_invoked
  +JSONField skills_executed
  +TextField final_recommendation
  +FloatField confidence_score
  +DateTimeField created_at
}
class AnomalyAndForecastEvent {
  +BigAutoField id
  +ForeignKey batch
  +DateTimeField detected_at
  +CharField anomaly_type
  +CharField severity
  +FloatField isolation_forest_score
  +FloatField forecasted_deficit_24h
  +OneToOneField source_reading
  +FloatField rolling_zscore
  +BooleanField thermal_excursion
  +BooleanField ml_anomaly
  +CharField detection_method
  +JSONField temperature_forecast_json
  +BooleanField forecast_excursion_risk
  +CharField diversion_fingerprint
  +JSONField diversion_evidence_json
}
class ColdChainReading {
  +BigAutoField id
  +ForeignKey batch
  +DateTimeField timestamp
  +FloatField temperature_c
}
class CustodyAnchorAuditEvent {
  +BigAutoField id
  +UUIDField correlation_id
  +PositiveBigIntegerField actor_id
  +PositiveBigIntegerField request_id
  +CharField operation
  +CharField phase
  +PositiveSmallIntegerField http_status
  +DateTimeField created_at
}
class CustodyAnchorRequest {
  +BigAutoField id
  +OneToOneField transfer
  +OneToOneField agent_execution
  +ForeignKey approved_by
  +CharField status
  +CharField commitment_hash
  +CharField tx_hash
  +CharField contract_address
  +PositiveIntegerField chain_id
  +DateTimeField approved_at
  +DateTimeField created_at
  +DateTimeField updated_at
}
class CustodyTransfer {
  +BigAutoField id
  +ForeignKey batch
  +ForeignKey from_node
  +ForeignKey to_node
  +DateTimeField timestamp
}
class MedicineBatch {
  +BigAutoField id
  +ForeignKey current_node
  +CharField gtin
  +CharField lot_number
  +DateField expiry_date
  +CharField assigned_governorate
}
class MedicineInventorySnapshot {
  +BigAutoField id
  +ForeignKey pharmacy_node
  +CharField gtin
  +DateField date
  +PositiveIntegerField opening_stock
  +PositiveIntegerField received_quantity
  +PositiveIntegerField demand_quantity
  +PositiveIntegerField dispensed_quantity
  +PositiveIntegerField closing_stock
  +BooleanField is_synthetic
  +DateTimeField created_at
}
class OnChainZKReceipt {
  +BigAutoField id
  +OneToOneField agent_execution
  +CharField zk_commitment_hash
  +JSONField public_inputs_json
  +CharField tx_hash
  +PositiveIntegerField block_number
  +CharField network_name
  +BooleanField is_verified_on_chain
}
class PharmaNotification {
  +BigAutoField id
  +CharField event_key
  +CharField kind
  +TextField message
  +DateTimeField created_at
}
class PharmacyNode {
  +UUIDField id
  +CharField name
  +CharField node_type
  +CharField governorate
  +CharField contract_address
  +DateTimeField created_at
}
class StakeholderUser {
  +BigAutoField id
  +CharField password
  +DateTimeField last_login
  +BooleanField is_superuser
  +CharField username
  +CharField first_name
  +CharField last_name
  +CharField email
  +BooleanField is_staff
  +BooleanField is_active
  +DateTimeField date_joined
  +CharField role
  +CharField governorate
  +CharField wallet_address
  +CharField preferred_dialect
  +ForeignKey pharmacy_node
  +ManyToManyField groups
  +ManyToManyField user_permissions
}
class Group
class Permission
AnomalyAndForecastEvent "0..1" -- "0..*" AgentLoopExecution : anomaly_event
MedicineBatch "1" -- "0..*" AnomalyAndForecastEvent : batch
ColdChainReading "0..1" -- "0..1" AnomalyAndForecastEvent : source_reading
MedicineBatch "1" -- "0..*" ColdChainReading : batch
CustodyTransfer "1" -- "0..1" CustodyAnchorRequest : transfer
AgentLoopExecution "1" -- "0..1" CustodyAnchorRequest : agent_execution
StakeholderUser "0..1" -- "0..*" CustodyAnchorRequest : approved_by
MedicineBatch "1" -- "0..*" CustodyTransfer : batch
PharmacyNode "1" -- "0..*" CustodyTransfer : from_node
PharmacyNode "1" -- "0..*" CustodyTransfer : to_node
PharmacyNode "1" -- "0..*" MedicineBatch : current_node
PharmacyNode "1" -- "0..*" MedicineInventorySnapshot : pharmacy_node
AgentLoopExecution "1" -- "0..1" OnChainZKReceipt : agent_execution
PharmacyNode "0..1" -- "0..*" StakeholderUser : pharmacy_node
Group "0..*" -- "0..*" StakeholderUser : groups
Permission "0..*" -- "0..*" StakeholderUser : user_permissions
```

## Contraintes et index

| Modèle | Contraintes | Index |
|---|---|---|
| AgentLoopExecution | — | — |
| AnomalyAndForecastEvent | — | — |
| ColdChainReading | unique_batch_reading_timestamp | tunisoverei_batch_i_32459f_idx |
| CustodyAnchorAuditEvent | unique_anchor_audit_phase | tunisoverei_actor_i_5a2295_idx, tunisoverei_operati_36d482_idx |
| CustodyAnchorRequest | — | tunisoverei_status_61d51b_idx |
| CustodyTransfer | — | tunisoverei_batch_i_d3b988_idx |
| MedicineBatch | unique_gtin_lot | — |
| MedicineInventorySnapshot | unique_pharma_daily_inventory, pharma_dispensed_lte_demand, pharma_dispensed_lte_supply, pharma_stock_balance_valid | pharma_inventory_history |
| OnChainZKReceipt | — | — |
| PharmaNotification | — | — |
| PharmacyNode | — | — |
| StakeholderUser | — | — |

## Séquences complémentaires Week 4

Les séquences télémétrie gRPC, anti-diversion et garde numérique isolée restent dans [06_v4_current_models_and_sequences.md](06_v4_current_models_and_sequences.md).

```mermaid
sequenceDiagram
    participant U as Dashboard
    participant D as REST Django JWT
    participant A as V4 LangGraph Ollama
    participant M as FastMCP ML
    participant P as PostgreSQL
    U->>D: Consultation avec JWT
    D->>A: Intention et scope
    A->>M: Consultation autorisee
    M-->>A: Contexte et analyse
    A->>P: Checkpoint et trace
    A-->>D: Recommandation sans transfert automatique
    D-->>U: Resultat metier et details techniques
```

```mermaid
sequenceDiagram
    participant D as Django
    participant N as n8n
    participant P as PostgreSQL
    participant U as Dashboard
    D->>N: Webhook authentifie
    N->>N: Valider type et identifiant
    N->>D: Callback authentifie
    D->>P: Notification dedupliquee
    U->>D: GET notifications avec JWT
    D-->>U: Boite de reception selon RBAC
```

```mermaid
sequenceDiagram
    participant U as Dashboard
    participant D as Django
    participant P as PostgreSQL
    participant B as Anvil
    U->>D: GET receipt verify avec JWT
    D->>P: Charger recu autorise
    D->>B: Lire transaction et commitment
    B-->>D: Donnees de la chaine
    D-->>U: Resultat de verification
```
