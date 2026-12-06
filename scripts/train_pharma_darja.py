"""Train and evaluate without connecting to Django, PostgreSQL or blockchain."""
import argparse, csv, json, random, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT), str(ROOT/'backend')]
from agent.pharma_darja_hybrid import LABELS, REGIONS, feature_text, normalize, HybridPharmaLLM, predict, negated_transfer
from tunisovereign_core.pharma_darja import DarjaPharmaIntentParserSkill
import joblib, sklearn
from sklearn.pipeline import Pipeline, FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.metrics import accuracy_score, f1_score, classification_report, confusion_matrix

DATA=ROOT/'data'/'darja'; REPORT=ROOT/'reports'/'darja'; MODEL=ROOT/'artifacts'/'darja'

def generate():
    rng=random.Random(42); rows=[]; seen=set()
    drugs=['insuline','vaccin','amoxicilline','paracetamol','metformine','antibiotique','serum','heparine']
    gtins=['00000009000018','00000009000025','00000090000010']
    prefixes={'arabizi':['','svp ','3aychek ','behi ','sama7ni ','ahla ','bellehi ','tawa '], 'latin':['','svp ','aaychek ','behi ','bellehi ','salam ','taw ','samaahni '], 'arabic':['','عيشك ','بالله ','سامحني ','سلام ','توا ','بربي ','لو سمحت '], 'mixed':['','svp ','bellehi ','stp ','3aychek ','bonjour ','behi ','tawa '], 'french':['','svp ','bonjour, ','s’il vous plaît, ','aujourd’hui, ','pourriez-vous, ','merci de ','urgent, '], 'english':['','please ','hello, ','today, ','kindly ','could you ','urgent: ','hey, ']}
    for i,line in enumerate((DATA/'templates.tsv').read_text().splitlines()):
        label,split,language,template=line.split('\t',3)
        # Entire template family assigned to exactly one split, never random row split.
        for j in range(8 if split=='train' else 3):
            region=list(REGIONS)[(i*5+j)%len(REGIONS)]
            if language=='arabic': region=REGIONS[region].split('|')[-1]
            text=prefixes[language][j]+template.format(drug=drugs[(i+j)%len(drugs)],region=region,lot=f'LOT-{100+((i*7+j)%800)}',gtin=gtins[(i+j)%3],qty=[5,12,20,35,50,75,100,200][j],temp=[1,3,5,7,9,11,13,15][j])
            key=normalize(text)
            if key in seen: continue
            seen.add(key)
            rows.append(dict(text=text,intent=label,split=split,language=language,family=f'F{i:03}',source='synthetic_template_v1',negation=negated_transfer(text)))
    rng.shuffle(rows)
    assert {r['intent'] for r in rows}==set(LABELS)
    families={split:{r['family'] for r in rows if r['split']==split} for split in ['train','validation','test']}
    assert not any(a&b for k,a in families.items() for l,b in families.items() if k!=l)
    return rows

def metrics(rows,pred):
    y=[r['intent'] for r in rows]
    return {'n':len(y),'accuracy':accuracy_score(y,pred),'macro_f1':f1_score(y,pred,labels=LABELS,average='macro',zero_division=0),'micro_f1':f1_score(y,pred,average='micro'), 'per_intent':classification_report(y,pred,labels=LABELS,output_dict=True,zero_division=0),'labels':LABELS,'confusion_matrix':confusion_matrix(y,pred,labels=LABELS).tolist(),'false_transfer':sum(a!='REQUEST_TRANSFER' and b=='REQUEST_TRANSFER' for a,b in zip(y,pred)), 'negated_transfer_predictions':sum(bool(r['negation']) and b=='REQUEST_TRANSFER' for r,b in zip(rows,pred)), 'by_language':{lang:{'n':sum(r['language']==lang for r in rows),'accuracy':accuracy_score([a for r,a in zip(rows,y) if r['language']==lang],[b for r,b in zip(rows,pred) if r['language']==lang])} for lang in sorted({r['language'] for r in rows})}}

def pipeline(classifier):
    return Pipeline([('features',FeatureUnion([('char',TfidfVectorizer(analyzer='char',ngram_range=(2,5),min_df=2,sublinear_tf=True,max_features=35000)),('word',TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True,max_features=18000))])),('classifier',classifier)])

