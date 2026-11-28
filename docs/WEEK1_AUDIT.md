# PharmaSovereign-TN - Week 1 Audit

## Infrastructure improvements
- Added Django and gRPC Docker Compose services.
- Restricted exposed ports to localhost.
- Added .dockerignore to protect local secrets.
- Updated Django allowed hosts.

## Security improvements
- Added Django password validation.
- Added Agent Service permission.
- Implemented role-based REST and GraphQL access.
- Protected batch identity and custody history.
- Added transactional locking for custody transfers.
- Added HMAC-SHA256 telemetry authentication.
- Rejected tampered and invalid telemetry packets.

## Database improvements
- Protected historical records against cascade deletion.
- Disabled automatic blockchain receipt verification.
- Generated and applied Django migrations.

## Validation results
- JWT, REST and GraphQL: 12 checks passed.
- REST security: 7 checks passed.
- HMAC and database integrity: 2 checks passed.
- Custody transfers: 6 checks passed.
- Total: 27 checks passed.
- gRPC simulator: 60 readings accepted and stored.
- Temperature excursions: 10.

## Remaining limitations
- Local development environment only.
- TLS and replay protection remain to be implemented.
- Full concurrency and DataLoader query-count tests remain.
- Synthetic demonstration accounts and data only.
- Week 2 ML, MCP and Agent Skills remain to be implemented.
- Week 3 LangGraph and blockchain remain to be implemented.
