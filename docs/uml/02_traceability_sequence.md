# Pharmaceutical traceability

## Barcode verification and custody transfer

```mermaid
sequenceDiagram
    actor P as Pharmacist
    participant API as Django REST API
    participant A as Authentication and RBAC
    participant D as PostgreSQL

    P->>API: Scan GTIN and lot number
    API->>A: Validate JWT and permissions
    A-->>API: Access decision

    alt Unauthorized request
        API-->>P: Access denied
    else Authorized request
        API->>API: Validate GTIN checksum
        API->>D: Find registered medicine batch
        D-->>API: Batch information
        API->>API: Verify expiry date
        API-->>P: Verification result
    end

    P->>API: Request custody transfer
    API->>A: Verify transfer permissions
    API->>D: Record transfer and update holder
    D-->>API: Transaction result
    API-->>P: Transfer response
```

## GraphQL custody lineage

```mermaid
sequenceDiagram
    actor U as Authorized user
    participant G as GraphQL API
    participant A as JWT and RBAC
    participant L as DataLoaders
    participant D as PostgreSQL

    U->>G: Request pharmacy and batch lineage
    G->>A: Authenticate and scope access
    G->>D: Retrieve authorized pharmacy nodes
    G->>L: Load batches and custody transfers
    L->>D: Execute grouped database queries
    D-->>L: Related records
    L-->>G: Nested results
    G-->>U: GraphQL response
```
