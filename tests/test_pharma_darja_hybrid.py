import unittest
from unittest.mock import patch
from agent.pharma_darja_hybrid import HybridPharmaLLM, entities, regions_in, REGIONS, negated_transfer

class FakeLLM:
    def __init__(self, **changes):
        self.data={'intent':'REQUEST_TRANSFER','quantity':20,'gtin':'00000009000018','lot_number':'LOT-001','governorates':['Sfax'],'requires_clarification':False,'model':'test'}
        self.data.update(changes)
    def parse(self,text): return self.data

class TestHybridGuard(unittest.TestCase):
    def parse(self,text, llm=None, predicted='REQUEST_TRANSFER'):
        with patch('agent.pharma_darja_hybrid.predict',return_value=(predicted,.98)):
            return HybridPharmaLLM(llm or FakeLLM(),{'threshold':.45}).parse(text)
    def test_regions(self):
        self.assertEqual(len(REGIONS),24)
        for name, aliases in REGIONS.items():
            for alias in aliases.split('|'):
                self.assertIn(name,regions_in(alias))
    def test_valid_request_only_for_review(self):
        r=self.parse('na9el 20 boites 00000009000018 LOT-001 l Sfax')
        self.assertEqual(r['intent'],'REQUEST_TRANSFER'); self.assertTrue(r['requires_human_review']); self.assertFalse(r['action_executed'])
    def test_negations(self):
        for text in ['ma tna9elch','matab3athch','ما تبعثش','ne transfère pas','do not transfer','annule le transfert']:
            r=self.parse(text+' 20 boites 00000009000018 LOT-001 l Sfax')
            self.assertNotEqual(r['intent'],'REQUEST_TRANSFER',text); self.assertTrue(r['requires_clarification']); self.assertFalse(r['action_executed'])
    def test_hallucinated_quantity(self):
        r=self.parse('na9el 10 boites 00000009000018 LOT-001 l Sfax')
        self.assertTrue(r['requires_clarification']); self.assertNotEqual(r['intent'],'REQUEST_TRANSFER')
    def test_hallucinated_region(self):
        r=self.parse('na9el 20 boites 00000009000018 LOT-001 l Tunis')
        self.assertTrue(r['requires_clarification']); self.assertNotEqual(r['intent'],'REQUEST_TRANSFER')
    def test_disagreement(self):
        r=self.parse('na9el 20 boites 00000009000018 LOT-001 l Sfax',predicted='CHECK_STOCK')
        self.assertTrue(r['requires_clarification'])
    def test_gtin_and_numbers(self):
        self.assertTrue(entities('00000009000019')['invalid'])
        self.assertTrue(entities('00000009000018 00000009000025')['invalid'])
        self.assertTrue(entities('-20 boites')['invalid'])
        self.assertTrue(entities('−20 boites')['invalid'])
        self.assertIsNone(entities('1.5 boites')['quantity'])
        self.assertEqual(entities('٢٠ علبة')['quantity'],20)
    def test_ambiguous_lot(self):
        self.assertTrue(entities('LOT-001 LOT-002')['invalid'])
    def test_unavailable_llm(self):
        llm=FakeLLM()
        with patch.object(llm,'parse',side_effect=TimeoutError):
            with self.assertRaises(TimeoutError): self.parse('na9el',llm)

    def test_read_fallback(self):
        q=FakeLLM(intent='UNKNOWN',gtin=None,lot_number=None,quantity=None,governorates=[],requires_clarification=True)
        r=self.parse('9adech ba9i mel dwa fi Sfax',q,predicted='CHECK_STOCK')
        self.assertEqual(r['intent'],'CHECK_STOCK'); self.assertEqual(r['hybrid_route'],'READ_FALLBACK')
        self.assertFalse(r['action_executed'])
    def test_read_fallback_cannot_override_transfer(self):
        r=self.parse('na9el 20 boites 00000009000018 LOT-001 l Sfax',predicted='CHECK_STOCK')
        self.assertTrue(r['requires_clarification']); self.assertNotEqual(r['hybrid_route'],'READ_FALLBACK')
    def test_read_fallback_missing_lot(self):
        q=FakeLLM(intent='UNKNOWN',gtin=None,lot_number=None,quantity=None,governorates=[],requires_clarification=True)
        r=self.parse('el frigo bared barcha',q,predicted='CHECK_COLD_CHAIN')
        self.assertTrue(r['requires_clarification'])
    def test_read_fallback_ambiguous(self):
        q=FakeLLM(intent='AMBIGUOUS',gtin=None,lot_number=None,quantity=None,governorates=[],requires_clarification=True)
        r=self.parse('stock w temperature',q,predicted='CHECK_STOCK')
        self.assertTrue(r['requires_clarification'])

if __name__=='__main__': unittest.main()


class TestDarjaModelSelection(unittest.TestCase):
    def test_v1_default(self):
        from agent.pharma_darja_hybrid import load_model
        with patch.dict('os.environ', {'PHARMA_DARJA_MODEL': 'V1'}), patch('agent.pharma_darja_hybrid._load_model') as loader:
            load_model()
            loader.assert_called_once_with('V1')

    def test_v3_selection(self):
        from agent.pharma_darja_hybrid import load_model
        with patch.dict('os.environ', {'PHARMA_DARJA_MODEL': 'v3'}), patch('agent.pharma_darja_hybrid._load_model') as loader:
            load_model()
            loader.assert_called_once_with('V3')

    def test_invalid_model_selection_denied(self):
        from agent.pharma_darja_hybrid import load_model
        with patch.dict('os.environ', {'PHARMA_DARJA_MODEL': '../../other.joblib'}), patch('agent.pharma_darja_hybrid._load_model') as loader:
            with self.assertRaises(ValueError):
                load_model()
            loader.assert_not_called()
