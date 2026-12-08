"""Offline V4 candidate. No DB/RPC; old artifacts are read-only."""
import csv, json, sys, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'backend'),str(ROOT/'scripts')]
import joblib, sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline, FeatureUnion
from sklearn.metrics import accuracy_score, f1_score
from agent.pharma_darja_hybrid import LABELS, REGIONS, normalize, feature_text, negated_transfer
DATA=ROOT/'data/darja'; REPORT=ROOT/'reports/darja'; ART=ROOT/'artifacts/darja'
def read(p):
    with p.open(encoding='utf8',newline='') as f: return list(csv.DictReader(f))
def write(p, rows):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n'); w.writeheader(); w.writerows(rows)
def score(rows,pred):
    y=[r['intent'] for r in rows]; pred=list(pred)
    return dict(n=len(y),accuracy=float(accuracy_score(y,pred)),macro_f1=float(f1_score(y,pred,labels=LABELS,average='macro',zero_division=0)),false_transfer=sum(a!='REQUEST_TRANSFER' and b=='REQUEST_TRANSFER' for a,b in zip(y,pred)),transfer_recall=sum(a==b=='REQUEST_TRANSFER' for a,b in zip(y,pred))/max(1,y.count('REQUEST_TRANSFER')),per_intent={l:{'n':y.count(l),'correct':sum(a==b==l for a,b in zip(y,pred))} for l in LABELS})
def features(rows): return [feature_text(r['text']) for r in rows]
def main():
    old=read(DATA/'corpus.csv'); extra=read(DATA/'extra_train_v3.csv'); challenge=read(DATA/'audit_challenge_v0.csv')
    train=[r for r in old+extra if r['split']=='train']; val=[r for r in old if r['split']=='validation']; test=[r for r in old if r['split']=='test']
    # Preserve all historic splits. Exclude new feature collisions across splits, including old audit.
    seen=set(features(old+extra+challenge)); new={s:[] for s in ('train','validation','test')}; skipped=0
    codes=['00000009000018','00000009000025','00000090000010']; drugs=['insuline','vaccin','amoxicilline','paracetamol','metformine','heparine']
    prefixes={'arabizi':['','bellehi ','3aychek ','taw ','sama7ni ','behi '], 'latin':['','aaychek ','bellehi ','taw ','samaahni ','behi '], 'arabic':['','بالله ','عيشك ','توا ','سامحني ','بربي '], 'mixed':['','stp ','bellehi ','tawa ','3aychek ','svp '], 'french':['','svp ','bonjour, ','merci, ','urgent, ','aujourd’hui, '], 'english':['','please ','kindly ','today, ','urgent: ','hello, ']}
    fam=[]
    for i,line in enumerate((DATA/'families_v4.txt').read_text(encoding='utf8').splitlines()):
        if not line or line.startswith('#'): continue
        label,split,lang,template=line.split('|',3); assert label in LABELS and split in new
        fam.append((i,label,split,lang,template))
    # Hold out whole families first; train cannot consume their normalized features.
    for split in ('test','validation','train'):
        for i,label,s,lang,template in fam:
            if s!=split: continue
            for j in range(6 if split=='train' else 3):
                region=list(REGIONS)[(i*7+j*3)%24]
                if lang=='arabic': region=REGIONS[region].split('|')[-1]
                text=prefixes[lang][j]+template.format(drug=drugs[(i+j)%6],region=region,lot=f'LOT-{4000+i*6+j}',gtin=codes[(i+j)%3],qty=[5,12,25,40,80,125][j],temp=[1,4,9,10,13,16][j])
                key=feature_text(text)
                if key in seen: skipped+=1; continue
                seen.add(key); new[s].append(dict(text=text,intent=label,split=s,language=lang,family=f'V4-{i:03}',source='synthetic_authored_v4',negation=str(negated_transfer(text))))
    for s in new: assert {r['intent'] for r in new[s]}==set(LABELS),s
    assert not set(features(train+new['train'])) & set(features(new['test']+new['validation']))
    # Compare model families on old + new validation only, not old challenge or new test.
    fit=train+new['train']; validation=val+new['validation']; models={}; scores={}
    for name,c,wb in [('lr_char_word',4,False),('lr_char_word_boundary',6,True),('lr_char_word_boundary_reg',1.5,True)]:
        vectors=[('char',TfidfVectorizer(analyzer='char',ngram_range=(2,5),min_df=2,sublinear_tf=True,max_features=35000)),('word',TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True,max_features=18000))]
        if wb: vectors.append(('boundary',TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=2,sublinear_tf=True,max_features=30000)))
        m=Pipeline([('features',FeatureUnion(vectors)),('classifier',LogisticRegression(C=c,max_iter=1200,random_state=42))]); m.fit(features(fit),[r['intent'] for r in fit]); models[name]=m; scores[name]=score(validation,m.predict(features(validation)))
        print('[VALIDATION]',name,round(scores[name]['macro_f1'],4),flush=True)
    winner=max(scores,key=lambda n:(scores[n]['macro_f1'],-scores[n]['false_transfer'])); m=models[winner]
    baseline={}
    for key,filename in [('v1','intent_model.joblib'),('v3','intent_model_v3_candidate.joblib')]:
        b=joblib.load(ART/filename)
        if b['sklearn_version']!=sklearn.__version__: raise RuntimeError('Existing artifact version mismatch')
        baseline[key]=b['model']
    baseline['v4']=m
    sets={'fresh_synthetic_holdout':new['test'],'old_development_test':test,'old_audit_challenge':challenge}
    comparisons={}; details=[]
    for name,rows in sets.items():
        preds={k:v.predict(features(rows)).tolist() for k,v in baseline.items()}; comparisons[name]={k:score(rows,p) for k,p in preds.items()}
        for i,r in enumerate(rows): details.append(dict(benchmark=name,text=r['text'],intent=r['intent'],language=r['language'],**{k:p[i] for k,p in preds.items()}))
    bundle=dict(model=m,threshold=.45,name=winner,sklearn_version=sklearn.__version__,candidate=True)
    report=dict(source='Authored synthetic families; not human-validated or blind. Old benchmarks are development diagnostics.', counts={s:len(rs) for s,rs in new.items()},families={s:len({r['family'] for r in rs}) for s,rs in new.items()},skipped_feature_collisions=skipped,fit_count=len(fit),validation_count=len(validation),selected=winner,sklearn_version=sklearn.__version__,validation_candidates=scores,comparison=comparisons,corpus_sha256=hashlib.sha256((DATA/'families_v4.txt').read_bytes()).hexdigest())
    write(DATA/'corpus_v4_additions.csv',sum(new.values(),[])); write(REPORT/'v4_predictions.csv',details)
    joblib.dump(bundle,ART/'intent_model_v4_candidate.joblib',compress=3)
    (REPORT/'v4_metrics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('validation_candidates','comparison')},indent=2)); print(json.dumps({n:{k:{f:v[f] for f in ('n','accuracy','macro_f1','false_transfer','transfer_recall')} for k,v in ms.items()} for n,ms in comparisons.items()},indent=2))
if __name__=='__main__': main()
