"""Experimental supervised intent recognition with independent entity guards.
Only trusted local training artifacts may be loaded. Never executes transfers.
"""
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

REGIONS = {
    'Tunis': 'tunis|tounes|tounis|تونس', 'Ariana': 'ariana|aryana|أريانة|اريانة',
    'Ben Arous': 'ben arous|benarous|بن عروس', 'Manouba': 'manouba|mannouba|منوبة|منوبه',
    'Nabeul': 'nabeul|nabel|نابل', 'Zaghouan': 'zaghouan|zagwen|زغوان',
    'Bizerte': 'bizerte|benzart|بنزرت', 'Beja': 'beja|bèja|béja|باجة|باجه',
    'Jendouba': 'jendouba|jandouba|جندوبة', 'Le Kef': 'le kef|el kef|kef|الكاف',
    'Siliana': 'siliana|سليانة', 'Sousse': 'sousse|soussa|سوسة',
    'Monastir': 'monastir|mestir|mounastir|المنستير|منستير', 'Mahdia': 'mahdia|المهدية|مهدية',
    'Sfax': 'sfax|sfe9s|صفاقس', 'Kairouan': 'kairouan|9ayrawen|القيروان|قيروان',
    'Kasserine': 'kasserine|9asrin|القصرين|قصرين', 'Sidi Bouzid': 'sidi bouzid|sidibouzid|سيدي بوزيد',
    'Gabes': 'gabes|gabès|gabis|قابس', 'Medenine': 'medenine|médenine|مدنين',
    'Tataouine': 'tataouine|tatouine|تطاوين', 'Gafsa': 'gafsa|9afsa|قفصة',
    'Tozeur': 'tozeur|touzer|توزر', 'Kebili': 'kebili|kébili|9bili|قبلي',
}
LABELS = ('AMBIGUOUS','CHECK_COLD_CHAIN','CHECK_SHORTAGE','CHECK_STOCK','REQUEST_TRANSFER','UNKNOWN','VERIFY_BATCH')
READ = set(LABELS) - {'AMBIGUOUS','UNKNOWN','REQUEST_TRANSFER'}
ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'artifacts' / 'darja' / 'intent_model.joblib'


def normalize(text):
    text = text.replace('−', '-').replace('–', '-')
    text = ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', text.replace('ـ','')).strip()


def regions_in(text):
    n = normalize(text)
    hits = []
    for name, aliases in REGIONS.items():
        for alias in aliases.split('|'):
            m = re.search(r'(?<!\w)' + re.escape(normalize(alias)) + r'(?!\w)', n)
            if m:
                hits.append((m.start(),name)); break
    return [name for _, name in sorted(hits)]


def feature_text(text):
    n = normalize(text)
    for aliases in REGIONS.values():
        for alias in sorted(aliases.split('|'), key=len, reverse=True):
            n = re.sub(r'(?<!\w)' + re.escape(normalize(alias)) + r'(?!\w)', ' regiontoken ', n)
    n = re.sub(r'(?<!\d)\d{14}(?!\d)', ' gtintoken ', n)
    n = re.sub(r'(?<!\w)lot-[a-z0-9-]+', ' lottoken ', n)
    n = re.sub(r'(?<!\w)\d+(?:[.,]\d+)?(?!\w)', ' numbertoken ', n)
    return n


def negated_transfer(text):
    n = normalize(text)
    transfer = r'(?:transf\w*|redistrib\w*|shipment|send|move|na9\w*|n9\w*|n7aw\w*|t7aw\w*|tab3\w*|ab3\w*|baath\w*|ba3\w*|نقل|تحويل|حول\w*|ابعث\w*|تبعت\w*|تبعث\w*|نود\w*|نحرك\w*|وزع\w*)'
    negative = r'(?:\b(?:pas|non|sans|jamais|not|never|no|stop|cancel\w*|annul\w*|refus\w*|manich|mani\w*|mat\w*ch|ma\s+\w+ch|ma\s+n\w+|ما|مانيش|مانحبش|لا|الغ\w*|الغي|مرفوض)\b)'
    # Conservative: any negation or cancellation with transfer vocabulary blocks a transfer.
    return bool(re.search(transfer,n) and (re.search(negative,n) or re.search(r'(?:ما\s*\w+ش|\bma\s*\w+ch\b|\bmat\w*ch\b)',n)))


def entities(text):
    n = normalize(text)
    codes = list(dict.fromkeys(re.findall(r'(?<![0-9])[0-9]{14}(?![0-9])', n)))
    def valid(c):
        return (-sum(int(d)*(3 if i%2==0 else 1) for i,d in enumerate(reversed(c[:-1]))))%10 == int(c[-1])
    lots = list(dict.fromkeys(x.upper() for x in re.findall(r'(?<![a-z0-9-])lot-[a-z0-9]+(?:-[a-z0-9]+)*(?![a-z0-9-])', n)))
    numbers = re.findall(r'(?<![\w.,])(-?\d{1,8})\s*(?:unites?|units?|boites?|3alba|3elba|علب|علبة|وحدات|وحدة)(?!\w)',n)
    qty = int(numbers[0]) if len(numbers)==1 else None
    bad = len(codes)>1 or any(not valid(c) for c in codes) or len(lots)>1 or len(numbers)>1 or (qty is not None and qty<=0)
    return {'gtin':codes[0] if len(codes)==1 and valid(codes[0]) else None, 'lot_number':lots[0] if len(lots)==1 else None, 'quantity':qty if qty is not None and qty>0 else None, 'governorates':regions_in(text), 'invalid':bad}


