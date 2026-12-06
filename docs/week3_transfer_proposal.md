# Administrative transfer proposal (Week 3)

POST `/api/v1/transfer-proposals/`: national administrator JWT, JSON `execution_id` (recorded agent execution) and `destination_id` (pharmacy UUID). Creates an administrative proposal in the existing agent trace, not in physical custody history. Repeated identical requests return the existing proposal; conflicting requests are refused.

POST `/api/v1/transfer-proposals/<execution_id>/decision/`: national administrator JWT, JSON `decision` equal to `APPROVE_FOR_REVIEW` or `REJECT`. Approval rechecks the original requester, batch, holder, expiry and destination. This is administrative review only, not authorization to anchor or transfer. Quantity, provenance, authenticity and thermal evidence still need trusted verification. No blockchain submission, receipt or holder change is performed. The isolated ERC-1155 demo is separate. The historical binding and anchor API remain unchanged; this proposal is not yet an input to that workflow.

No database migration. Tests use the existing isolated regression launcher.
