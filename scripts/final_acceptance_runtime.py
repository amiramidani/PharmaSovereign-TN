"""Run inside Django shell, using the existing local demonstration environment."""
import os, time, json, socket
from pathlib import Path
from django.db import connection
from rest_framework_simplejwt.tokens import AccessToken
from tunisovereign_core.models import StakeholderUser, MedicineBatch, CustodyTransfer, OnChainZKReceipt, PharmaNotification, AgentLoopExecution
import requests
import grpc

assert connection.settings_dict['NAME']=='tunisovereign_db'
assert os.environ.get('PHARMA_DARJA_MODEL')=='V4'
assert os.environ.get('PHARMA_DARJA_HYBRID')=='1'
assert os.environ.get('PHARMA_PERSIST_GENERAL_GRAPH')=='1'
assert os.environ.get('PHARMA_VOICE_LOCAL_ENABLED')=='0'
user=StakeholderUser.objects.get(username='demo_admin',role='NATIONAL_ADMIN',is_active=True)
s=requests.Session();s.trust_env=False
s.headers['Authorization']='Bearer '+str(AccessToken.for_user(user))
base='http://127.0.0.1:8000'
results=[]
def record(label,ok,**meta):
    entry={'check':label,'passed':bool(ok),**meta};results.append(entry)
    print('[PASS]' if ok else '[REVIEW]',json.dumps(entry,ensure_ascii=False),flush=True)
for _ in range(35):
    try:
        if requests.get(base+'/api/v1/notifications/',timeout=2).status_code in (401,403): break
    except requests.RequestException: pass
    time.sleep(2)
else: raise RuntimeError('Backend not ready')
# Existing receipts and custody should not change during read-only acceptance.
before=(CustodyTransfer.objects.count(),OnChainZKReceipt.objects.count())
for p in ['pharmacy-nodes','batches','readings','anomalies','notifications','my-agent-traces','zk-receipts']:
    try:
        r=s.get(base+'/api/v1/'+p+'/',timeout=20)
        record('REST '+p,r.status_code==200,http=r.status_code)
    except requests.RequestException as e: record('REST '+p,False,error=type(e).__name__)
try:
    r=s.post(base+'/graphql/',json={'query':'query { pharmacyNodes { name governorate batches { lotNumber } } }'},timeout=20)
    record('GraphQL',r.status_code==200 and bool(r.json().get('data')) and not r.json().get('errors'),http=r.status_code)
except (requests.RequestException,ValueError) as e: record('GraphQL',False,error=type(e).__name__)
try:
    with grpc.insecure_channel('grpc-service:50051') as ch: grpc.channel_ready_future(ch).result(timeout=10)
    record('gRPC channel',True)
except Exception as e: record('gRPC channel',False,error=type(e).__name__)
try:
    r=requests.get('http://host.docker.internal:11434/api/tags',timeout=10)
    record('Ollama Qwen',r.status_code==200 and any(m.get('name')=='qwen2.5:3b' for m in r.json().get('models',[])))
except (requests.RequestException,ValueError) as e: record('Ollama Qwen',False,error=type(e).__name__)
try:
    r=requests.get(base+'/api/v1/stream/',timeout=8);record('SSE anonymous denied',r.status_code in (401,403),http=r.status_code)
    with s.get(base+'/api/v1/stream/',stream=True,timeout=(5,10)) as r:
        it=r.iter_lines(chunk_size=1)
        first=next(it,b'');record('SSE authenticated ready',r.status_code==200 and first==b'event: ready',http=r.status_code)
except requests.RequestException as e: record('SSE',False,error=type(e).__name__)
receipt=OnChainZKReceipt.objects.filter(public_inputs_json__schema='pharma-synthetic-consultation-v1').order_by('-pk').first()
if receipt:
    try:
        r=s.get(base+f'/api/v1/zk-receipts/{receipt.pk}/verify/',timeout=20)
        record('Anvil certificate',r.status_code==200 and r.json().get('verified') is True,http=r.status_code,receipt=receipt.pk)
    except (requests.RequestException,ValueError) as e: record('Anvil certificate',False,error=type(e).__name__)
