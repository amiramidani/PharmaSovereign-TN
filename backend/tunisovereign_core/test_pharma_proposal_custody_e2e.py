"""Explicit synthetic E2E only: a fresh isolated Anvil and Django test DB.
Never imported by application routes. No production execution gate is bypassed.
"""
import json
import os
import secrets
import time
from datetime import timedelta
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch

from django.db import connection, transaction
from django.test import TransactionTestCase
from django.utils import timezone
from web3 import Web3

from contracts.pharma_blockchain_client import PharmaBlockchainClient
from .models import (StakeholderUser, PharmacyNode, MedicineBatch,
                     CustodyTransfer, AgentLoopExecution, OnChainZKReceipt)
from .pharma_anchor_service import (prepare_anchor_request, approve_anchor_request,
                                    rebuild_approved_commitment)
from .pharma_execution_gate import ExecutionBlocked, require_execution_evidence
from .pharma_receipt_service import reconcile_anchor_receipt


def verify_custody(w3, custody, tx_hash, token, source, target, commitment, operator):
    """Verify transaction, both event types and resulting custody state."""
    if w3.eth.chain_id != 31341:
        raise ValueError('Unexpected chain')
    receipt = w3.eth.get_transaction_receipt(tx_hash)
    tx = w3.eth.get_transaction(tx_hash)
    if (receipt['status'] != 1 or receipt['to'] != custody.address
            or tx['to'] != custody.address or tx['from'] != operator
            or Web3.to_hex(receipt['transactionHash']) != Web3.to_hex(tx['hash'])):
        raise ValueError('Unexpected transaction')
    if w3.eth.get_block(receipt['blockNumber'])['hash'] != receipt['blockHash']:
        raise ValueError('Receipt block is not canonical')
    fn, args = custody.decode_function_input(tx['input'])
    expected = {'tokenId': token, 'from': source, 'to': target, 'commitmentHash': commitment}
    if fn.fn_name != 'transferCustody' or any(args.get(k) != v for k,v in expected.items()):
        raise ValueError('Unexpected custody calldata')
    def events(name, signature):
        return [getattr(custody.events, name)().process_log(log)['args']
                for log in receipt['logs'] if log['address'] == custody.address
                and log['topics'] and log['topics'][0] == Web3.keccak(text=signature)]
    transfers = events('BatchCustodyTransferred', 'BatchCustodyTransferred(uint256,address,address,bytes32)')
    singles = events('TransferSingle', 'TransferSingle(address,address,address,uint256,uint256)')
    if len(transfers) != 1 or any(transfers[0].get(k) != v for k,v in expected.items()):
        raise ValueError('Invalid custody event')
    if len(singles) != 1 or any(singles[0].get(k) != v for k,v in {'operator':operator,'from':source,'to':target,'id':token,'value':1}.items()):
        raise ValueError('Invalid ERC1155 event')
    if (custody.functions.custodyHolder(token).call() != target
            or custody.functions.balanceOf(source,token).call() != 0
            or custody.functions.balanceOf(target,token).call() != 1
            or not custody.functions.consumedCommitments(commitment).call()):
        raise ValueError('Custody state not verified')
    return {'tx_hash':Web3.to_hex(receipt['transactionHash']), 'block_number':receipt['blockNumber'],
            'gas_used':receipt['gasUsed'], 'chain_id':31341, 'synthetic':True,
            'digital_custody_transferred':True, 'physical_custody_transferred':False}


