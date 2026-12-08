#!/usr/bin/env python3
"""Configure and test additional n8n workflows, preserving existing published workflow.
Use a temporary local API key (entered privately); no actual external email transmission.
"""
import base64,getpass,json,os,subprocess,tempfile,time,urllib.request,urllib.error,urllib.parse,sys,shutil
from pathlib import Path

def run(*a,**kw): return subprocess.run(a,check=True,**kw)
def out(*a): return subprocess.check_output(a,text=True).strip()
def need(v,msg):
    if not v:raise RuntimeError(msg)

def django(code,capture=False):
    p=run('docker','compose','exec','-T','backend','python','backend/manage.py','shell',input=code,text=True,stdout=subprocess.PIPE if capture else None)
    return p.stdout if capture else None

def api(method,path,data=None):
    request=urllib.request.Request('http://127.0.0.1:5678/api/v1'+path,data=None if data is None else json.dumps(data).encode(),headers={'X-N8N-API-KEY':key,'Content-Type':'application/json','Accept':'application/json'},method=method)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=25) as r:
            body=r.read();return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'n8n API {method} {path}: HTTP {e.code}. Check API scopes/permissions; no secret printed.') from None

run('docker','compose','--profile','mail-demo','up','-d','--no-deps','mailpit')
if '--test-existing' not in sys.argv:
    key=getpass.getpass('Paste temporary LOCAL n8n API key (hidden): ').strip();need(bool(key),'API key missing')
    items=[]; cursor=''
    while True:
        page=api('GET','/workflows?limit=100'+('&cursor='+urllib.parse.quote(cursor,safe='') if cursor else ''))
        items+=page['data'];cursor=page.get('nextCursor')
        if not cursor:break
    originals=[]
    for w in items:
        if not w.get('active'):continue
        if any(n.get('parameters',{}).get('path')=='pharma-alert' and n.get('type')=='n8n-nodes-base.webhook' for n in w.get('nodes',[])):
            originals.append(w)
        elif w.get('name')=='PharmaSovereign alerts':
            detail=api('GET','/workflows/'+str(w['id']))
            if any(n.get('parameters',{}).get('path')=='pharma-alert' for n in detail.get('nodes',[])):originals.append(detail)
    need(len(originals)==1,'Expected one published pharma-alert workflow. Do not overwrite it.')
    original=api('GET','/workflows/'+str(originals[0]['id']))
    trigger=next(n for n in original['nodes'] if n['type']=='n8n-nodes-base.webhook')
    callback=next(n for n in original['nodes'] if n.get('parameters',{}).get('url')=='http://backend:8000/api/v1/internal/notification/')
    for node in (trigger,callback):need(bool(node.get('credentials',{}).get('httpHeaderAuth',{}).get('id')),'Missing existing Header Auth credential')
    for filename in ['pharma_alerts_mail.json','pharma_darja_inbound.json','pharma_scheduled_darja.json']:
        spec=json.loads((Path('workflows')/filename).read_text())
        # Bind the existing credential IDs only, not the private credential value.
        for n in spec['nodes']:
            if n['type']=='n8n-nodes-base.webhook': n['credentials']=trigger['credentials']
            if n.get('parameters',{}).get('url')=='http://backend:8000/api/v1/internal/notification/':n['credentials']=callback['credentials']
        old=[w for w in items if w['name']==spec['name']];need(len(old)<=1,'Duplicate workflow name; inspect in n8n')
        if old:
            w=api('GET','/workflows/'+str(old[0]['id']))
            # Never overwrite an unrelated workflow that happens to have the same name.
            need({(n['name'],n['type']) for n in w['nodes']}=={(n['name'],n['type']) for n in spec['nodes']},'Existing workflow differs; inspect manually')
            if not w.get('active'):api('POST','/workflows/'+str(w['id'])+'/activate',{})
        else:
            if filename=='pharma_scheduled_darja.json':
                # Use a scoped existing pharmacist, never the national administrator. Validate the login locally.
                pw=next((x.split('=',1)[1].strip().strip('"').strip("'") for x in Path('.env').read_text().splitlines() if x.startswith('PHARMA_DEMO_PASSWORD=')), '')
                def valid_login(password):
                    if not password:return False
                    req=urllib.request.Request('http://127.0.0.1:8000/api/auth/login/',data=json.dumps({'username':'demo_pharmacist','password':password}).encode(),headers={'Content-Type':'application/json'},method='POST')
                    try:
                        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=15) as resp:
                            token=json.loads(resp.read())['access']; part=token.split('.')[1]; claims=json.loads(base64.urlsafe_b64decode(part+'='*(-len(part)%4)))
                            return claims.get('role')=='PHARMACIST'
                    except (urllib.error.URLError, ValueError, KeyError):return False
                if not valid_login(pw):pw=getpass.getpass('Password of demo_pharmacist (hidden, not admin): ')
                need(valid_login(pw),'Cannot authenticate the scoped demo pharmacist')
                cred=api('POST','/credentials',{'name':'Pharma scheduled scoped pharmacist','type':'httpCustomAuth','data':{'json':json.dumps({'body':{'username':'demo_pharmacist','password':pw}})}})
                del pw
                need(bool(cred.get('id')),'n8n credential creation failed')
                for n in spec['nodes']:
                    if n['name']=='Obtain scoped pharmacist JWT':n['credentials']={'httpCustomAuth':{'id':cred['id'],'name':'Pharma scheduled scoped pharmacist'}}
            w=api('POST','/workflows',spec)
            api('POST','/workflows/'+str(w['id'])+'/activate',{})
        print('[OK] Published:',spec['name'],flush=True)
    del key