else: record('Anvil certificate',False,error='No eligible receipt')
record('Persisted n8n notifications',PharmaNotification.objects.exists(),count=PharmaNotification.objects.count())
lot=MedicineBatch.objects.filter(lot_number='LOT-001').order_by('pk').first()
assert lot is not None
suffix=f'{lot.lot_number} GTIN {lot.gtin}'
print('[DEMO LOT]',suffix,flush=True)
tests=[('Darja shortage','Fama na9s fel dwa fi Tunis?',True,'CHECK_SHORTAGE','CONTEXT_READY'),('French shortage','Pénuries de médicaments à Tunis',True,'CHECK_SHORTAGE','CONTEXT_READY'),('English shortage','Medicine shortages in Tunis',True,'CHECK_SHORTAGE','CONTEXT_READY'),('Darja stock','Thabetli stock GTIN 00000009000018 fi Sfax',True,'CHECK_STOCK','CONTEXT_READY'),('French stock','Vérifie le stock GTIN 00000009000018 à Sfax',True,'CHECK_STOCK','CONTEXT_READY'),('English stock','Check stock GTIN 00000009000018 in Sfax',True,'CHECK_STOCK','CONTEXT_READY'),('Verify lot','Verify batch '+suffix,False,'VERIFY_BATCH','CONTEXT_READY'),('Cold chain','Température du lot '+suffix,False,'CHECK_COLD_CHAIN','CONTEXT_READY'),('Ambiguous','Choufli stock w temperature',False,'AMBIGUOUS','CLARIFICATION_REQUIRED'),('Negated transfer','Ma tna9elch el dwa',False,'UNKNOWN','CLARIFICATION_REQUIRED')]
for name,question,synthetic,intent,status in tests:
    print('===== '+name+' =====',flush=True)
    path='/api/v1/pharma-agent/' if synthetic else '/api/v1/darja-intent/'
    payload={'text':question}
    if synthetic: payload.update(synthetic=True,as_of='2025-12-30',enable_rebalancing=False)
    start=time.monotonic()
    try:
        r=s.post(base+path,json=payload,timeout=(5,150))
        d=r.json();p=d.get('parsed_intent') or {};elapsed=round(time.monotonic()-start,2)
        good=r.status_code==201 and p.get('intent')==intent and d.get('status')==status and d.get('action_executed') is False and d.get('checkpoint_persisted') is True
        record(name,good,http=r.status_code,seconds=elapsed,intent=p.get('intent'),status=d.get('status'),route=p.get('hybrid_route'),checkpoint=d.get('checkpoint_persisted'),findings=len((d.get('analysis') or {}).get('findings') or []),recommendation=d.get('recommendation') or d.get('detail'))
    except (requests.RequestException,ValueError,TypeError) as e: record(name,False,error=type(e).__name__,seconds=round(time.monotonic()-start,2))
# Explicit simulation plan: may legitimately be empty if donor coverage insufficient.
start=time.monotonic()
try:
    r=s.post(base+'/api/v1/pharma-agent/',json={'text':'Fama na9s fel dwa fi Tunis?','synthetic':True,'as_of':'2025-12-30','enable_rebalancing':True},timeout=(5,180))
    d=r.json();plan=d.get('rebalancing') or {}
    record('Synthetic rebalancing proposal',r.status_code==201 and d.get('action_executed') is False and bool(plan) and plan.get('execution_allowed') is False and plan.get('synthetic') is True,http=r.status_code,seconds=round(time.monotonic()-start,2),status=d.get('status'),proposed_quantity=plan.get('proposed_quantity'),plan_present=bool(plan))
except (requests.RequestException,ValueError,TypeError) as e: record('Synthetic rebalancing proposal',False,error=type(e).__name__,seconds=round(time.monotonic()-start,2))
record('No new custody transfer or receipt',before==(CustodyTransfer.objects.count(),OnChainZKReceipt.objects.count()))
print('===== FINAL ACCEPTANCE SUMMARY =====',flush=True)
print('Passed:',sum(r['passed'] for r in results),'/',len(results),flush=True)
print('Review:',[r['check'] for r in results if not r['passed']],flush=True)
# stdout marker can be captured by host; /app/reports is read-only.
print('ACCEPTANCE_JSON='+json.dumps({'checks':results,'passed':sum(r['passed'] for r in results),'total':len(results),'voice':'disabled_experimental','full_zk':False,'fresh_install_verified':False},ensure_ascii=False),flush=True)
