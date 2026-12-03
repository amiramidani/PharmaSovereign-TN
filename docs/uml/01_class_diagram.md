# PharmaSovereign-TN - UML class diagram

## Django domain model

```mermaid
classDiagram
    class StakeholderUser {
        +id
        +CharField role
        +CharField governorate
        +CharField wallet_address
        +CharField preferred_dialect
        +ForeignKey pharmacy_node
    }
    class PharmacyNode {
        +id
        +CharField name
        +CharField node_type
        +CharField governorate
        +CharField contract_address
        +DateTimeField created_at
    }
    class MedicineBatch {
        +id
        +ForeignKey current_node
        +CharField gtin
        +CharField lot_number
        +DateField expiry_date
        +CharField assigned_governorate
    }
    class ColdChainReading {
        +id
        +ForeignKey batch
        +DateTimeField timestamp
        +FloatField temperature_c
    }
    class CustodyTransfer {
        +id
        +ForeignKey batch
        +ForeignKey from_node
        +ForeignKey to_node
        +DateTimeField timestamp
    }
    class AnomalyAndForecastEvent {
        +id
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
    }
    class AgentLoopExecution {
        +id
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
    class OnChainZKReceipt {
        +id
        +OneToOneField agent_execution
        +CharField zk_commitment_hash
        +JSONField public_inputs_json
        +CharField tx_hash
        +PositiveIntegerField block_number
        +CharField network_name
        +BooleanField is_verified_on_chain
    }
    class MedicineInventorySnapshot {
        +id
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
    PharmacyNode "0..1" -- "0..*" StakeholderUser : pharmacy_node
    PharmacyNode "1" -- "0..*" MedicineBatch : current_node
    MedicineBatch "1" -- "0..*" ColdChainReading : batch
    MedicineBatch "1" -- "0..*" CustodyTransfer : batch
    PharmacyNode "1" -- "0..*" CustodyTransfer : from_node
    PharmacyNode "1" -- "0..*" CustodyTransfer : to_node
    MedicineBatch "1" -- "0..*" AnomalyAndForecastEvent : batch
    ColdChainReading "0..1" -- "0..1" AnomalyAndForecastEvent : source_reading
    AgentLoopExecution "1" -- "0..1" OnChainZKReceipt : agent_execution
    PharmacyNode "1" -- "0..*" MedicineInventorySnapshot : pharmacy_node
```
