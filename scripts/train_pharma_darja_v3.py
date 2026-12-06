"""Experimental expansion; original train/test artifacts are never overwritten."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'backend'),str(ROOT/'scripts')]
from train_pharma_darja import generate, pipeline, metrics, write_csv, feature_text, normalize, predict, negated_transfer, LABELS, REGIONS
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
import joblib, sklearn


def main():
    old=generate()
    train,val,test=([r for r in old if r['split']==s] for s in ('train','validation','test'))
    protected_features={feature_text(r['text']) for r in val+test}
    seen={normalize(r['text']) for r in old}
    extra=[]
    drugs=['insuline','vaccin','amoxicilline','paracetamol','metformine','antibiotique','serum','heparine']
    codes=['00000009000018','00000009000025','00000090000010']
    for i,line in enumerate((ROOT/'data/darja/extra_train.tsv').read_text().splitlines()):
        label,lang,template=line.split('\t',2)
        assert label in LABELS
        prefixes=['','bellehi ','svp ','tawa '] if lang in ('arabizi','latin','mixed') else ['','بالله ','عيشك ','توا '] if lang=='arabic' else ['','bonjour, ','svp, ','merci, '] if lang=='french' else ['','please ','today, ','kindly ']
        for j in range(4):
            region=list(REGIONS)[(i*3+j)%24]
            if lang=='arabic':region=REGIONS[region].split('|')[-1]
            text=prefixes[j]+template.format(drug=drugs[(i+j)%8],region=region,lot=f'LOT-{2000+i*4+j}',gtin=codes[(i+j)%3],qty=[12,35,70,150][j],temp=[1,5,9,14][j])
            key=normalize(text)
            if key in seen or feature_text(text) in protected_features: continue
            seen.add(key)
            extra.append(dict(text=text,intent=label,split='train',language=lang,family=f'V3-{i:03}',source='synthetic_template_v3',negation=negated_transfer(text)))
    assert extra and {r['intent'] for r in extra}==set(LABELS)
    x=lambda rs:[feature_text(r['text']) for r in rs]
    y=lambda rs:[r['intent'] for r in rs]
    candidates={'logistic_regression':LogisticRegression(C=4,max_iter=1000,random_state=42),'complement_nb':ComplementNB(alpha=.3)}
    scores={}; models={}
    for name,clf in candidates.items():
        m=pipeline(clf); m.fit(x(train+extra),y(train+extra)); models[name]=m; scores[name]=metrics(val,m.predict(x(val)))
    winner=max(scores,key=lambda name:scores[name]['macro_f1'])
    model=models[winner]
    original=joblib.load(ROOT/'artifacts/darja/intent_model.joblib')
    if original['sklearn_version']!=sklearn.__version__:raise RuntimeError('Model version mismatch')
    result={'source':'Synthetic expansion; original holdout already consulted, not independent validation','train_original':len(train),'train_extra':len(extra),'families_extra':len({r['family'] for r in extra}),'validation':len(val),'development_test':len(test),'model':winner,'validation_candidates':scores,'development_comparison':{'v1':metrics(test,[predict(r['text'],original)[0] for r in test]),'v3':metrics(test,model.predict(x(test)))}}
    out=ROOT/'reports/darja';out.mkdir(parents=True,exist_ok=True)
    write_csv(ROOT/'data/darja/extra_train_v3.csv',extra)
    write_csv(out/'v3_development_predictions.csv',[{**r,'v1':predict(r['text'],original)[0],'v3':str(p)} for r,p in zip(test,model.predict(x(test)))])
    (out/'v3_development_metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    joblib.dump({'model':model,'threshold':original['threshold'],'name':winner,'sklearn_version':sklearn.__version__},ROOT/'artifacts/darja/intent_model_v3_candidate.joblib',compress=3)
    print(json.dumps({k:v for k,v in result.items() if k not in ('validation_candidates','development_comparison')},indent=2))
    print(json.dumps({k:{a:b[a] for a in ('accuracy','macro_f1','false_transfer')} for k,b in result['development_comparison'].items()},indent=2))
if __name__=='__main__':main()
