import csv, sys, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from agent.pharma_darja_v4 import scores, evidence
from agent.pharma_darja_hybrid import _load_model, READ
bundle=_load_model('V4')
rows=[r for f in ('corpus.csv','corpus_v4_additions.csv') for r in csv.DictReader((ROOT/'data/darja'/f).open(encoding='utf8',newline='')) if r['split']=='validation']
result={}
for threshold,margin,name in [(0.75,.30,'old'),(.60,.20,'new')]:
    accepted=[]
    for r in rows:
        e,c,t,d,q,i=evidence(r['text']); l,p,m=scores(r['text'],bundle)
        if l in READ and c=={l} and not(t or d or i or e['invalid']) and (l not in ('VERIFY_BATCH','CHECK_COLD_CHAIN') or e['gtin'] or e['lot_number']) and p>=threshold and m>=margin:
            accepted.append((r['intent'],l))
    result[name]={'validation_n':len(rows),'read_n':sum(r['intent'] in READ for r in rows),'accepted':len(accepted),'correct':sum(a==b for a,b in accepted),'false_accepts':sum(a!=b for a,b in accepted)}
print(json.dumps(result,indent=2))
(ROOT/'reports/darja/v4_local_validation.json').write_text(json.dumps(result,indent=2)+'\n')
