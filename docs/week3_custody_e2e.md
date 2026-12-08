# Isolated ERC-1155 custody E2E and Darja V2

This optional test uses only PostgreSQL test_tunisovereign_db and a fresh isolated Anvil chain 31340 on port 18546. It verifies an actual Django approval, ledger anchoring and ERC-1155 transfer with two event types, then updates a synthetic batch in the test database. The production evidence gate is deliberately unchanged; provenance, authenticity and quantity remain unverified. The test reconciliation is not a live API or production service. The ERC-1155 quantity 1 is a digital lot token, not a medicine unit count. The salted commitment is not a full ZK proof. No real or physical transfer is authorized.

Darja V2 adds a selective read-only classifier fallback at confidence >= 0.55; conflicting or missing transfer evidence remains blocked. The experimental hybrid remains opt-in. Compare the same benchmark for development diagnostics only; independent human-annotated testing is still required.
