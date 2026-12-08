# Week 3 - Blockchain and custody workflow

## Administrative binding and persistent approval

```mermaid
sequenceDiagram
    actor A as National administrator
    participant R as Anchor REST API
    participant B as Intent binding service
    participant D as PostgreSQL
    participant G as LangGraph checkpoint workflow
    participant P as Pharmaceutical execution gate
    participant W as Web3 client
    participant L as PharmaSovereignLedger

    A->>R: Create anchor request
    R->>B: Match execution and custody record
    B->>D: Verify identity, lot, GTIN and destination
    B->>D: Create pending request
    R-->>A: PENDING

    A->>R: Start workflow
    R->>G: Start persistent review
    G->>D: Save checkpoint
    G-->>A: Interrupt for human approval

    A->>R: Approve request
    R->>D: Record authorized approval
    R->>D: Store salted SHA-256 commitment

    A->>R: Resume workflow
    R->>G: Reload checkpoint
    G->>D: Recheck persisted decision

    A->>R: Submit anchor
    R->>P: Validate execution evidence

    alt Insufficient pharmaceutical evidence
        P-->>R: Execution blocked
        R-->>A: No transaction submitted
    else Verified evidence
        R->>D: Reserve submission and bind network
        R->>W: Submit commitment
        W->>L: anchorCustodyCommitment
        L-->>W: Transaction hash
        W-->>R: Submission result
        R->>D: Persist transaction hash
        A->>R: Monitor transaction
        R->>W: Verify receipt and event
        R->>D: Reconcile OnChainZKReceipt
    end
```

The positive anchoring path was tested on an isolated Anvil chain
with controlled execution-evidence fixtures.

The current operational evidence gate blocks submission when
provenance, quantity, authenticity or thermal evidence is insufficient.

## Anchor request states

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: Authorized approval
    PENDING --> REJECTED: Authorized rejection
    APPROVED --> SUBMITTED: Evidence gate and reservation
    SUBMITTED --> ANCHORED: Verified receipt
    APPROVED --> ANCHORED: Authorized receipt recovery
    SUBMITTED --> SUBMITTED: Pending or reconciliation required
```

The ERROR status is defined by the model but is not represented
as an automatic retry transition.

## Isolated ERC-1155 digital custody demonstration

```mermaid
sequenceDiagram
    actor A as Test administrator
    actor B as Separate commitment binder
    participant L as PharmaSovereignLedger
    participant C as PharmaCustodyToken
    participant S as Synthetic source wallet
    participant T as Synthetic destination wallet

    A->>C: Authorize test pharmacy wallets
    A->>C: Register synthetic batch token
    C-->>S: Initial balance 1
    A->>L: Anchor salted SHA-256 commitment
    B->>L: Verify commitment exists
    B->>C: Bind commitment to token and wallets
    A->>C: Transfer custody
    C->>L: Verify commitment
    C->>C: Validate binding and prevent reuse
    C-->>S: Final balance 0
    C-->>T: Final balance 1
    C-->>A: BatchCustodyTransferred event
```

## Important architectural distinction

- PharmaSovereignLedger is integrated with the Django anchoring workflow.
- PharmaCustodyToken is a separately validated Solidity extension.
- The digital custody demonstration used Anvil chain 31339.
- No physical medicine transfer occurred.
- No real pharmacy wallet was configured.
- The binding role provides trusted attestation, not an autonomous ZK proof.
- The extension is not yet connected to the operational Django workflow.
- Historical custody records must not be replayed as new transfers.

The actual demonstration evidence is available in
reports/week3_erc1155_demo.json.
