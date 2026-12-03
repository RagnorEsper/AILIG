"""Independent replay and real, explicitly approved native publication."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from ailig import hosted_create_0_4 as create
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.tests.test_float_profile_conformance_0_4 import embed

ROOT=Path(__file__).resolve().parents[1]
BIN=ROOT/'validator-rs/target/debug'/('ailig.exe' if os.name=='nt' else 'ailig')
SESSION='a'*32; NONCE='b'*32
SOURCE='ailig 0.3\nmodule create.example\nprofile pure\nexport fn main(a:bytes<8>, b:bytes<8>) -> bytes<16>\n  block entry(a:bytes<8>, b:bytes<8>)\n    let joined:bytes<16> = bytes.concat a b\n    return joined\nend\n'


def fixture():
    interface,kernel=embed(SOURCE,'pure')
    identity=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'bytes','max_bytes':8})
    arguments=[{'type_sha256':identity,'value':{'bytes':v}} for v in ('aGVsbG8','IQ')]
    artifact=create.build_artifact(kernel,'main',{'capability':'workspace','path':'result.txt','max_bytes':16},
        build_structured_linked_execution_limits_0_3(8,100,100,4_194_304,4_194_304))
    return artifact,arguments


def rehash(a):
    a['artifact_sha256']=canonical_hash({k:v for k,v in a.items() if k!='artifact_sha256'})
    return a


class HostedCreateTests(unittest.TestCase):
    def test_examples_and_schemas(self):
        from jsonschema import Draft202012Validator
        a,args=fixture();r=create.replay(a,args,SESSION,NONCE,'created')
        for name,value in (('artifact',a),('arguments',args),('replay',r)):
            self.assertEqual(value,json.loads((ROOT/f'examples/hosted_create_{name}_0_4.json').read_bytes()))
        for name,value in (('artifact',a),('receipt',r)):
            schema=json.loads((ROOT/f'schemas/hosted-create-{name}-0.4.schema.json').read_bytes())
            Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(value)

    def native(self,a,args,command,extra=()):
        with tempfile.TemporaryDirectory() as td:
            ap=Path(td)/'artifact.json'; ap.write_bytes(canonical_bytes(a))
            argp=Path(td)/'args.json';argp.write_bytes(canonical_bytes(args))
            if command=='check': argv=['check',str(ap)]
            elif command=='run':argv=['run',str(ap),str(argp),*map(str,extra)]
            else:
                rp=Path(td)/'receipt.json';rp.write_bytes(canonical_bytes(extra));argv=['replay',str(ap),str(rp)]
            return subprocess.run([str(BIN),'hosted-create',*argv],capture_output=True,timeout=30)

    def approved(self,a,args,root,state,session=SESSION,nonce=NONCE,**kw):
        return create.run_operator_approved(a,args,capability='workspace',root=root,private_state=state,binary=BIN,
            session=session,nonce=nonce,approved_intent_sha256=create.intent_sha256(a,args,session,nonce),**kw)

    def test_real_create_conflict_and_independent_offline_replay(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'root';state=Path(td)/'state';root.mkdir();state.mkdir()
            receipt=self.approved(a,args,root,state)
            self.assertEqual('created',receipt['status']);self.assertEqual(b'hello!',(root/'result.txt').read_bytes())
            self.assertEqual(create.replay(a,args,SESSION,NONCE,'created'),receipt)
            self.assertEqual(0,self.native(a,args,'replay',receipt).returncode)
            conflict=self.approved(a,args,root,state,'c'*32,'d'*32)
            self.assertEqual('conflict',conflict['status']);self.assertEqual(b'hello!',(root/'result.txt').read_bytes())
            (root/'result.txt').unlink()
            self.assertEqual(receipt,create.validate_receipt(a,receipt))
            self.assertEqual(0,self.native(a,args,'replay',receipt).returncode)
            self.assertFalse((root/'result.txt').exists())

    def test_explicit_flag_capability_and_exact_preview_required(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'root';state=Path(td)/'state';root.mkdir();state.mkdir()
            base=['--allow-create','workspace',root,state,SESSION,NONCE]
            self.assertNotEqual(0,self.native(a,args,'run',base).returncode)
            base[0]='--approve-create';base[1]='other'
            self.assertNotEqual(0,self.native(a,args,'run',base).returncode)
            self.assertEqual([],list(root.iterdir()));self.assertEqual([],list(state.iterdir()))
            identity=create.intent_sha256(a,args,SESSION,NONCE)
            args[0]['value']['bytes']='YmFk'
            with patch.object(create.subprocess,'run') as launch:
                with self.assertRaises(ValueError):
                    create.run_operator_approved(a,args,capability='workspace',root=root,private_state=state,binary=BIN,
                        session=SESSION,nonce=NONCE,approved_intent_sha256=identity)
                launch.assert_not_called()

    def test_artifact_paths_bounds_profiles_hashes_and_unknown_authority_rejected(self):
        a,args=fixture()
        bad=[]
        for path in ('../escape','sub/file','NUL','x.','/absolute','C:drive','a\\b'):
            b=copy.deepcopy(a);b['target']['path']=path;bad.append(rehash(b))
        for bound in (True,-1,1_048_577,8):
            b=copy.deepcopy(a);b['target']['max_bytes']=bound;bad.append(rehash(b))
        b=copy.deepcopy(a);b['approval']=True;bad.append(rehash(b))
        b=copy.deepcopy(a);b['artifact_sha256']='0'*64;bad.append(b)
        b=copy.deepcopy(a);b['entrypoint']=None;bad.append(rehash(b))
        b=copy.deepcopy(a);b['kernel']=embed(SOURCE,'hosted')[1];bad.append(rehash(b))
        for b in bad:
            with self.subTest(target=b.get('target')):
                with self.assertRaises((ValueError,TypeError)):create.validate_artifact(b)
                self.assertNotEqual(0,self.native(b,args,'check').returncode)
        self.assertEqual(0,self.native(a,args,'check').returncode)

    def test_session_nonce_cannot_restore_or_reissue_approval(self):
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'root';state=Path(td)/'state';root.mkdir();state.mkdir()
            self.approved(a,args,root,state)
            (root/'result.txt').unlink()
            for session in (SESSION,'e'*32):
                with self.assertRaises(create.UnconfirmedCreateError):self.approved(a,args,root,state,session,NONCE)
                self.assertFalse((root/'result.txt').exists())

    def test_competing_explicit_approvals_never_overwrite(self):
        a,args=fixture();other=copy.deepcopy(args);other[0]['value']['bytes']='d29ybGQ'
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'root';root.mkdir();states=[Path(td)/f'state{i}' for i in range(2)]
            for state in states:state.mkdir()
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks=[pool.submit(self.approved,a,values,root,state,str(i+1)*32,str(i+3)*32)
                       for i,(values,state) in enumerate(zip((args,other),states))]
                results=[t.result() for t in tasks]
            self.assertEqual(['conflict','created'],sorted(r['status'] for r in results))
            self.assertIn((root/'result.txt').read_bytes(),(b'hello!',b'world!'))

    def test_existing_external_junction_or_symlink_is_not_followed(self):
        from ailig.tests.test_hosted_file_0_4 import link_directory
        a,args=fixture()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'root';state=Path(td)/'state';outside=Path(td)/'outside'
            for path in (root,state,outside):path.mkdir()
            sentinel=outside/'sentinel';sentinel.write_bytes(b'keep')
            link_directory(root/'result.txt',outside)
            receipt=self.approved(a,args,root,state)
            self.assertIn(receipt['status'],('conflict','uncertain'))
            self.assertEqual(b'keep',sentinel.read_bytes());self.assertEqual(['sentinel'],[p.name for p in outside.iterdir()])

    def test_receipt_corruption_and_request_substitution_rejected(self):
        a,args=fixture();receipt=create.replay(a,args,SESSION,NONCE,'created')
        numeric_boolean=copy.deepcopy(receipt);numeric_boolean['read_only']=0
        with self.assertRaises(ValueError):create.validate_receipt(a,numeric_boolean)
        for key,value in (('status','kernel_failed'),('intent_sha256','0'*64),('read_only',True),('nonce','A'*32),('extra',True)):
            bad=copy.deepcopy(receipt);bad[key]=value
            bad['receipt_sha256']=canonical_hash({k:v for k,v in bad.items() if k!='receipt_sha256'})
            with self.assertRaises(ValueError):create.validate_receipt(a,bad)
            self.assertNotEqual(0,self.native(a,args,'replay',bad).returncode)
        other=create.replay(a,args,'c'*32,'d'*32,'created')
        completed=subprocess.CompletedProcess([],0,canonical_bytes(other),b'')
        with tempfile.TemporaryDirectory() as td,patch.object(create.subprocess,'run',return_value=completed) as launch:
            with self.assertRaises(create.UnconfirmedCreateError):self.approved(a,args,Path(td),Path(td))
            self.assertEqual(1,launch.call_count)

    def test_failed_kernel_has_no_file_or_journal_effect(self):
        source='ailig 0.3\nmodule create.failure\nprofile pure\nexport fn main(a:u64, b:u64, p:bytes<8>) -> bytes<8>\n  block entry(a:u64, b:u64, p:bytes<8>)\n    let q:u64 = u64.div.checked a b\n    return p\nend\n'
        interface,kernel=embed(source,'pure')
        u=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':'u64'})
        b=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'bytes','max_bytes':8})
        args=[{'type_sha256':u,'value':1},{'type_sha256':u,'value':0},{'type_sha256':b,'value':{'bytes':'eA'}}]
        a=create.build_artifact(kernel,'main',{'capability':'workspace','path':'failure.txt','max_bytes':8},fixture()[0]['limits'])
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'root';state=Path(td)/'state'
            # These paths intentionally do not exist: a failed kernel must never open them.
            result=self.native(a,args,'run',['--approve-create','workspace',root,state,SESSION,NONCE])
            self.assertEqual(0,result.returncode,result.stderr)
            receipt=json.loads(result.stdout);self.assertEqual('kernel_failed',receipt['status'])
            self.assertIsNone(receipt['intent_sha256']);create.validate_receipt(a,receipt)
            self.assertFalse(root.exists());self.assertFalse(state.exists())

    def test_owned_process_timeout_is_unconfirmed_without_retry(self):
        a,args=fixture();real_run=subprocess.run
        with tempfile.TemporaryDirectory() as td:
            marker=Path(td)/'published-before-timeout'
            def slow_backend(*unused,**kw):
                return real_run([sys.executable,'-c',
                    'import pathlib,sys,time;pathlib.Path(sys.argv[1]).write_bytes(b"published");time.sleep(30)',str(marker)],
                    timeout=kw['timeout'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            with patch.object(create.subprocess,'run',side_effect=slow_backend) as launch:
                with self.assertRaises(create.UnconfirmedCreateError):
                    self.approved(a,args,Path(td),Path(td),timeout_seconds=1)
                self.assertEqual(1,launch.call_count)
            self.assertEqual(b'published',marker.read_bytes())


if __name__=='__main__': unittest.main()
