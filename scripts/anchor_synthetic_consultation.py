"""Explicit local demo certificate from a completed synthetic read-only agent run."""
import argparse, hashlib, hmac, json, os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()
from django.db import connection, transaction
from tunisovereign_core.models import AgentLoopExecution, OnChainZKReceipt, StakeholderUser
from contracts.pharma_blockchain_client import PharmaBlockchainClient

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anchor",action="store_true",help="Explicitly submit a local certificate transaction, not a medicine transfer")
    args=parser.parse_args()
    assert connection.settings_dict["NAME"] == "tunisovereign_db", "Unexpected database"
    user=StakeholderUser.objects.get(username="demo_admin",role="NATIONAL_ADMIN",is_active=True)
    qs=AgentLoopExecution.objects.filter(trigger_source="PHARMA_AGENT_REST",parsed_intent_json__synthetic=True,parsed_intent_json__action_executed=False,parsed_intent_json__processing_status="CONTEXT_READY",parsed_intent_json__request_scope__user_id=str(user.pk),parsed_intent_json__request_scope__role="NATIONAL_ADMIN",parsed_intent_json__intent__in=["CHECK_SHORTAGE","CHECK_STOCK"]).order_by("-pk")
    run=qs.first()
    if run is None:
        raise RuntimeError("No eligible completed synthetic consultation; execute a synthetic shortage query first.")
    client=PharmaBlockchainClient()
    print("[OK] Validated local chain:",client.w3.eth.chain_id,"contract:",client.address)
    print("[OK] Eligible synthetic execution:",run.pk)
    if not args.anchor:
        print("[READY] Read-only preflight; no transaction or receipt created")
        return
    with transaction.atomic():
        run=qs.select_for_update().get(pk=run.pk)
        existing=OnChainZKReceipt.objects.filter(agent_execution=run).first()
        if existing:
            verified=client.verify_receipt(existing.zk_commitment_hash,existing.tx_hash)
            assert verified["is_verified_on_chain"] is True
            print("[PASS] Existing verified receipt:",existing.pk,existing.tx_hash)
            return
        key=bytes.fromhex(os.environ["PHARMA_COMMITMENT_SECRET"])
        assert len(key)==32,"Invalid commitment secret"
        witness={"schema":"pharma-synthetic-consultation-v1","execution_id":run.pk,"thread_id":run.thread_id,"intent":run.parsed_intent_json["intent"],"synthetic":True,"recommendation_sha256":hashlib.sha256(run.final_recommendation.encode()).hexdigest(),"custody_transfer":False}
        salt=hmac.new(key,("pharma-synthetic-consultation-v1:"+str(run.pk)+":"+run.thread_id).encode(),hashlib.sha256).hexdigest()
        payload=json.dumps({"witness":witness,"salt":salt},sort_keys=True,separators=(",",":"),ensure_ascii=False)
        commitment="0x"+hashlib.sha256(payload.encode()).hexdigest()
        result=client.recover_anchor(commitment) if client.is_anchored(commitment) else client.anchor(commitment)
        assert result["is_verified_on_chain"] is True
        receipt=OnChainZKReceipt.objects.create(agent_execution=run,zk_commitment_hash=commitment,tx_hash=result["tx_hash"],block_number=result["block_number"],network_name=result["network_name"],is_verified_on_chain=True,public_inputs_json={"schema":"pharma-synthetic-consultation-v1","synthetic":True,"custody_transfer":False,"zk_proof_generated":False,"chain_id":result["chain_id"],"contract_address":result["contract_address"]})
        print("[PASS] Receipt:",receipt.pk,"block:",receipt.block_number,"tx:",receipt.tx_hash)
        print("[OK] Certificate only; no medicine transfer or ZK proof")

if __name__=="__main__": main()
