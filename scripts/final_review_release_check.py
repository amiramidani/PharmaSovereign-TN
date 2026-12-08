#!/usr/bin/env python3
"""Recheck live acceptance, record new evidence and explicitly stage only review files."""
import json, re, subprocess, hashlib
from pathlib import Path

def run(*args,**kw):return subprocess.run(args,check=True,**kw)
def out(*args):return subprocess.check_output(args,text=True).strip()
assert out('git','branch','--show-current')=='release-final-review'
assert Path('reports/final_review_boundary.json').is_file(),'Run and validate the n8n boundary first'
b=json.loads(Path('reports/final_review_boundary.json').read_text())
assert all(b.get(k) is True for k in ['passed','inbound_jwt','scheduled_path_tested','outbound_inbox','test_email','deduplicated','no_new_custody_or_receipt'])
assert b['external_email_sent'] is False
with open('scripts/final_acceptance_runtime.py') as f:
    r=run('docker','compose','exec','-T','backend','python','backend/manage.py','shell',stdin=f,text=True,stdout=subprocess.PIPE)
print(r.stdout,flush=True)
items=[json.loads(x.split('=',1)[1]) for x in r.stdout.splitlines() if x.startswith('ACCEPTANCE_JSON=')]
assert len(items)==1
v=items[0];assert v['total']==len(v['checks'])==26 and v['passed']==sum(x['passed'] for x in v['checks'])==26
# Do not overwrite evidence or claim a full new installation test.
Path('reports/final_review_acceptance_runtime.json').write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
run('docker','compose','exec','-T','backend','python','backend/manage.py','check')
run('docker','compose','config','--quiet')
run('git','diff','--check');run('git','diff','--cached','--check')
assert not out('git','ls-files','--','.env','docker-compose.local-storage.yml')
for p in ['.env','docker-compose.local-storage.yml']:run('git','check-ignore','-q',p)
legacy=['agent/langgraph_agent.py','agent/skills/tunisovereign_skills.py','mcp_server/tunisovereign_mcp.py','contracts/TuniSovereignLedger.sol','contracts/web3_zk_client.py','workflows/tunisovereign_n8n_boundary_workflow.json']
allowed=set('''.env.example .dockerignore README.md docker-compose.yml docker-compose.override.yml docker-compose.linux.yml backend/tunisovereign_core/pharma_webhooks.py docs/final/02_Matrice_conformite.csv docs/final/07_FINAL_ACCEPTANCE.md docs/final/08_INSTALLATION_FINALE.md docs/final/09_FINAL_REVIEW_CORRECTIONS.md docs/uml/README.md scripts/bootstrap.sh scripts/setup_boundary_demo.py scripts/export_final_uml.py scripts/final_review_release_check.py workflows/pharma_alerts_mail.json workflows/pharma_darja_inbound.json workflows/pharma_scheduled_darja.json reports/final_review_boundary.json reports/final_review_acceptance_runtime.json legacy/README.md'''.split())|set(legacy)|{'legacy/'+x for x in legacy}
images=['01_class_diagram','02_class_relations','03_sequence_1','04_sequence_2','05_sequence_3']
for name in images:
    for ext in ('png','svg'):
        p=f'docs/uml/final/{name}.{ext}';assert Path(p).is_file() and Path(p).stat().st_size>1000,p;allowed.add(p)
allowed.add('docs/uml/final/01_class_diagram.dot')
def files(*args):return set(filter(None,subprocess.check_output(['git',*args]).decode().split('\0')))
changed=files('diff','--name-only','--no-renames','-z','HEAD')|files('ls-files','--others','--exclude-standard','-z')
assert changed<=allowed,'Unexpected changes: '+str(sorted(changed-allowed))
# Check only the selected files and avoid staging local secrets or database backups.
for name in changed:
    p=Path(name)
    if p.exists():assert p.is_file() and not p.is_symlink(),name
stage=sorted(n for n in changed if Path(n).is_file())
run('git','add','--',*stage)
run('git','diff','--cached','--check')
assert not out('git','diff','--name-only'),'Unstaged tracked changes'
assert not files('ls-files','--others','--exclude-standard','-z'),'Unexpected untracked files'
run('git','diff','--cached','--stat')
run('docker','compose','ps')
print('[READY] 26/26 acceptance, additional n8n local email and inbound checks, final UML exports, reviewed staging. No commit or push.')
