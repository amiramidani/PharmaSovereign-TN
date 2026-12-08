"""Evaluate frozen models against the earlier synthetic audit challenge. No training or DB access."""
import csv
import json
import sys
from pathlib import Path
from collections import Counter
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'backend'), str(ROOT / 'scripts')]
import joblib
import sklearn
from agent.pharma_darja_hybrid import normalize, feature_text, predict
from tunisovereign_core.pharma_darja import DarjaPharmaIntentParserSkill
from train_pharma_darja import metrics, write_csv


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def main():
    data = ROOT / 'data/darja'
    rows = read_csv(data / 'audit_challenge_v0.csv')
    training = [r for r in read_csv(data / 'corpus.csv') if r['split'] == 'train']
    training += read_csv(data / 'extra_train_v3.csv')
    texts = {normalize(r['text']) for r in training}
    features = {feature_text(r['text']) for r in training}
    result_rows = []
    overlap = []
    for r in rows:
        if normalize(r['text']) in texts or feature_text(r['text']) in features:
            overlap.append(r['id'])
        else:
            result_rows.append({**r, 'negation': r['negation'] == '1'})
    if not result_rows:
        raise RuntimeError('No non-overlapping challenge examples')
    models = {}
    for name, filename in [('v1','intent_model.joblib'), ('v3','intent_model_v3_candidate.joblib')]:
        bundle = joblib.load(ROOT / 'artifacts/darja' / filename)
        if bundle['sklearn_version'] != sklearn.__version__:
            raise RuntimeError('Incompatible scikit-learn version: retrain locally')
        models[name] = bundle
    parser = DarjaPharmaIntentParserSkill()
    for r in result_rows:
        try:
            r['parser'] = parser.execute(r['text'])['intent']
        except ValueError:
            r['parser'] = 'ERROR'
        for name, bundle in models.items():
            label, confidence = predict(r['text'], bundle)
            r[name] = label
            r[name + '_confidence'] = confidence
    report = {
        'source': 'Existing audit V0 synthetic challenge, not independent human validation or a blind test',
        'total': len(rows), 'excluded_exact_or_feature_overlap': overlap,
        'evaluated': len(result_rows), 'classes': dict(Counter(r['intent'] for r in result_rows)),
        'models': {name: metrics(result_rows, [r[name] for r in result_rows]) for name in ('parser','v1','v3')},
    }
    out = ROOT / 'reports/darja'
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / 'audit_challenge_comparison.csv', result_rows)
    (out / 'audit_challenge_comparison.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='models'}, ensure_ascii=False, indent=2))
    print(json.dumps({k:{m:v[m] for m in ('n','accuracy','macro_f1','false_transfer','negated_transfer_predictions')} for k,v in report['models'].items()}, indent=2))

if __name__ == '__main__':
    main()
