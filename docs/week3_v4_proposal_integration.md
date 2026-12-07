# V4 routing and proposal binding

Read-only local threshold (.60, .20) chosen on synthetic validation, not a production guarantee. The transfer classifier threshold and Qwen/entity guards are unchanged. Conflicting LLM entities still require clarification. The V4 router remains opt-in.

The existing anchor request API requires approved, matching proposal evidence if a proposal is present. Legacy binding without a proposal is retained for compatibility. The gate still rejects unverified provenance, authenticity, thermal evidence and quantity. The isolated integration test creates a synthetic custody record in test DB and demonstrates proposal-to-anchor-to-ERC1155, with Qwen mocked, real trained V4, real JWT/REST and real Anvil. No physical delivery, live production transfer or ZK proof is established. A trusted provenance registry and prospective transfer model remain necessary for a production workflow.
