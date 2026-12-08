# Geographic diversion alerts

Authenticated gRPC telemetry claims outside the batch's current or assigned governorate are rejected and recorded as CRITICAL / GEOGRAPHIC_DIVERSION events. A canonical SHA-256 observation fingerprint deduplicates replay. The read-only anomalies REST endpoint exposes the evidence subject to its existing geographic RBAC. No rejected claim is inserted as a cold-chain reading or dispatched to the thermal-only LangGraph path. No stock, custody or blockchain mutation is authorized.

This is a deterministic geographic discrepancy rule alongside the existing IsolationForest / rolling-Z-score thermal detector. It is not a trained diversion classifier and a valid HMAC does not establish physical location or historical custody. The comparison is with registry state at ingestion. The event requires human review.

Migration 0008 adds nullable unique fingerprint and JSON evidence to the existing anomaly table. Existing rows retain their previous meaning. Test with `python backend/manage.py test tunisovereign_core.test_pharma_diversion --keepdb --noinput` in a separate test database before deployment.
