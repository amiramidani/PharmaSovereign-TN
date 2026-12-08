#!/usr/bin/env bash
# Fresh academic installation only. Never run against your active demonstration database.
set -euo pipefail
cd "$(dirname "$0")/.."
for command in docker python3 git ollama; do
  command -v "$command" >/dev/null || { echo "Missing prerequisite: $command" >&2; exit 1; }
done
docker compose version >/dev/null
python3 - <<'PY'
from pathlib import Path
import os,platform,secrets
p=Path('.env')
if p.exists():
    assert 'PHARMA_BOOTSTRAP_MANAGED=1' in p.read_text().splitlines(), 'Existing environment: bootstrap is only for a fresh installation'
else:
    vals={k:secrets.token_hex(32) for k in ('DJANGO_SECRET_KEY','POSTGRES_PASSWORD','GRPC_HMAC_SECRET','PHARMA_COMMITMENT_SECRET','PHARMA_DEMO_PASSWORD','PHARMA_N8N_SECRET')}
    vals.update(POSTGRES_HOST='db', REDIS_URL='redis://redis:6379/0', WEB3_RPC_URL='http://anvil-blockchain:8545', OLLAMA_BASE_URL='http://host.docker.internal:11434', OLLAMA_MODEL='qwen2.5:3b',PHARMA_GRPC_AGENT_USERNAME='demo_agent',PHARMA_DARJA_HYBRID='1',PHARMA_DARJA_MODEL='V4',PHARMA_PERSIST_GENERAL_GRAPH='1',PHARMA_N8N_ENABLED='0',PHARMA_N8N_ALERT_PATH='pharma-alert',PHARMA_VOICE_LOCAL_ENABLED='0',PHARMA_VOICE_GROQ_ENABLED='0',GROQ_API_KEY='',PHARMA_BOOTSTRAP_MANAGED='1')
    if platform.system()=='Linux': vals['COMPOSE_FILE']='docker-compose.yml:docker-compose.override.yml:docker-compose.linux.yml'
    lines=[x for x in Path('.env.example').read_text().splitlines() if x.split('=',1)[0] not in vals]
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:f.write('\n'.join(lines+[f'{k}={v}' for k,v in vals.items()])+'\n')
    print('[OK] Private environment created; no passwords printed')
PY
# Ollama must already be running on the host. Linux: allow Docker bridge access only.
ollama list >/dev/null
ollama show qwen2.5:3b >/dev/null 2>&1 || ollama pull qwen2.5:3b
mkdir -p contracts/out contracts/deployments
docker compose config --quiet
docker compose build backend grpc-service dashboard
docker compose pull anvil-blockchain
docker compose up -d db redis anvil-blockchain n8n-boundary
for i in $(seq 1 60); do
  if docker compose exec -T db pg_isready -h 127.0.0.1 >/dev/null 2>&1; then break; fi
  sleep 2
done
docker compose exec -T db pg_isready -h 127.0.0.1
docker compose run --rm --no-deps -T --entrypoint python backend backend/manage.py migrate --noinput
docker compose run --rm --no-deps -T --entrypoint python backend backend/manage.py shell < scripts/seed_demo.py
docker compose run --rm --no-deps -T --entrypoint python backend backend/manage.py shell < scripts/import_inventory.py
# Build script pins OpenZeppelin; works from a Git archive without the original submodule.
bash scripts/build_pharma_contracts.sh
mkdir -p contracts/deployments
docker compose run --rm --no-deps -T --entrypoint python backend - <<'PY'
import requests,time
for _ in range(40):
    try:
        r=requests.post('http://anvil-blockchain:8545',json={'jsonrpc':'2.0','method':'eth_chainId','params':[],'id':1},timeout=3)
        if r.json().get('result')=='0x7a69':break
    except (requests.RequestException,ValueError): pass
    time.sleep(2)
else:raise RuntimeError('Anvil not ready or wrong chain')
r=requests.get('http://host.docker.internal:11434/api/tags',timeout=10);r.raise_for_status()
assert any(m.get('name')=='qwen2.5:3b' for m in r.json()['models']), 'Ollama model unavailable from Docker'
print('[PASS] Anvil and Ollama reachable')
PY
docker compose run --rm --no-deps -T -v "$PWD/contracts/deployments:/app/contracts/deployments:rw" --entrypoint python backend scripts/deploy_pharma_contract.py
docker compose up -d backend grpc-service dashboard
docker compose exec -T backend python backend/manage.py check
# Do not seed telemetry or send outbound alerts automatically on every restart.
docker compose exec -T backend python - <<'PY'
import requests,time,grpc
for _ in range(40):
    try:
        if requests.get('http://127.0.0.1:8000/api/v1/pharmacy-nodes/',timeout=3).status_code in (401,403):break
    except requests.RequestException: pass
    time.sleep(2)
else:raise RuntimeError('Backend not ready')
channel=grpc.insecure_channel('grpc-service:50051')
grpc.channel_ready_future(channel).result(timeout=20);channel.close()
print('[PASS] Backend and gRPC ready')
PY
echo '[OK] Core bootstrap finished. Dashboard: http://localhost:8501/'
echo 'Login demo_admin; password is PHARMA_DEMO_PASSWORD in your private .env.'
echo 'Next: configure n8n local owner and Header Auth credentials as documented; alerts are disabled until configured.'
echo 'Optional synthetic telemetry: docker compose run --rm --no-deps -T -e GRPC_TARGET=grpc-service:50051 backend python simulator/tunisian_simulator.py'
