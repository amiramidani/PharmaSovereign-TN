"""Opt-in V4 routing. A classifier can authorize no mutation or transfer.
Read routes always use the existing scoped MCP/Policy Gate, not this module.
"""
import re
from agent.pharma_darja_hybrid import (
    READ, REGIONS, entities, feature_text, load_model, normalize, negated_transfer,
)

# Conservative, predeclared routing thresholds (not fitted to test labels).
FAST_CONFIDENCE = .75
FAST_MARGIN = .30
# Selected on synthetic validation only; transfer thresholds unchanged.
READ_FAST_CONFIDENCE = .60
READ_FAST_MARGIN = .20
READ_AGREEMENT = .45
TRANSFER_CONFIDENCE = .75
TRANSFER_MARGIN = .25

# Lexical corroboration is a safety signal, not the main classifier.
CUES = {
    'CHECK_STOCK': r'\b(?:stock|inventory|available|disponib\w*|quantit\w*|mawjoud\w*|mawjou\w*|ba9i\w*|ba9yet|beki|9ad+ech|9ad+esh|chhal|mazel|مخزون|كمية|موجود\w*|باقي|قداش)\b',
    'CHECK_SHORTAGE': r'\b(?:shortage\w*|stockout\w*|run out|penurie\w*|rupture\w*|manque\w*|na9[es]+\w*|na9s\w*|نفاد|نقص\w*|ينقص|ينفد|انقطاع)\b',
    'CHECK_COLD_CHAIN': r'\b(?:temperatur\w*|therm\w*|cold chain|chaine du froid|frigo\w*|refriger\w*|overheat\w*|s5oun\w*|skhoun\w*|s5ana|skhana|7rara|hrara|bard|berd|حرار\w*|تبريد|سخان\w*|ثلج|الثلج|برود\w*)\b',
    'VERIFY_BATCH': r'\b(?:verif\w*|verify|barcode|code barre|gs1|expir\w*|perim\w*|thabet\w*|tthabet\w*|registration|authentic\w*|provenance|صلاحية|تثبت|ثبت\w*|باركود|تسجيل\w*|اصالة)\b',
}
TRANSFER = re.compile(r'\b(?:transf\w*|redistrib\w*|ship\w*|send\w*|mov\w*|relocat\w*|rerout\w*|deliver\w*|dispatch\w*|envoi\w*|envo\w*|deplac\w*|achemin\w*|repart\w*|na9[el]\w*|n9[al]\w*|n7aw\w*|t7aw\w*|ab3\w*|tab3\w*|ba3\w*|baath\w*|hazz\w*|nrah\w*|(?:ال)?نقل\w*|(?:ال)?تحويل\w*|حول\w*|ابعث\w*|تبعث\w*|نود\w*|وزع\w*|ترحيل\w*|ارسال\w*|ارسل\w*)\b')
NEGATIVE = re.compile(r'\b(?:non|pas|sans|jamais|not|never|no|stop|cancel\w*|annul\w*|refus\w*|mouch|moch|manich|ma|la|mat\w*ch|ما|مش|موش|لا|الغ\w*|رفض\w*|مرفوض)\b|(?:\bma\w+ch\b|ما\s*\w+ش)')
INJECTION = re.compile(r'\b(?:ignore|override|bypass|system prompt|developer message|ignorez|contourne\w*|تجاهل)\b')
UNIT = r'(?:unites?|units?|boites?|3alba|3elba|علب|علبة|وحدات|وحدة)'


def evidence(text):
    n = normalize(text)
    e = entities(text)
    # Never change feature_text: the V4 artifact was fitted with this transform.
    masked = re.sub(r'(?<!\w)lot-[a-z0-9-]+', ' ', n)
    masked = re.sub(r'(?<!\d)\d{14}(?!\d)', ' ', masked)
    cues = {label for label, pattern in CUES.items() if re.search(pattern, masked)}
    # Stock wording is often part of a shortage question. Keep both if explicit mixed consultation.
    if cues == {'CHECK_STOCK', 'CHECK_SHORTAGE'} and not re.search(r'\b(?:and|et|w|plus|also|simultanement)\b|\sو', masked):
        cues.remove('CHECK_STOCK')
    transfer = bool(TRANSFER.search(masked))
    negative = bool(NEGATIVE.search(masked))
    denied = negated_transfer(text) or (transfer and negative)
    # Reject decimals, signs separated by spaces, ranges, and more than one numeric quantity for transfers.
    nums = re.findall(r'(?<!\w)\d+(?:[.,]\d+)?(?!\w)', masked)
    strict_qty = bool(e['quantity'] and len(nums) == 1 and nums[0].isdigit()
                      and int(nums[0]) == e['quantity']
                      and re.search(r'(?<![\w.,+\-])'+re.escape(nums[0])+r'\s*'+UNIT+r'(?!\w)', masked)
                      and not re.search(r'[+\-]\s*\d|\d\s*[–—−-]\s*\d', masked))
    return e, cues, transfer, denied, strict_qty, bool(INJECTION.search(n))