# Verify both newly registered webhook URLs and live inbound RBAC before changing routing.
PRE=r'''
import os,requests,time
from django.db import connection
from tunisovereign_core.models import StakeholderUser,CustodyTransfer,OnChainZKReceipt,AgentLoopExecution
from rest_framework_simplejwt.tokens import AccessToken
assert connection.settings_dict['NAME']=='tunisovereign_db'
secret=os.environ['PHARMA_N8N_SECRET']; assert len(secret)>=32
base='http://n8n-boundary:5678/webhook/'
s=requests.Session();s.trust_env=False
for path in ['pharma-alert-mail','pharma-darja-inbound','pharma-scheduled-test']:
    for _ in range(20):
        r=s.post(base+path,json={},timeout=5,allow_redirects=False)
        if r.status_code in (401,403):break
        time.sleep(2)
    else:raise RuntimeError('Webhook unavailable or missing authentication: '+path)
    print('[PASS] Unauthenticated denied:',path)
user=StakeholderUser.objects.get(username='demo_admin',role='NATIONAL_ADMIN',is_active=True)
headers={'X-Pharma-Webhook-Key':secret,'Authorization':'Bearer '+str(AccessToken.for_user(user))}
before=(CustodyTransfer.objects.count(),OnChainZKReceipt.objects.count())
r=s.post(base+'pharma-darja-inbound',headers=headers,json={'text':'Thabetli LOT-001'},timeout=140,allow_redirects=False)
assert r.status_code in (200,201),r.status_code
v=r.json();v=v[0] if isinstance(v,list) and len(v)==1 else v
assert v['parsed_intent']['intent']=='VERIFY_BATCH' and v['status']=='CONTEXT_READY' and v['action_executed'] is False
assert AgentLoopExecution.objects.filter(pk=v['execution_id'],parsed_intent_json__request_scope__user_id=str(user.pk)).exists()
assert before==(CustodyTransfer.objects.count(),OnChainZKReceipt.objects.count())
# Valid boundary secret but missing Django JWT must not create an execution.
count=AgentLoopExecution.objects.count()
r=s.post(base+'pharma-darja-inbound',headers={'X-Pharma-Webhook-Key':secret},json={'text':'Thabetli LOT-001'},timeout=20,allow_redirects=False)
assert r.status_code>=400 and AgentLoopExecution.objects.count()==count
print('[PASS] n8n -> authenticated Darja API -> real agent; missing JWT denied; no transaction')
pharmacist=StakeholderUser.objects.get(username='demo_pharmacist',role='PHARMACIST',is_active=True)
r=s.post(base+'pharma-scheduled-test',headers={'X-Pharma-Webhook-Key':secret},json={},timeout=140,allow_redirects=False)
assert r.status_code in (200,201),r.status_code
v=r.json();v=v[0] if isinstance(v,list) and len(v)==1 else v
assert v['intent']=='VERIFY_BATCH' and v['status']=='CONTEXT_READY' and v['action_executed'] is False
assert AgentLoopExecution.objects.filter(pk=v['execution_id'],parsed_intent_json__request_scope__user_id=str(pharmacist.pk)).exists()
assert before==(CustodyTransfer.objects.count(),OnChainZKReceipt.objects.count())
print('[PASS] Scheduled workflow downstream path: scoped pharmacist login -> JWT -> Darja lot read; no transaction (manual authenticated trigger, daily timer configured)')
'''
django(PRE)
p=Path('.env');orig=p.read_text();private=Path(tempfile.mkdtemp(prefix='pharma-boundary-private-',dir=Path.home()));private.chmod(0o700);(private/'.env').write_text(orig);(private/'.env').chmod(0o600)
profiles=next((x.split('=',1)[1].strip().strip('\"').strip("'") for x in orig.splitlines() if x.startswith('COMPOSE_PROFILES=')), '')
values={'PHARMA_N8N_ALERT_PATH':'pharma-alert-mail','PHARMA_N8N_ENABLED':'1','COMPOSE_PROFILES':','.join(dict.fromkeys([p for p in profiles.split(',') if p]+['mail-demo']))}
lines=[x for x in orig.splitlines() if x.split('=',1)[0] not in values]
new='\n'.join(lines+[f'{k}={v}' for k,v in values.items()])+'\n'
old_db=out('docker','compose','ps','-q','db')
old_chain=out('docker','compose','ps','-q','anvil-blockchain')
old_n8n=out('docker','compose','ps','-q','n8n-boundary')
TEST=r'''
import os,time,requests,json
from django.db import connection
from tunisovereign_core.models import AnomalyAndForecastEvent,PharmaNotification,CustodyTransfer,OnChainZKReceipt
from tunisovereign_core.pharma_webhooks import emit,URL
assert connection.settings_dict['NAME']=='tunisovereign_db'
assert URL.endswith('/pharma-alert-mail') and os.environ.get('PHARMA_N8N_ENABLED')=='1'
s=requests.Session();s.trust_env=False
for _ in range(30):
    try:
        if s.get('http://127.0.0.1:8000/api/v1/notifications/',timeout=3).status_code in (401,403):break
    except requests.RequestException:pass
    time.sleep(2)
else:raise RuntimeError('Backend not ready')
known=[]
for k in PharmaNotification.objects.values_list('event_key',flat=True):
    if k.startswith('anomaly:') and k.split(':',1)[1].isdigit():known.append(int(k.split(':',1)[1]))
e=AnomalyAndForecastEvent.objects.filter(severity='CRITICAL').exclude(pk__in=known).order_by('-pk').first()
assert e is not None,'No unused critical demo event; do not fabricate an email-delivery claim'
key=f'anomaly:{e.pk}';subject='[DEMO] PharmaSovereign '+key
before=(CustodyTransfer.objects.count(),OnChainZKReceipt.objects.count())
def messages():
    r=s.get('http://mailpit:8025/api/v1/messages',params={'limit':200},timeout=5);r.raise_for_status()
    return [m for m in r.json()['messages'] if m.get('Subject')==subject]
assert not messages(),'Unexpected pre-existing email for event'
emit({'kind':'anomaly','id':e.pk})
for _ in range(30):
    if PharmaNotification.objects.filter(event_key=key).count()==1 and len(messages())==1:break
    time.sleep(1)
else:raise RuntimeError('Expected a new inbox notification and one test email')
mail=messages()[0]; recipients={x.get('Address') or x.get('Email') for x in mail.get('To',[])}
assert {'operator@pharmasovereign.test','auditor@pharmasovereign.test'}<=recipients,recipients
emit({'kind':'anomaly','id':e.pk});time.sleep(4)
assert PharmaNotification.objects.filter(event_key=key).count()==1 and len(messages())==1
assert before==(CustodyTransfer.objects.count(),OnChainZKReceipt.objects.count())
print('[PASS] Django emit -> n8n -> PostgreSQL + Mailpit demo email to operator and auditor')
print('[PASS] Replayed event did not create a second email or notification; no new transaction')
print('BOUNDARY_JSON='+json.dumps({'passed':True,'inbound_jwt':True,'scheduled_path_tested':True,'scheduled_timer_firing_observed':False,'unauthenticated_denied':True,'outbound_inbox':True,'test_email':True,'external_email_sent':False,'deduplicated':True,'no_new_custody_or_receipt':True,'event':e.pk,'scope':'Local Mailpit test mailbox; real SMTP/Telegram delivery requires separate credentials'}))
'''
try:
    # First build with new code, then configure the local route and restart only the two app services.
    run('docker','compose','build','backend','grpc-service')
    p.write_text(new);p.chmod(0o600)
    run('docker','compose','up','-d','--no-deps','--no-build','--force-recreate','backend','grpc-service')
    log=django(TEST,True);print(log,flush=True)
    reports=[json.loads(x.split('=',1)[1]) for x in log.splitlines() if x.startswith('BOUNDARY_JSON=')]
    need(len(reports)==1 and reports[0]['passed'],'No successful boundary result')
    for name,cid in [('db',old_db),('anvil-blockchain',old_chain),('n8n-boundary',old_n8n)]:need(out('docker','compose','ps','-q',name)==cid,name+' container changed')
    Path('reports/final_review_boundary.json').write_text(json.dumps(reports[0],indent=2)+'\n')
    # Reflect only the measured additional local email and inbound tests.
    matrix=Path('docs/final/02_Matrice_conformite.csv')
    s=matrix.read_text(encoding='utf-8-sig').replace('Inbox persistante et déduplication; extension mail et entrée webhook à valider séparément','Inbox et mail de test Mailpit dédupliqués; entrée webhook JWT et parcours planifié validés via déclenchement manuel; pas de livraison externe réelle')
    matrix.write_text(s,encoding='utf-8-sig')
    print('[PASS] Current DB, Anvil and original n8n containers preserved')
except BaseException:
    p.write_text(orig);p.chmod(0o600)
    print('[STOP] Previous .env restored. Restart app services on old alert route; keep original n8n workflow.',flush=True)
    subprocess.run(['docker','compose','up','-d','--no-deps','--no-build','--force-recreate','backend','grpc-service'])
    print('Private backup:',private,flush=True)
    raise
print('[READY] Additional n8n workflow validation complete. Open http://localhost:8025/ for captured emails.')
