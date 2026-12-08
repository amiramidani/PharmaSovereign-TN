# Week 4 — Text-first demonstration

- Default dashboard: text-only Darja V4, local Qwen via Ollama, French business results and optional technical JSON, pastel theme.
- The local speech experiment is retained in source and Docker profile `voice`, but not exposed in the default text console. It was installed and tested technically; reliable Tunisian speech recognition is not established. This is a limitation against the requested voice feature. No audio goes to Groq.
- The default deployment does not start Whisper. Model downloads and voice container are optional.
- Forecast optimization from W4.7 remains unchanged: causal 13-feature calculation, bounded MCP/LLM waits. No response-time claim without measured API timings.
- Existing JWT, RBAC, audit trail, human approval and blockchain restrictions are preserved.
