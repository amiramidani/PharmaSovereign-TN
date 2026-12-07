from unittest.mock import patch
from django.test import TransactionTestCase
from rest_framework.test import APIRequestFactory, force_authenticate
from agent.pharma_checkpoint import (initialize_checkpoint_store, pharma_checkpoint_store,
                                    execution_thread_id)
from agent.pharma_secure_agent import run_secure_agent
from tunisovereign_core.models import StakeholderUser, PharmacyNode, AgentLoopExecution
from tunisovereign_core.pharma_agent_api import execute_pharma_agent


class UnclearLLM:
    def parse(self, text):
        return {'intent':'UNKNOWN','governorates':[], 'gtin':None, 'lot_number':None,
                'quantity':None,'requires_clarification':True,'action_executed':False}


class TestGeneralCheckpoint(TransactionTestCase):
    def setUp(self):
        self.node = PharmacyNode.objects.create(name='Checkpoint test',governorate='Tunis')
        self.user = StakeholderUser.objects.create_user(username='w327_admin',role='NATIONAL_ADMIN')
        initialize_checkpoint_store()

    def test_rest_checkpoint_persisted_under_execution_id(self):
        request = APIRequestFactory().post('/api/v1/pharma-agent/',{})
        request.user = self.user
        with patch.dict('os.environ', {'PHARMA_PERSIST_GENERAL_GRAPH':'1'}):
            response = execute_pharma_agent(request, {'text':'test clarification',
                'synthetic':False,'as_of':None,'enable_rebalancing':False},llm=UnclearLLM())
        self.assertEqual(response.status_code,201, response.data)
        execution = AgentLoopExecution.objects.get(pk=response.data['execution_id'])
        self.assertEqual(execution.thread_id,response.data['thread_id'])
        self.assertTrue(response.data['checkpoint_persisted'])
        config={'configurable':{'thread_id':execution_thread_id(self.user.pk,execution.thread_id)}}
        with pharma_checkpoint_store() as saver:
            saved=saver.get_tuple(config)
            self.assertIsNotNone(saved)
            state=saved.checkpoint['channel_values']
        self.assertEqual(state['status'],'CLARIFICATION_REQUIRED')
        self.assertEqual(state['trace'],['INTAKE','VALIDATION','CLARIFICATION'])
        self.assertFalse(state['action_executed'])
        with self.assertRaises(ValueError):
            run_secure_agent(self.user,'different request',llm=UnclearLLM(),
                             execution_id=execution.thread_id)

    def test_revoked_user_denied_before_checkpoint(self):
        from uuid import uuid4
        self.user.is_active=False
        self.user.save(update_fields=['is_active'])
        with self.assertRaises(PermissionError):
            run_secure_agent(self.user,'test',llm=UnclearLLM(),execution_id=uuid4().hex)

    def test_namespace_and_validation(self):
        from uuid import uuid4
        identifier=uuid4().hex
        self.assertNotEqual(execution_thread_id(1,identifier),execution_thread_id(2,identifier))
        for bad in ('', 'arbitrary', None, '../other'):
            with self.assertRaises(ValueError): execution_thread_id(1,bad)


class TestSignedEvidenceIntegration(TransactionTestCase):
    def test_bound_claims_never_unlock_execution(self):
        import base64
        from datetime import timedelta
        from django.utils import timezone
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        from agent.pharma_provenance import canonical_payload
        from tunisovereign_core.models import MedicineBatch, CustodyTransfer, CustodyAnchorRequest
        from tunisovereign_core.pharma_signed_evidence import inspect_signed_transfer_evidence
        from tunisovereign_core.pharma_execution_gate import require_execution_evidence, ExecutionBlocked
        from uuid import uuid4
        source=PharmacyNode.objects.create(name='Evidence source',governorate='Tunis')
        dest=PharmacyNode.objects.create(name='Evidence target',governorate='Sfax')
        admin=StakeholderUser.objects.create_user(username='evidence_admin',role='NATIONAL_ADMIN')
        batch=MedicineBatch.objects.create(current_node=source,gtin='00000090000010',lot_number='LOT-EVIDENCE',
            expiry_date=timezone.localdate()+timedelta(days=365),assigned_governorate='Tunis')
        transfer=CustodyTransfer.objects.create(batch=batch,from_node=source,to_node=dest)
        execution=AgentLoopExecution.objects.create(thread_id=uuid4().hex,trigger_source='PHARMA_AGENT_REST',
            parsed_intent_json={'quantity':10,'transfer_id':transfer.pk,'custody_proposal':{
                'status':'APPROVED_FOR_REVIEW','batch_id':batch.pk,'source_id':str(source.pk),
                'destination_id':str(dest.pk),'requested_quantity':10}}, final_recommendation='',confidence_score=0.0)
        anchor=CustodyAnchorRequest.objects.create(transfer=transfer,agent_execution=execution)
        now=timezone.now()
        claim=dict(schema='pharma-attestation-v1',anchor_id=anchor.pk,transfer_id=transfer.pk,batch_id=batch.pk,
            gtin=batch.gtin,lot_number=batch.lot_number,expiry_date=batch.expiry_date.isoformat(),
            source_id=str(source.pk),destination_id=str(dest.pk),quantity=10,synthetic=True,
            issued_at=now.isoformat(),expires_at=(now+timedelta(hours=1)).isoformat())
        registry={}; signatures=[]
        for role in ('MANUFACTURER','CUSTODIAN'):
            key=Ed25519PrivateKey.generate()
            registry[role]={'role':role,'public_key':base64.b64encode(key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode(),
                'source_id':str(source.pk),'gtins':[batch.gtin]}
            signatures.append({'role':role,'key_id':role,'signature':base64.b64encode(key.sign(canonical_payload(claim,role,role))).decode()})
        envelope={'claim':claim,'signatures':signatures}
        result=inspect_signed_transfer_evidence(admin,anchor.pk,envelope,trusted_keys=registry)
        self.assertTrue(result['signed_claims']['signatures_verified'])
        self.assertFalse(result['execution_allowed'])
        self.assertFalse(result['existing_evidence']['execution_allowed'])
        with self.assertRaises(ExecutionBlocked): require_execution_evidence(admin,transfer.pk)
        claim['quantity']=11
        result=inspect_signed_transfer_evidence(admin,anchor.pk,envelope,trusted_keys=registry)
        self.assertFalse(result['signed_claims']['signatures_verified'])
        admin.is_active=False; admin.save(update_fields=['is_active'])
        with self.assertRaises(PermissionError):
            inspect_signed_transfer_evidence(admin,anchor.pk,envelope,trusted_keys=registry)
        batch.refresh_from_db()
        self.assertEqual(batch.current_node_id,source.pk)
