# PharmaSovereign-TN — Modular Agent Skills

## 1. GS1BarcodeAndLotVerifierSkill

Inputs:
- gtin
- lot_number
- as_of

Responsibilities:
- Validate GTIN-14 format and checksum.
- Verify batch registration in PostgreSQL.
- Check expiration and current pharmacy node.

Outputs:
- Registration status.
- Expiration status.
- Eligibility for human review.

A registered barcode does not establish
cryptographic authenticity.

## 2. ColdChainThermalDriftSkill

Input:
- reading_id

Responsibilities:
- Retrieve causal temperature history.
- Detect configured thermal excursions.
- Reuse the saved IsolationForest model.
- Apply the rolling Z-score and hybrid detector.
- Provide temperature forecasts.

Forecast horizons:
- 15 minutes.
- 30 minutes.
- 60 minutes.

Insufficient history must be reported explicitly.

Critical excursions require pharmacist review.

## 3. ZKBatchCustodyProverSkill

Inputs:
- transfer_id
- optional salt

Responsibilities:
- Retrieve the custody transfer.
- Validate batch identifiers.
- Generate a salted SHA-256 commitment.
- Separate public and private material.

Outputs:
- Commitment hash.
- Public inputs.
- Private witness and salt.
- Verification status.

Limitations:

A salted commitment is not a complete ZK proof.
Week 2 does not execute blockchain transactions.
Actual proof and settlement integration belongs
to the subsequent blockchain implementation.

Private material must not be exposed by dashboards
or public MCP resources.
