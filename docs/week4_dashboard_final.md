# Dashboard — operational presentation

- Architecture and UML remain in documentation and presentation, not dashboard navigation.
- Historical forecasts are explicitly labelled synthetic/offline and filterable by governorate/date. Live queries remain in Darja V4.
- Live temperature chart, SSE, map, traces, notifications and receipt verification remain available. Offline model quality is condensed.
- To create a local demonstration certificate, first run a successful synthetic read-only shortage query as demo_admin. Run `docker compose exec -T backend python scripts/anchor_synthetic_consultation.py` for read-only preflight; explicitly add `--anchor` to create a certificate on chain 31337. This is not a medicine transfer and not a ZK proof. If deployment validation fails, stop; do not reset or redeploy the chain automatically. Existing isolated-chain receipts are not imported.
- Voice remains optional and not validated for reliable Darja. No external audio processing.
