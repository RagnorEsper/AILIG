"""Real persistent provider: control-plane approval, unprivileged frozen requests."""
import copy
import io
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from ailig import hosted_create_0_4 as create
from ailig import hosted_create_provider_0_4 as provider
from ailig.canonical import canonical_bytes
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3 as limits
from ailig.tests.test_hosted_create_0_4 import fixture as base_fixture, rehash, BIN, SESSION, NONCE


def fixture():
    a,args=base_fixture();a['limits']=limits(8,100,100,1024,8192)
    return rehash(a),args


class CreateProviderTests(unittest.TestCase):
    def test_response_frame_limit_counts_lf_separately(self):
        class Process:pass
        for size,accepted in ((254,True),(255,False)):
            process=Process();process.stdout=io.BytesIO(json.dumps('x'*size).encode()+b'\n')
            responses=queue.Queue(maxsize=2)
            with patch.object(provider,'MAX_RESPONSE',256):provider._receive(process,responses,threading.Event())
            value=responses.get_nowait()
            if accepted:self.assertEqual('x'*size,value)
            else:self.assertIsNone(value)

    def test_wire_schemas_and_examples(self):
        from jsonschema import Draft202012Validator, ValidationError
        from ailig.tests.test_hosted_create_0_4 import ROOT
        a,args=fixture();identity={'artifact_sha256':a['artifact_sha256'],'session':SESSION,'nonce':NONCE,
            'intent_sha256':create.intent_sha256(a,args,SESSION,NONCE)}
        request={'schema':'ailig.create-provider-request/0.4',**identity}
        response={'schema':'ailig.create-provider-response/0.4',**identity,'receipt':create.replay(a,args,SESSION,NONCE,'created'),'failure':None}
        for name,value in (('artifact',a),('arguments',args),('request',request),('response',response)):
            self.assertEqual(value,json.loads((ROOT/f'examples/hosted_create_provider_{name}_0_4.json').read_bytes()))
        for name,value in (('request',request),('response',response)):
            schema=json.loads((ROOT/f'schemas/create-provider-{name}-0.4.schema.json').read_bytes())
            Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(value)
            bad=dict(value);bad['approve']=True
            with self.assertRaises(ValidationError):Draft202012Validator(schema).validate(bad)

    def open(self,a,args,root,state,**kw):
        return provider.OperatorCreateProvider(a,args,capability='workspace',root=root,private_state=state,binary=BIN,
            session=SESSION,nonce=NONCE,approved_intent_sha256=create.intent_sha256(a,args,SESSION,NONCE),**kw)

    def dirs(self,td):
        root=Path(td)/'root';state=Path(td)/'state';root.mkdir();state.mkdir();return root,state

    def test_no_publication_before_guest_and_one_effect_under_concurrency(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state,max_requests=8) as p:
                guest=p.guest();self.assertFalse(hasattr(guest,'approve'))
                self.assertFalse((root/'result.txt').exists())
                with self.assertRaises(TypeError):guest.execute({'approve':True})
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results=list(pool.map(lambda _:guest.execute(),range(4)))
                self.assertTrue(all(r==results[0] for r in results));self.assertEqual('created',results[0]['status'])
                self.assertEqual(b'hello!',(root/'result.txt').read_bytes())
                (root/'result.txt').unlink()
                self.assertEqual(results[0],guest.execute());self.assertFalse((root/'result.txt').exists())
                create.validate_receipt(a,results[0])

    def test_native_wire_cannot_issue_approval_or_rebind_inputs(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state) as p:
                requests=[]
                for key,value in [('action','approve'),('arguments',[]),('root',str(state)),('path','other.txt')]:
                    request=dict(p._request);request[key]=value;requests.append(request)
                for key in ('artifact_sha256','session','nonce','intent_sha256'):
                    request=dict(p._request);request[key]='0'*len(request[key]);requests.append(request)
                for request in requests:
                    p._process.stdin.write(canonical_bytes(request)+b'\n');p._process.stdin.flush()
                    response=p._responses.get(timeout=3)
                    self.assertEqual('authority_denied',response['failure']);self.assertIsNone(response['receipt'])
                    self.assertFalse((root/'result.txt').exists())
                self.assertEqual('created',p.guest().execute()['status'])
                self.assertFalse((root/'other.txt').exists())

    def test_caller_mutation_does_not_change_approved_intent(self):
        a,args=fixture();original=copy.deepcopy(a)
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state) as p:
                a['target']['path']='injected.txt';args[0]['value']['bytes']='YmFk'
                receipt=p.guest().execute()
                create.validate_receipt(original,receipt)
                self.assertEqual(b'hello!',(root/'result.txt').read_bytes());self.assertFalse((root/'injected.txt').exists())

    def test_policy_and_forged_preview_rejected_before_journal(self):
        a,args=fixture()
        bad=[]
        for key,value in [('max_call_depth',17),('max_operations',10_001),('max_trace_entries',257),
                          ('max_argument_bytes',65_537),('max_live_value_bytes',65_537),('max_live_value_bytes',65_536)]:
            b=copy.deepcopy(a);l=dict(b['limits']);l.pop('schema');l.pop('read_only');l.pop('limits_sha256');l[key]=value
            b['limits']=limits(**l);bad.append(rehash(b))
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            for b in bad:
                with self.assertRaises(ValueError):provider.validate_policy(b)
                ap=Path(td)/'artifact.json';ap.write_bytes(canonical_bytes(b));argp=Path(td)/'args.json';argp.write_bytes(canonical_bytes(args))
                result=subprocess.run([str(BIN),'hosted-create','serve-approved',str(ap),str(argp),'--approve-create','workspace',str(root),str(state),SESSION,NONCE,'0'*64,'60000','64'],capture_output=True,timeout=10)
                self.assertNotEqual(0,result.returncode);self.assertEqual([],list(state.iterdir()))
            with self.assertRaises(ValueError):
                provider.OperatorCreateProvider(a,args,capability='workspace',root=root,private_state=state,binary=BIN,
                    session=SESSION,nonce=NONCE,approved_intent_sha256='0'*64)
            self.assertEqual([],list(root.iterdir()));self.assertEqual([],list(state.iterdir()))

    def test_request_budget_expiry_and_revocation_do_not_reapprove(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state,max_requests=2) as p:
                first=p.guest().execute();self.assertEqual(first,p.guest().execute())
                (root/'result.txt').unlink()
                with self.assertRaises(create.UnconfirmedCreateError):p.guest().execute()
                self.assertFalse((root/'result.txt').exists())
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state,ttl_ms=1) as p:
                time.sleep(0.02)
                receipt=p.guest().execute();self.assertEqual('uncertain',receipt['status'])
                self.assertFalse((root/'result.txt').exists());self.assertEqual(receipt,p.guest().execute())
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state) as p:
                p.revoke()
                with self.assertRaises(create.UnconfirmedCreateError):p.guest().execute()
                self.assertFalse((root/'result.txt').exists())

    def test_lost_receipt_after_real_publication_never_retries(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state) as p:
                actual=p._responses
                class LoseAck:
                    def get(self,timeout):actual.get(timeout=timeout);raise queue.Empty
                p._responses=LoseAck()
                with self.assertRaises(create.UnconfirmedCreateError):p.guest().execute()
                self.assertEqual(b'hello!',(root/'result.txt').read_bytes())
                (root/'result.txt').unlink()
                with self.assertRaises(create.UnconfirmedCreateError):p.guest().execute()
                self.assertFalse((root/'result.txt').exists());self.assertIsNotNone(p._process.poll())

    def test_cancel_does_not_wait_for_inflight_request_lock(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state) as p:
                entered=threading.Event();release=threading.Event()
                class BlockReply:
                    def get(self,timeout):entered.set();release.wait(3);raise queue.Empty
                p._responses=BlockReply()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    task=pool.submit(p.guest().execute);self.assertTrue(entered.wait(2))
                    start=time.monotonic();p.cancel();elapsed=time.monotonic()-start;release.set()
                    self.assertLess(elapsed,2.5)
                    with self.assertRaises(create.UnconfirmedCreateError):task.result(timeout=3)
                self.assertIsNotNone(p._process.poll())

    def test_oversized_frame_closes_owned_issuer_without_publication(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state) as p:
                p._process.stdin.write(b'x'*(provider.MAX_REQUEST+1));p._process.stdin.flush()
                p._process.wait(timeout=3)
                with self.assertRaises(create.UnconfirmedCreateError):p.guest().execute()
                self.assertFalse((root/'result.txt').exists())

    def test_foreign_response_revokes_owned_issuer_without_retry(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root,state=self.dirs(td)
            with self.open(a,args,root,state) as p:
                response={'schema':'ailig.create-provider-response/0.4',**p._identity,
                    'receipt':create.replay(a,args,SESSION,NONCE,'created'),'failure':None}
                response['session']='0'*32;p._responses.put(response)
                with self.assertRaises(create.UnconfirmedCreateError):p.guest().execute()
                if (root/'result.txt').exists():(root/'result.txt').unlink()
                with self.assertRaises(create.UnconfirmedCreateError):p.guest().execute()
                self.assertFalse((root/'result.txt').exists());self.assertIsNotNone(p._process.poll())


if __name__=='__main__':unittest.main()
