# PharmaSovereign-TN — Week 2 Technical Report

## 1. Cold-chain anomaly detection

Methods evaluated:

- Fixed temperature threshold.
- Rolling statistical Z-score.
- IsolationForest.
- Hybrid AND.
- Hybrid OR.

Selected configuration: Hybrid OR
Rolling Z-score threshold: 5.0.

Final synthetic test results:

| Metric | Value |
|---|---:|
| Evaluated observations | 15904 |
| Reference anomalies | 1318 |
| Precision | 64.81% |
| Recall | 88.16% |
| F1-score | 74.70% |
| True positives | 1162 |
| False positives | 631 |
| False negatives | 156 |
| True negatives | 13955 |

IsolationForest ROC-AUC: approximately 0.9377.

## 2. Temperature forecasting

Selected method: Persistence.

| Horizon | Test MAE | Test RMSE |
|---|---:|---:|
| 15 minutes | 0.3026 | 0.7085 |
| 30 minutes | 0.3461 | 0.8178 |
| 60 minutes | 0.4383 | 1.0079 |

The separate linear early-warning experiment
has limited predictive performance:
F1-score approximately 20.32%.

## 3. Pharmaceutical inventory dataset

Synthetic dataset:

- 109500 daily observations.
- 30 medicine identifiers.
- 5 pharmacy nodes.
- 4 governorates.
- 150 inventory time series.
- 730 days.

Chronological split:

- Training: 76650 raw observations.
- Validation: 16350 observations.
- Final test: 16500 observations.

Training after feature preparation: 72450 rows.

## 4. Demand forecasting

Selected model:
HistGradientBoostingRegressor.

Forecast horizon: 24 hours.

Configuration:

- Maximum leaf nodes: 31.
- Learning rate: 0.05.
- Maximum iterations: 200.
- Random state: 42.

| Metric | Validation | Final test |
|---|---:|---:|
| MAE | 7.4972 | 9.7998 |
| RMSE | 16.7529 | 22.9286 |
| WAPE | 16.7888% | 16.6382% |

## 5. Shortage forecasting

Scenario: no confirmed replenishment.

| Metric | Validation | Final test |
|---|---:|---:|
| Precision | 94.48% | 95.35% |
| Recall | 94.43% | 95.40% |
| F1-score | 94.46% | 95.38% |
| Deficit MAE | 1.0540 | 2.8302 |

Final test confusion matrix:

- True positives: 4064.
- False positives: 198.
- False negatives: 196.
- True negatives: 12042.

These results evaluate a hypothetical scenario
without confirmed deliveries, not the prediction
of all observed real-world shortages.

## 6. Django and PostgreSQL integration

Verified features:

- Unique cold-chain readings per batch/timestamp.
- Unique daily inventory snapshots.
- Stock balance constraints.
- Non-negative quantities.
- Automatic gRPC cold-chain analysis.
- Persistent anomaly and forecast events.
- Duplicate prevention.

## 7. MCP and modular skills

Five pharmaceutical MCP tools.

Two domain resources.

Three pharmaceutical skills:

- GS1BarcodeAndLotVerifierSkill.
- ColdChainThermalDriftSkill.
- ZKBatchCustodyProverSkill.

## 8. Validation

68 pharmaceutical unit tests passed
at the Step 13 checkpoint.

MCP integration tests passed.

Django system checks passed.

No pending model migrations detected.

14 scientific figures generated.

## 9. Limitations

- Evaluation datasets are synthetic.
- Operational clinical validation is not established.
- Shortage forecasts depend on available stock,
  historical demand and replenishment assumptions.
- Temperature persistence cannot anticipate
  new excursions from a currently normal reading.
- The early-warning experiment requires improvement.
- Cryptographic commitments are not complete ZK proofs.
- Real blockchain settlement and cyclic agent
  orchestration are outside this Week 2 implementation.