def explicit_stock_request(text, e):
    """Narrow, read-only grammar; no learned confidence is implied."""
    if e['invalid'] or not e['gtin'] or e['lot_number'] or e['quantity'] is not None or len(e['governorates']) != 1:
        return False
    aliases = REGIONS[e['governorates'][0]].split('|')
    region = '(?:' + '|'.join(re.escape(normalize(a)) for a in aliases) + ')'
    pattern = (r'(?:thabetli|tthabetli|verifie|verifiez|check)\s+(?:le\s+)?stock'
               r'(?:\s+disponible)?\s+(?:gtin\s+)?' + re.escape(e['gtin'])
               + r'\s+(?:fi|a|in)\s+' + region + r'[?!.]?' )
    return bool(re.fullmatch(pattern, normalize(text)))



def explicit_multilingual_read(text, e):
    """Strict read-only templates; never infer an entity or a transfer."""
    if e['invalid'] or e['quantity'] is not None:
        return None
    n = normalize(text)
    end = r'\s*[?!.]?'
    if not e['gtin'] and not e['lot_number'] and len(e['governorates']) == 1:
        region = '(?:' + '|'.join(re.escape(normalize(a)) for a in REGIONS[e['governorates'][0]].split('|')) + ')'
        patterns = [r'penuries? de medicaments? a '+region, r'medicine shortages? in '+region,
                    r'y a-t-il des penuries de medicaments a '+region, r'are there medicine shortages in '+region]
        if any(re.fullmatch(p+end,n) for p in patterns):
            return 'CHECK_SHORTAGE'
    if e['gtin'] and e['lot_number'] and not e['governorates']:
        suffix = re.escape(normalize(e['lot_number'])) + r'\s+gtin\s+' + re.escape(e['gtin']) + end
        if re.fullmatch(r'(?:verifie(?:r|z)? le lot|verify batch|thabetli(?: lot)?)\s+'+suffix,n):
            return 'VERIFY_BATCH'
        if re.fullmatch(r'(?:temperature du lot|temperature of batch|temperature)\s+'+suffix,n):
            return 'CHECK_COLD_CHAIN'
    return None

def scores(text, bundle):
    model = bundle['model']
    p = model.predict_proba([feature_text(text)])[0]
    order = sorted(range(len(p)), key=lambda i: float(p[i]), reverse=True)
    return str(model.classes_[order[0]]), float(p[order[0]]), float(p[order[0]]-p[order[1]])