@skipUnless(os.getenv('PHARMA_RUN_PROPOSAL_E2E') == '1', 'Explicit isolated E2E opt-in required')
class TestProposalCustodyE2E(TransactionTestCase):
    def test_proposal_to_confirmed_synthetic_custody(self):
        with connection.cursor() as cur:
            cur.execute('SELECT current_database()')
            self.assertEqual(cur.fetchone()[0], 'test_tunisovereign_db')
        w3 = Web3(Web3.HTTPProvider('http://host.docker.internal:' + os.getenv('PHARMA_PROPOSAL_TEST_PORT', '18549'), request_kwargs={'timeout': 15}))
        for _ in range(15):
            if w3.is_connected(): break
            time.sleep(1)
        self.assertTrue(w3.is_connected())
        self.assertEqual(w3.eth.chain_id, 31341)
        self.assertEqual(w3.eth.block_number, 0, 'Use a fresh isolated chain only')
        operator, source, target, binder = w3.eth.accounts[:4]
        def send(fn, sender=operator):
            receipt = w3.eth.wait_for_transaction_receipt(fn.transact({'from':sender}), timeout=30)
            self.assertEqual(receipt['status'], 1)
            return receipt
        def deploy(name,*args):
            path = Path(os.getenv('PHARMA_TEST_ARTIFACT_DIR', '/work/contracts/out')) / (name+'.sol') / (name+'.json')
            artifact = json.loads(path.read_text())
            factory = w3.eth.contract(abi=artifact['abi'],bytecode=artifact['bytecode']['object'])
            receipt = send(factory.constructor(*args))
            self.assertTrue(w3.eth.get_code(receipt['contractAddress']))
            return w3.eth.contract(address=receipt['contractAddress'],abi=artifact['abi'])
        ledger = deploy('PharmaSovereignLedger',operator)
        custody = deploy('PharmaCustodyToken',operator,ledger.address)
        self.assertEqual(custody.functions.ledger().call(),ledger.address)
        self.assertTrue(custody.functions.supportsInterface(bytes.fromhex('d9b67a26')).call())
        admin = StakeholderUser.objects.create_user(username='synthetic_custody_admin',role='NATIONAL_ADMIN')
        src = PharmacyNode.objects.create(name='Synthetic source',governorate='Tunis',contract_address=source)
        dst = PharmacyNode.objects.create(name='Synthetic destination',governorate='Sfax',contract_address=target)
        batch = MedicineBatch.objects.create(gtin='00000009000025',lot_number='LOT-SYNTHETIC-E2E',
                 current_node=src,assigned_governorate=src.governorate,expiry_date=timezone.localdate()+timedelta(days=30))
        # The request uses the trained V4 model and real LangGraph/REST. Qwen is
        # mocked ONLY here for deterministic synthetic integration testing.
        from rest_framework.test import APIClient
        from rest_framework_simplejwt.tokens import AccessToken
        from .pharma_intent_binding import bind_transfer_intent
        from .models import CustodyAnchorRequest
        api = APIClient()
        api.credentials(HTTP_AUTHORIZATION='Bearer '+str(AccessToken.for_user(admin)))
        q = dict(intent='REQUEST_TRANSFER', gtin=batch.gtin, lot_number=batch.lot_number,
                 quantity=20, governorates=['Sfax'], requires_clarification=False,
                 provider='test_fixture', model='test_fixture', action_executed=False)
        with patch.dict(os.environ, {'PHARMA_DARJA_HYBRID':'1','PHARMA_DARJA_MODEL':'V4'}), \
             patch('agent.pharma_llm.PharmaLLM.parse', return_value=q):
            response=api.post('/api/v1/darja-intent/', {'text':f'na9el 20 boites {batch.gtin} {batch.lot_number} l Sfax'}, format='json')
        self.assertEqual(response.status_code,201,response.data)
        self.assertEqual(response.data['status'],'PENDING_HUMAN_REVIEW')
        self.assertEqual(response.data['parsed_intent']['hybrid_route'],'TRANSFER_REVIEW')
        execution=AgentLoopExecution.objects.get(pk=response.data['execution_id'])
        url='/api/v1/transfer-proposals/'
        response=api.post(url,{'execution_id':execution.pk,'destination_id':str(dst.pk)},format='json')
        self.assertEqual(response.status_code,201,response.data)
        self.assertFalse(CustodyTransfer.objects.filter(batch=batch).exists())
        # A synthetic transfer record is a TEST FIXTURE ONLY. The business API
        # cannot create it and this does not establish physical delivery.
        transfer=CustodyTransfer.objects.create(batch=batch,from_node=src,to_node=dst)
        with self.assertRaisesRegex(ValueError,'Approved proposal evidence mismatch'):
            bind_transfer_intent(admin,execution.pk,transfer.pk)
        self.assertFalse(CustodyAnchorRequest.objects.filter(transfer=transfer).exists())
        response=api.post(f'{url}{execution.pk}/decision/',{'decision':'APPROVE_FOR_REVIEW'},format='json')
        self.assertEqual(response.status_code,200,response.data)
        self.assertFalse(response.data['execution_allowed'])
        other=PharmacyNode.objects.create(name='Wrong destination',governorate='Sfax')
        wrong=CustodyTransfer.objects.create(batch=batch,from_node=src,to_node=other)
        with self.assertRaisesRegex(ValueError,'Approved proposal evidence mismatch'):
            bind_transfer_intent(admin,execution.pk,wrong.pk)
        with self.assertRaises(ExecutionBlocked):
            require_execution_evidence(admin,transfer.pk)
        with patch.dict(os.environ,{'PHARMA_COMMITMENT_SECRET':secrets.token_hex(32)}):
            binding=bind_transfer_intent(admin,execution.pk,transfer.pk)
            req=CustodyAnchorRequest.objects.get(pk=binding['request_id'])
            self.assertEqual(binding,bind_transfer_intent(admin,execution.pk,transfer.pk))
            execution.refresh_from_db()
            self.assertEqual(execution.parsed_intent_json['custody_proposal']['status'],'APPROVED_FOR_REVIEW')
            print('[PASS] Real REST Darja V4 -> proposal -> human review -> exact binding; pending and wrong destination blocked')
            with self.assertRaises(PermissionError): rebuild_approved_commitment(req)
            req=approve_anchor_request(admin,req.pk)
            commitment=bytes.fromhex(rebuild_approved_commitment(req)[2:])
            self.assertEqual(req.approved_by_id,admin.pk)
            batch.refresh_from_db(); self.assertEqual(batch.current_node_id,src.pk)
            # Real client receipt verification, with only the network selection replaced
            # by the freshly deployed, explicitly isolated test contract.
            client=object.__new__(PharmaBlockchainClient)
            client.w3=w3; client.contract=ledger; client.address=ledger.address; client.sender=operator
            anchored=client.anchor(Web3.to_hex(commitment))
            with patch('tunisovereign_core.pharma_receipt_service.PharmaBlockchainClient',return_value=client):
                db_receipt=reconcile_anchor_receipt(admin,req.pk,anchored['tx_hash'])
            self.assertTrue(db_receipt.is_verified_on_chain)
            self.assertEqual(OnChainZKReceipt.objects.count(),1)
            token=batch.pk
            send(custody.functions.setPharmacyAuthorization(source,True))
            send(custody.functions.setPharmacyAuthorization(target,True))
            send(custody.functions.registerBatch(token,source))
            send(custody.functions.grantRole(custody.functions.COMMITMENT_BINDER_ROLE().call(),binder))
            send(custody.functions.bindCommitment(commitment,token,source,target),binder)
            self.assertEqual(custody.functions.balanceOf(source,token).call(),1)
            self.assertEqual(custody.functions.balanceOf(target,token).call(),0)
            tx=send(custody.functions.transferCustody(token,source,target,commitment))
            with self.assertRaises(ValueError):
                verify_custody(w3,custody,tx['transactionHash'],token+1,source,target,commitment,operator)
            batch.refresh_from_db(); self.assertEqual(batch.current_node_id,src.pk)
            proof=verify_custody(w3,custody,tx['transactionHash'],token,source,target,commitment,operator)
            # TEST FIXTURE reconciliation only: not exposed to business endpoints.
            # Save the separate transfer transaction evidence, not as the anchor receipt.
            with transaction.atomic():
                locked=MedicineBatch.objects.select_for_update().get(pk=batch.pk)
                self.assertEqual(locked.current_node_id,src.pk)
                locked.current_node=dst; locked.assigned_governorate=dst.governorate
                locked.save(update_fields=['current_node','assigned_governorate'])
                execution.parsed_intent_json={**execution.parsed_intent_json,'synthetic_custody_receipt':proof}
                execution.save(update_fields=['parsed_intent_json'])
            batch.refresh_from_db(); execution.refresh_from_db()
            self.assertEqual(batch.current_node_id,dst.pk)
            self.assertEqual(batch.assigned_governorate,'Sfax')
            self.assertEqual(execution.parsed_intent_json['synthetic_custody_receipt'],proof)
            self.assertEqual(CustodyTransfer.objects.filter(batch=batch,to_node=dst).count(),1)
            self.assertEqual(verify_custody(w3,custody,tx['transactionHash'],token,source,target,commitment,operator),proof)
            print('[PASS] Real approval, real ledger receipt, real ERC1155 transfer and verified test database custody')
            print('[PASS] Production evidence gate still blocked; wrong receipt rejected')
            print('SYNTHETIC_PROPOSAL_CUSTODY_PROOF='+json.dumps({**proof,'anchor_tx_hash':anchored['tx_hash'],'token_id':token,'custody_contract':custody.address,'commitment_hash':Web3.to_hex(commitment),'source_balance_after':0,'destination_balance_after':1,'commitment_consumed':True,'zk_proof_generated':False,'qwen_mocked':True,'proposal_to_anchor_validated':True}))