def load_model():
    """Select a trusted local artifact; no arbitrary path or network download."""
    version = os.getenv('PHARMA_DARJA_MODEL', 'V1').strip().upper()
    if version not in {'V1', 'V3', 'V4'}:
        raise ValueError('PHARMA_DARJA_MODEL must be V1, V3 or V4')
    return _load_model(version)


@lru_cache(maxsize=3)
def _load_model(version):
    import joblib
    import sklearn
    path = MODEL if version == 'V1' else MODEL.with_name('intent_model_' + version.lower() + '_candidate.joblib')
    bundle = joblib.load(path)
    if bundle['sklearn_version'] != sklearn.__version__:
        raise RuntimeError('Retrain Darja model using the current scikit-learn environment')
    return bundle


def predict(text, bundle=None):
    bundle = bundle if bundle is not None else load_model()
    model = bundle['model']
    probabilities = model.predict_proba([feature_text(text)])[0]
    idx = int(probabilities.argmax())
    return str(model.classes_[idx]), float(probabilities[idx])


class HybridPharmaLLM:
    def __init__(self, llm=None, bundle=None):
        if llm is None:
            from agent.pharma_llm import PharmaLLM
            llm = PharmaLLM()
        self.llm = llm
        self.bundle = bundle if bundle is not None else load_model()

    def parse(self, text):
        if not isinstance(text,str) or not text.strip() or len(text)>2000:
            raise ValueError('Invalid request text')
        label, confidence = predict(text, self.bundle)
        e = entities(text)
        q = self.llm.parse(text)  # fail closed on outage; no action executed
        intent = q['intent']
        threshold = self.bundle['threshold']
        # Agreement required; never elevate an uncertain or denied transfer.
        blocked = (confidence < threshold or label != intent or e['invalid'] or
                   q.get('requires_clarification',True) or negated_transfer(text))
        aliases = {normalize(a):name for name, variants in REGIONS.items() for a in [name,*variants.split('|')]}
        q_regions = [aliases.get(normalize(x)) for x in q.get('governorates',[])]
        if None in q_regions or set(q_regions) != set(e['governorates']):
            blocked = True
        # Never accept hallucinated or contradictory values. Unknown lot formats require clarification.
        if q.get('gtin') != e['gtin'] and q.get('gtin') is not None:
            blocked = True
        if q.get('lot_number') is not None and q['lot_number'].upper()!=e['lot_number']:
            blocked = True
        if q.get('quantity') is not None and q['quantity']!=e['quantity']:
            blocked = True
        if intent in ('VERIFY_BATCH','CHECK_COLD_CHAIN') and not (e['gtin'] or e['lot_number']):
            blocked = True
        if intent == 'REQUEST_TRANSFER' and (not e['gtin'] or not e['lot_number'] or not e['quantity'] or len(e['governorates'])!=1 or confidence < max(.75,threshold)):
            blocked = True
        if intent not in READ | {'REQUEST_TRANSFER'}:
            blocked = True
        # V2: selective read-only fallback. The transfer path above is unchanged.
        # The classifier threshold was selected on synthetic validation, not on test.
        read_threshold = max(.55, threshold)
        transfer_cue = bool(re.search(
            r"(?:transf|redistrib|ship|send|move|na9el|na9l|n9al|n7aw|t7aw|ab3|tab3|ba3|baath|نقل|تحويل|حول|ابعث|تبعث|نود|وزع)",
            normalize(text)))
        fallback = (
            blocked and label in READ and intent in {label, 'UNKNOWN'}
            and confidence >= read_threshold and not e['invalid']
            and not negated_transfer(text) and not transfer_cue
            and (not q_regions or (None not in q_regions and set(q_regions)==set(e['governorates'])))
            and all(q.get(key) is None or q[key] == e[key] for key in ('gtin','quantity'))
            and (q.get('lot_number') is None or q['lot_number'].upper()==e['lot_number'])
            and (label not in ('VERIFY_BATCH','CHECK_COLD_CHAIN') or bool(e['gtin'] or e['lot_number']))
        )
        if fallback:
            intent = label
            blocked = False
        return {**{k:v for k,v in e.items() if k!='invalid'},
                'intent': ('UNKNOWN' if label==intent=='UNKNOWN' else 'AMBIGUOUS') if blocked else intent,
                'requires_clarification': bool(blocked), 'requires_human_review': intent=='REQUEST_TRANSFER' or label=='REQUEST_TRANSFER',
                'provider':'hybrid_supervised_ollama', 'model':q.get('model'),
                'classifier_intent':label,'classifier_confidence':confidence,'llm_intent':q['intent'],
                'hybrid_route':'READ_FALLBACK' if fallback else ('CLARIFY' if blocked else 'AGREEMENT'),
                'action_executed':False}
