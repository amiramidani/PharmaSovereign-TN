from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
from .models import AgentLoopExecution, CustodyTransfer, MedicineBatch, PharmacyNode, StakeholderUser, OnChainZKReceipt


class TestTransferProposal(TestCase):
    def setUp(self):
        self.admin = StakeholderUser.objects.create_user(username='proposal_admin', role='NATIONAL_ADMIN')
        self.auditor = StakeholderUser.objects.create_user(username='proposal_auditor', role='REGIONAL_AUDITOR')
        self.source = PharmacyNode.objects.create(name='Proposal source', governorate='Tunis')
        self.dest = PharmacyNode.objects.create(name='Proposal destination', governorate='Sfax')
        self.other = PharmacyNode.objects.create(name='Proposal other', governorate='Sfax')
        self.batch = MedicineBatch.objects.create(gtin='00000009000025', lot_number='LOT-001', current_node=self.source, assigned_governorate='Tunis', expiry_date=timezone.localdate()+timedelta(days=365))
        self.execution = AgentLoopExecution.objects.create(thread_id='proposal-test', trigger_source='PHARMA_AGENT_REST', darja_transcript='transfer test', parsed_intent_json={'intent':'REQUEST_TRANSFER','processing_status':'PENDING_HUMAN_REVIEW','requires_clarification':False,'synthetic':False,'action_executed':False,'gtin':self.batch.gtin,'lot_number':self.batch.lot_number,'quantity':20,'governorates':['Sfax'],'request_scope':{'user_id':str(self.admin.pk),'role':self.admin.role}}, final_recommendation='Review only', confidence_score=1.0)
        self.client = APIClient()
        self.authenticate(self.admin)
        self.url = '/api/v1/transfer-proposals/'
        self.payload = {'execution_id':self.execution.pk,'destination_id':str(self.dest.pk)}
        self.decision_url = f'{self.url}{self.execution.pk}/decision/'

    def authenticate(self, user):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+str(AccessToken.for_user(user)))

    def assert_no_transfer(self):
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.current_node_id,self.source.pk)
        self.assertFalse(CustodyTransfer.objects.filter(batch=self.batch).exists())
        self.assertFalse(OnChainZKReceipt.objects.filter(agent_execution=self.execution).exists())

    def test_persist_and_review_without_transfer(self):
        response=self.client.post(self.url,self.payload,format='json')
        self.assertEqual(response.status_code,201,response.data)
        self.assertEqual(response.data['status'],'PENDING_REVIEW')
        self.assertFalse(response.data['execution_allowed'])
        self.assertEqual(self.client.post(self.url,self.payload,format='json').status_code,200)
        response=self.client.post(self.decision_url,{'decision':'APPROVE_FOR_REVIEW'},format='json')
        self.assertEqual(response.status_code,200,response.data)
        self.assertEqual(response.data['status'],'APPROVED_FOR_REVIEW')
        self.assertFalse(response.data['quantity_verified'])
        self.assert_no_transfer()
        self.assertEqual(self.client.post(self.decision_url,{'decision':'REJECT'},format='json').status_code,400)

    def test_reject(self):
        self.client.post(self.url,self.payload,format='json')
        response=self.client.post(self.decision_url,{'decision':'REJECT'},format='json')
        self.assertEqual(response.status_code,200,response.data)
        self.assertEqual(response.data['status'],'REJECTED')
        self.assert_no_transfer()

    def test_unauthorized(self):
        self.authenticate(self.auditor)
        self.assertEqual(self.client.post(self.url,self.payload,format='json').status_code,403)
        self.client.credentials()
        self.assertEqual(self.client.post(self.url,self.payload,format='json').status_code,401)

    def test_conflicting_destination(self):
        self.client.post(self.url,self.payload,format='json')
        self.assertEqual(self.client.post(self.url,{**self.payload,'destination_id':str(self.other.pk)},format='json').status_code,400)

    def test_synthetic_or_mass_assignment_blocked(self):
        self.assertEqual(self.client.post(self.url,{**self.payload,'execution_allowed':True},format='json').status_code,400)
        self.execution.parsed_intent_json['synthetic']=True
        self.execution.save(update_fields=['parsed_intent_json'])
        self.assertEqual(self.client.post(self.url,self.payload,format='json').status_code,400)
        self.assert_no_transfer()

    def test_revoked_requester_cannot_approve(self):
        self.client.post(self.url,self.payload,format='json')
        another=StakeholderUser.objects.create_user(username='proposal_second_admin',role='NATIONAL_ADMIN')
        self.admin.is_active=False
        self.admin.save(update_fields=['is_active'])
        self.authenticate(another)
        self.assertIn(self.client.post(self.decision_url,{'decision':'APPROVE_FOR_REVIEW'},format='json').status_code,(403,404))
        self.assert_no_transfer()

    def test_changed_holder_blocks_review(self):
        self.client.post(self.url,self.payload,format='json')
        self.batch.current_node=self.other
        self.batch.save(update_fields=['current_node'])
        self.assertEqual(self.client.post(self.decision_url,{'decision':'APPROVE_FOR_REVIEW'},format='json').status_code,400)
        self.assertFalse(CustodyTransfer.objects.filter(batch=self.batch).exists())
