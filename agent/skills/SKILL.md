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

## DarjaPharmaIntentParserSkill

- Input: Tunisian Darja, Arabizi, Arabic or French text.
- Output: structured pharmaceutical intent.
- Supported intents: stock, shortage, batch verification,
  cold-chain analysis and transfer requests.
- Unknown or ambiguous requests require clarification.
- No automatic inventory or blockchain modification.
- Rule-based parsing; Groq integration belongs to Week 3.

REST endpoint: POST /api/v1/darja-intent/

Example JSON body:

    {"text": "Choufli stock mta3 dwa"}

JWT authentication and role permissions are required.
The endpoint records the intake in PostgreSQL.
It does not run the complete autonomous agent.