def write_csv(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def train():
    rows=generate(); REPORT.mkdir(parents=True,exist_ok=True); MODEL.mkdir(parents=True,exist_ok=True)
    write_csv(DATA/'corpus.csv',rows)
    train,val,test=([r for r in rows if r['split']==s] for s in ['train','validation','test'])
    X=lambda rs:[feature_text(r['text']) for r in rs]
    Y=lambda rs:[r['intent'] for r in rs]
    candidates={'logistic_regression':LogisticRegression(C=4,max_iter=1000,random_state=42),'complement_nb':ComplementNB(alpha=.3)}
    models={}; validation={}
    for name,clf in candidates.items():
        m=pipeline(clf); m.fit(X(train),Y(train)); models[name]=m; validation[name]=metrics(val,m.predict(X(val)))
    winner=max(models,key=lambda k:validation[k]['macro_f1']); m=models[winner]
    # Conservative threshold, not a calibrated clinical probability.
    bundle={'model':m,'threshold':.45,'name':winner,'sklearn_version':sklearn.__version__}
    joblib.dump(bundle,MODEL/'intent_model.joblib',compress=3)
    baseline=[]
    for r in test:
        try: baseline.append(DarjaPharmaIntentParserSkill().execute(r['text'])['intent'])
        except ValueError: baseline.append('UNKNOWN')
    raw=m.predict(X(test)).tolist()
    report={'source':'Synthetic authored templates; no real patient data; no native-speaker validation','split_counts':{s:sum(r['split']==s for r in rows) for s in ['train','validation','test']},'families':len({r['family'] for r in rows}),'chosen_model':winner,'sklearn_version':sklearn.__version__,'threshold':bundle['threshold'],'validation':validation,'test':{'historical_parser':metrics(test,baseline),'supervised':metrics(test,raw)}}
    (REPORT/'training_metrics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    write_csv(REPORT/'test_predictions.csv',[{**r,'historical_parser':a,'supervised':b} for r,a,b in zip(test,baseline,raw)])
    print(json.dumps({'counts':report['split_counts'],'families':report['families'],'model':winner,'test':{k:{x:v[x] for x in ['accuracy','macro_f1','false_transfer']} for k,v in report['test'].items()}},indent=2))

class RecordedLLM:
    def __init__(self, result): self.result=result
    def parse(self,text): return self.result

def benchmark(per_class):
    from agent.pharma_llm import PharmaLLM
    rows=[r for r in generate() if r['split']=='test']
    if per_class:
        rows=[r for label in LABELS for r in [x for x in rows if x['intent']==label][:per_class]]
    bundle=joblib.load(MODEL/'intent_model.joblib'); llm=PharmaLLM(); results=[]
    for i,r in enumerate(rows,1):
        start=time.monotonic(); error=''; q=None
        try: q=llm.parse(r['text']); h=HybridPharmaLLM(RecordedLLM(q),bundle).parse(r['text'])
        except Exception as exc: error=type(exc).__name__; h={'intent':'UNKNOWN','requires_clarification':True}
        try: old=DarjaPharmaIntentParserSkill().execute(r['text'])['intent']
        except ValueError: old='UNKNOWN'
        results.append({**r,'historical_parser':old,'supervised':predict(r['text'],bundle)[0],'qwen':q['intent'] if q else 'UNKNOWN','hybrid':h['intent'],'clarification':h['requires_clarification'],'llm_error':error,'seconds':round(time.monotonic()-start,3)})
        print(f'{i}/{len(rows)} {r["intent"]} -> {results[-1]["hybrid"]} {error}',flush=True)
        write_csv(REPORT/'qwen_hybrid_predictions.csv',results)
    summary={k:metrics(results,[r[k] for r in results]) for k in ['historical_parser','supervised','qwen','hybrid']}
    summary['errors']=sum(bool(r['llm_error']) for r in results); summary['clarification_rate']=sum(r['clarification'] for r in results)/len(results); summary['mean_seconds']=sum(r['seconds'] for r in results)/len(results)
    (REPORT/'qwen_hybrid_metrics.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps({k:{x:v[x] for x in ['n','accuracy','macro_f1','false_transfer']} for k,v in summary.items() if isinstance(v,dict)},indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--benchmark-qwen',action='store_true'); parser.add_argument('--per-class',type=int,default=0); args=parser.parse_args()
    if args.benchmark_qwen: benchmark(args.per_class)
    else: train()
