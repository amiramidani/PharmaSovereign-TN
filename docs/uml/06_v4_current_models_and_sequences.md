# UML des modèles Django — V4

Diagramme généré à partir des métadonnées Django du code courant. Les classes Django externes à l’application sont signalées, sans détail de leurs attributs. Les contraintes et index sont listés après le diagramme.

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

## Contraintes et index déclarés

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
| PharmacyNode | — | — |
| StakeholderUser | — | — |

Les contraintes propres aux champs (unicité, nullabilité et clés étrangères) restent définies dans le modèle et les migrations. Les identifiants logiques d’audit ne sont pas convertis en relations UML fictives.

## Séquence — consultation et télémétrie

```mermaid
sequenceDiagram
    participant S as Simulateur
    participant G as gRPC
    participant D as Django PostgreSQL
    participant A as LangGraph
    participant M as FastMCP
    participant U as Utilisateur JWT
    S->>G: Telemetrie protobuf HMAC
    G->>G: Authentifier et verifier le lot
    alt Gouvernorat incoherent
        G->>D: Enregistrer GEOGRAPHIC_DIVERSION sans doublon
        G-->>S: Rejeter la lecture, signaler anomalie
    else Gouvernorat coherent
        G->>D: Persister lecture et analyse thermique
        opt Evenement thermique admissible
            G->>A: Dispatch de l anomalie
            A->>M: Consultation autorisee
            M-->>A: Contexte
            A->>D: Trace liee a evenement
        end
    end
    U->>D: POST darja-intent ou pharma-agent
    D->>A: V4 hybride et scope JWT
    A->>M: Consultation si identifiants suffisants
    M-->>A: Contexte metier
    A->>A: Politique et reanalyse bornee
    A->>D: Checkpoints et trace
    D-->>U: Recommandation ou clarification
```

## Séquence — garde numérique en test isolé

```mermaid
sequenceDiagram
    participant P as Requerant
    participant A as REST LangGraph
    participant H as Administrateur
    participant D as PostgreSQL de test
    participant L as Ledger
    participant C as ERC1155
    P->>A: Demande de transfert Darja
    A->>D: Trace en attente de revue
    H->>D: Proposition et decision
    H->>A: Liaison exacte du lot et mouvement
    Note over A,D: Test isole avec fixtures et Qwen simule
    A->>L: Ancrage commitment sale
    L-->>A: Recu verifie
    A->>C: Lier commitment et transferer garde
    C-->>A: Event et recu
    A->>D: Verifier et reconcilier la garde numerique
    Note over A,D: Garde physique non executee; production bloquee sans preuves
```
