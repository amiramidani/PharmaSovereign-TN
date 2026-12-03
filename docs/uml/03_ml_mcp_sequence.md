# Machine learning MCP and agent skills

## Cold-chain anomaly detection

```mermaid
sequenceDiagram
    participant S as Telemetry simulator
    participant G as gRPC service
    participant D as PostgreSQL
    participant M as Pharma ML service
    participant I as IsolationForest
    participant F as Temperature forecasting

    S->>G: Submit temperature reading
    G->>G: Validate incoming telemetry
    G->>D: Resolve batch and store unique reading
    G->>M: Analyze reading
    M->>D: Retrieve causal batch history
    M->>M: Check thermal safety threshold

    alt Sufficient history
        M->>I: Calculate anomaly score
        M->>M: Combine safety ML and Z-score
        M->>F: Forecast 15 30 and 60 minutes
        F-->>M: Temperature forecasts
    else Insufficient history
        M->>M: Apply fixed threshold
    end

    M->>D: Persist anomaly or forecast event
    M-->>G: Analysis result
    G-->>S: Ingestion acknowledgement
```

## Pharmaceutical shortage forecasting

```mermaid
sequenceDiagram
    actor C as MCP client
    participant M as PCT Inventory MCP
    participant S as Inventory forecasting service
    participant D as PostgreSQL
    participant H as Saved demand model
    participant R as Shortage calculation

    C->>M: forecast_medicine_shortage
    M->>M: Validate request parameters
    M->>S: Request 24-hour forecast
    S->>D: Retrieve inventory history
    D-->>S: Historical demand and stock
    S->>S: Build causal features
    S->>H: Predict next-day demand
    H-->>S: Predicted demand
    S->>R: Compare demand and available supply
    R-->>S: Deficit and shortage risk
    S-->>M: Forecast result
    M-->>C: Structured response
```

## Pharmaceutical agent skills

```mermaid
sequenceDiagram
    actor C as Skill caller
    participant V as GS1BarcodeAndLotVerifierSkill
    participant T as ColdChainThermalDriftSkill
    participant Z as ZKBatchCustodyProverSkill
    participant D as Django services and database

    C->>V: Verify medicine batch
    V->>D: Check registration and expiry
    V-->>C: Verification result
    C->>T: Analyze cold-chain reading
    T->>D: Retrieve ML analysis
    T-->>C: Thermal risk and forecasts
    C->>Z: Prepare custody commitment
    Z->>D: Retrieve custody transfer
    Z-->>C: Commitment with verification status
    Note over Z,C: Commitment is not an on-chain proof
```
