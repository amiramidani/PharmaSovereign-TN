# Week 3 - Pharmaceutical agent workflow

## Agent execution and pharmaceutical consultation

```mermaid
sequenceDiagram
    actor U as Authorized user
    participant API as Django REST API
    participant A as Access control
    participant L as Ollama Qwen 2.5 3B
    participant G as LangGraph
    participant M as Pharmaceutical MCP
    participant D as PostgreSQL
    participant ML as Pharmaceutical analysis
    participant P as Policy Gate

    U->>API: POST /api/v1/pharma-agent/
    API->>A: Validate JWT and current access scope
    API->>G: Run secure pharmaceutical agent
    G->>L: Parse multilingual request
    L-->>G: Structured pharmaceutical intent
    G->>G: Validate intent and identifiers

    alt Missing information
        G-->>API: CLARIFICATION_REQUIRED
    else Transfer request
        G-->>API: Human review required
    else Read-only consultation
        G->>M: Retrieve authorized context
        M->>D: Query scoped pharmaceutical data
        D-->>M: Inventory or batch information
        M-->>G: Context result

        opt Retryable connection error
            G->>M: Retry once
            M-->>G: Context or error
        end

        G->>ML: Analyze available context
        ML-->>G: Findings and recommendation
        G-->>API: Structured result
    end

    API->>P: Enforce secure agent policy
    API->>A: Recheck current access
    API->>D: Persist AgentLoopExecution
    API-->>U: Execution ID and recommendation
```

The policy is evaluated inside the secure agent service.
The API persists its resulting decision and rechecks access.

## LangGraph conditional routing

```mermaid
flowchart TD
    A[Intake] --> B[Validate intent]
    B --> C{Intent state}
    C -->|Incomplete| D[Clarification]
    C -->|Transfer request| E[Human review]
    C -->|Read consultation| F[Retrieve MCP context]
    F --> G{Retryable error and attempt below 2}
    G -->|Yes| H[Retry context]
    H --> F
    G -->|No| I[Analyze context]
    I --> J{Synthetic shortage rebalancing enabled}
    J -->|Yes| K[Emergency Rebalancing Planner]
    K --> L[Pharmaceutical safety]
    J -->|No| M[Return result]
    L --> M
    D --> M
    E --> M
```

## Demonstration result

- Input: Thabetli stock GTIN 00000009000018 fi Sfax
- Intent: CHECK_STOCK
- Reference date: 2025-12-30
- Provider: Ollama
- Model: qwen2.5:3b
- MCP tool: get_medicine_stock
- Available synthetic stock: 127 units
- Policy decision: READ_ONLY_ALLOWED
- Response: HTTP 201
- Measured duration: 14.1 seconds
- No physical or blockchain action executed

The demonstration insertion was rolled back after verification.
The figures describe synthetic academic data, not actual hospital stocks.
