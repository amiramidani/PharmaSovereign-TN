# Week 4 integration

- SSE is JWT-authenticated, scoped by current custody and rechecks authorization during the stream.
- The receipt verifier uses the existing blockchain client and checks the current deployment and database metadata. Historical isolated test receipts cannot be verified on the persistent chain.
- Own agent traces show the saved stage names, not private checkpoint contents.
- The n8n workflow uses header authentication; configure HTTP Header Auth credentials with header `X-Pharma-Webhook-Key` and the local `PHARMA_N8N_SECRET` in both the webhook and HTTP request nodes, then publish/activate the workflow and set `PHARMA_N8N_ENABLED=1` in local `.env`. Do not commit the secret. Inbox delivery is idempotent and administrator-only. Delivery is best effort; the current implementation does not provide durable outbound retry.
- Voice uses multilingual Whisper Small Q5_1 (whisper.cpp) in a private Docker network, no external audio provider. Download the model once with `mkdir -p "$HOME/.cache/pharma-whisper"` and `curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin -o "$HOME/.cache/pharma-whisper/ggml-small-q5_1.bin"`. Set `PHARMA_VOICE_LOCAL_ENABLED=1` in the private `.env`, start `docker compose up -d whisper-local`, and recreate backend/dashboard after building them. Voice accepts mono 16-bit 16 kHz WAV, up to 30 seconds; the user reviews the transcription before sending it to the agent. Darja recognition quality must be evaluated separately. No audio goes to Groq.
- Use isolated custody E2E tests for new synthetic ledger transactions. The old demo anchor script is intentionally disabled.

- Build the native Whisper image with `docker compose build whisper-local` before starting it. The image uses whisper.cpp v1.7.6 and supports native compilation on ARM64 and AMD64.
