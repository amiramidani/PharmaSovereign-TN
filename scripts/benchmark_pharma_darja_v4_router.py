"""One Qwen call per family at most, reused by both adapters. No database or Web3."""
import csv, json, sys, time, collections, argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from agent.pharma_darja_hybrid import HybridPharmaLLM, _load_model
from agent.pharma_darja_v4 import V4PharmaLLM
from agent.pharma_llm import PharmaLLM
from sklearn.metrics import accuracy_score, f1_score

class Cached:
    def __init__(self, llm): self.llm=llm; self.called=False; self.value=None; self.error=None; self.seconds=0
    def parse(self,text):
        if not self.called:
            self.called=True; start=time.monotonic()
            try: self.value=self.llm.parse(text)
            except Exception as e: self.error=e
            finally: self.seconds=time.monotonic()-start
        if self.error is not None: raise self.error
        return self.value

def evaluate(adapter,text):
    try: return adapter.parse(text)
    except Exception as e: return {'intent':'ERROR','hybrid_route':type(e).__name__,'requires_clarification':True,'action_executed':False}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--per-class',type=int,default=2,choices=[1,2,3,4]); args=p.parse_args()
    with (ROOT/'data/darja/corpus_v4_additions.csv').open(encoding='utf8',newline='') as f: rows=list(csv.DictReader(f))
    seen=set(); count=collections.Counter(); selected=[]
    for r in rows:
        if r['split']!='test' or r['family'] in seen or count[r['intent']]>=args.per_class: continue
        seen.add(r['family']); count[r['intent']]+=1; selected.append(r)
    llm=PharmaLLM(); v3=_load_model('V3'); v4=_load_model('V4'); results=[]
    output=ROOT/'reports/darja'; output.mkdir(exist_ok=True,parents=True)
    for i,r in enumerate(selected,1):
        cache=Cached(llm); text=r['text']
        start=time.monotonic(); b=evaluate(V4PharmaLLM(cache,v4),text); v4_time=time.monotonic()-start; used=cache.called
        a=evaluate(HybridPharmaLLM(cache,v3),text)
        q=cache.value or {'intent':'ERROR'}
        item=dict(family=r['family'],language=r['language'],text=text,expected=r['intent'],qwen=q['intent'],hybrid_v3=a['intent'],hybrid_v4=b['intent'],v3_route=a.get('hybrid_route'),v4_route=b.get('hybrid_route'),v4_clarify=b.get('requires_clarification'),v4_llm_called=used,qwen_seconds=round(cache.seconds,3),v4_seconds=round(v4_time,3),qwen_error=type(cache.error).__name__ if cache.error else None)
        results.append(item); print(f'[{i}/{len(selected)}] {r["intent"]} | Qwen={q["intent"]} | V3={a["intent"]} | V4={b["intent"]} ({b.get("hybrid_route")})',flush=True)
        with (output/'v4_router_predictions.csv').open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(item),lineterminator='\n'); w.writeheader(); w.writerows(results)
        if sum(r['qwen_error'] is not None for r in results)>=3:
            print('[STOP] Three Qwen errors; partial benchmark saved',flush=True); break
    y=[r['expected'] for r in results]; metrics={}
    for name in ['qwen','hybrid_v3','hybrid_v4']:
        pred=[r[name] for r in results]; reads={'CHECK_STOCK','CHECK_SHORTAGE','VERIFY_BATCH','CHECK_COLD_CHAIN'}
        accepted=[(a,b) for a,b in zip(y,pred) if b in reads|{'REQUEST_TRANSFER'}]
        metrics[name]=dict(n=len(y),accuracy=float(accuracy_score(y,pred)),macro_f1=float(f1_score(y,pred,labels=sorted(set(r['intent'] for r in selected)),average='macro',zero_division=0)),false_transfer=sum(a!='REQUEST_TRANSFER' and b=='REQUEST_TRANSFER' for a,b in zip(y,pred)),accepted=len(accepted),accepted_accuracy=(sum(a==b for a,b in accepted)/len(accepted) if accepted else None),read_correct=sum(a==b and a in reads for a,b in zip(y,pred)),read_total=sum(a in reads for a in y),transfer_review_count=sum(b=='REQUEST_TRANSFER' for b in pred))
    report=dict(source='Synthetic test families already consulted for classifier evaluation; no independent human validation. Intent labels are not executable requests. Incomplete requests may correctly require clarification.',completed=len(results)==len(selected),selected=len(selected),metrics=metrics,v4_llm_calls=sum(r['v4_llm_called'] for r in results),qwen_errors=sum(r['qwen_error'] is not None for r in results),v4_routes=dict(collections.Counter(r['v4_route'] for r in results)))
    (output/'v4_router_metrics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8'); print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
if __name__=='__main__': main()