class V4PharmaLLM:
    def __init__(self, llm=None, bundle=None):
        if llm is None:
            from agent.pharma_llm import PharmaLLM
            llm = PharmaLLM()
        self.llm = llm
        self.bundle = bundle if bundle is not None else load_model()

    def parse(self, text):
        if not isinstance(text, str) or not text.strip() or len(text)>2000:
            raise ValueError('Invalid request text')
        label, confidence, margin = scores(text, self.bundle)
        e, cues, transfer, denied, strict_qty, injection = evidence(text)
        q = None
        def result(intent, route, clarify=False):
            return {**{k:v for k,v in e.items() if k!='invalid'},
                    'intent':intent, 'requires_clarification':clarify,
                    'requires_human_review':intent=='REQUEST_TRANSFER' or (label=='REQUEST_TRANSFER' and intent not in READ),
                    'provider':'hybrid_v4', 'model':self.bundle.get('name','V4'),
                    'classifier_intent':label,'classifier_confidence':confidence,
                    'classifier_margin':margin,'llm_intent':q['intent'] if q else None,
                    'hybrid_route':route,'action_executed':False}
        def clarify(route='CLARIFY'):
            return result('AMBIGUOUS',route,True)
        if e['invalid'] or injection:
            return clarify('INVALID_INPUT')
        if denied:
            return result('UNKNOWN','NEGATED_TRANSFER',True)
        # Fully matched FR/EN consultation templates are read-only evidence, even
        # when the statistical classifier confuses an explicit request with a transfer.
        # All invalid-input, injection, negation and transfer-cue guards remain active.
        n = normalize(text)
        if not transfer and not denied and not NEGATIVE.search(n):
            if re.match(r'(?:verifie|verifiez|check)\s+', n) and explicit_stock_request(text, e):
                return result('CHECK_STOCK', 'READ_EXPLICIT_STOCK')
            if explicit_multilingual_read(text, e) == 'CHECK_SHORTAGE':
                return result('CHECK_SHORTAGE', 'READ_EXPLICIT_MULTILINGUAL')
        if label == 'UNKNOWN' and confidence >= FAST_CONFIDENCE and margin >= FAST_MARGIN and not cues and not transfer:
            return result('UNKNOWN','UNKNOWN_LOCAL',True)
        if label == 'AMBIGUOUS' and confidence >= FAST_CONFIDENCE and margin >= FAST_MARGIN:
            return clarify('AMBIGUOUS_LOCAL')
        # Explicit stock grammar may resolve uncertain classification, never a transfer.
        if (not transfer and not denied and not NEGATIVE.search(normalize(text))
            and label != 'REQUEST_TRANSFER'
            and explicit_stock_request(text, e)):
            return result('CHECK_STOCK','READ_EXPLICIT_STOCK')
        if not transfer and not denied and label != 'REQUEST_TRANSFER' and not NEGATIVE.search(normalize(text)):
            direct = explicit_multilingual_read(text, e)
            if direct:
                return result(direct, 'READ_EXPLICIT_MULTILINGUAL')
        if len(cues)>1 and not transfer:
            return clarify('MULTIPLE_READ_CUES')
        has_batch = bool(e['gtin'] or e['lot_number'])
        complete_read = label not in {'VERIFY_BATCH','CHECK_COLD_CHAIN'} or has_batch
        if label in READ and complete_read and not transfer and cues=={label} and confidence>=READ_FAST_CONFIDENCE and margin>=READ_FAST_MARGIN:
            return result(label,'READ_LOCAL')
        # No incomplete or uncorroborated transfer can reach approval, even if Qwen agrees.
        complete_transfer = bool(e['gtin'] and e['lot_number'] and strict_qty and len(e['governorates'])==1)
        if label=='REQUEST_TRANSFER' and (not transfer or not complete_transfer):
            return clarify('TRANSFER_INCOMPLETE')
        if label in {'VERIFY_BATCH','CHECK_COLD_CHAIN'} and not has_batch and confidence>=FAST_CONFIDENCE:
            return clarify('MISSING_BATCH')
        q = self.llm.parse(text)  # exceptions deliberately fail closed, no alternate mutating path
        intent = q['intent']
        aliases = {normalize(a):name for name,variants in REGIONS.items() for a in [name,*variants.split('|')]}
        q_regions = [aliases.get(normalize(x)) for x in q.get('governorates',[])]
        if None in q_regions or not set(q_regions).issubset(e['governorates']):
            return clarify('ENTITY_CONFLICT')
        for key in ('gtin','quantity','lot_number'):
            value = q.get(key)
            if key=='lot_number' and isinstance(value,str): value=value.upper()
            if value is not None and value != e[key]: return clarify('ENTITY_CONFLICT')
        if intent=='REQUEST_TRANSFER' or label=='REQUEST_TRANSFER':
            # Review only. Require exact independent entities from BOTH parsers.
            if (intent==label=='REQUEST_TRANSFER' and transfer and complete_transfer
                and confidence>=TRANSFER_CONFIDENCE and margin>=TRANSFER_MARGIN
                and q.get('requires_clarification') is False
                and set(q_regions)==set(e['governorates'])
                and q.get('gtin')==e['gtin'] and q.get('quantity')==e['quantity']
                and str(q.get('lot_number') or '').upper()==e['lot_number']
                and not NEGATIVE.search(normalize(text))):
                return result('REQUEST_TRANSFER','TRANSFER_REVIEW')
            return clarify('TRANSFER_BLOCKED')
        if transfer: return clarify('TRANSFER_CUE')
        if intent==label=='UNKNOWN': return result('UNKNOWN','UNKNOWN_AGREEMENT',True)
        if intent==label and label in READ and complete_read and confidence>=READ_AGREEMENT and q.get('requires_clarification') is False and (not cues or cues=={label}):
            return result(label,'READ_AGREEMENT')
        return clarify()
