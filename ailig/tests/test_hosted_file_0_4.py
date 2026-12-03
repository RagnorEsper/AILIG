"""Real handle-relative reads, bounded authority, race negatives and offline replay."""
import base64
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from ailig import hosted_file_0_4 as files
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.tests.test_float_profile_conformance_0_4 import embed

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / 'validator-rs/target/debug' / ('ailig.exe' if os.name == 'nt' else 'ailig')
EPOCH = '0123456789abcdef' * 2


def value(raw): return {'bytes': base64.urlsafe_b64encode(raw).decode().rstrip('=')}


def fixture(path='input.txt', bound=16, extra=False):
    params = f'a_data:bytes<{bound}>' + (', b_flag:bool' if extra else '')
    source = f'ailig 0.3\nmodule files.example\nprofile pure\nexport fn main({params}) -> u64\n  block entry({params})\n    let length:u64 = bytes.length a_data\n    return length\nend\n'
    interface, kernel = embed(source, 'hosted')
    bindings = [{'kind': 'file-read', 'capability': 'workspace', 'path': path, 'max_bytes': bound}]
    arguments = []
    if extra:
        bindings.append({'kind': 'argument', 'index': 0})
        identity = next(t['type_sha256'] for t in interface['types'] if t['type'] == {'kind': 'primitive', 'name': 'bool'})
        arguments.append({'type_sha256': identity, 'value': True})
    artifact = files.build_artifact(kernel, 'main', bindings,
                                   build_structured_linked_execution_limits_0_3(8, 100, 100, files.MAX_TOTAL, files.MAX_TOTAL))
    observation = {'binding': 0, 'capability': 'workspace', 'operation': 'file.read', 'path': path, 'epoch': EPOCH, 'value': value(b'hello')}
    return artifact, arguments, [observation]


def link_directory(link, target):
    if os.name != 'nt':
        link.symlink_to(target, target_is_directory=True)
    else:
        shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        env = dict(os.environ, AILIG_TEST_LINK=str(link), AILIG_TEST_TARGET=str(target))
        result = subprocess.run([str(shell), '-NoProfile', '-NonInteractive', '-Command',
            'New-Item -ItemType Junction -Path $env:AILIG_TEST_LINK -Target $env:AILIG_TEST_TARGET | Out-Null'],
            env=env, capture_output=True, timeout=15)
        if result.returncode: raise AssertionError('Could not create required Windows junction test fixture')


class HostedFileTests(unittest.TestCase):
    def authority(self, artifact, root, **kwargs):
        kwargs.setdefault('ttl_ms', 60000)
        return files.NativeFileAuthority(artifact, 'workspace', root, BIN, epoch=EPOCH, **kwargs)

    def native(self, artifact, receipt=None, root=None, arguments=None, fails=False):
        with tempfile.TemporaryDirectory() as directory:
            ap = Path(directory) / 'artifact.json'; ap.write_bytes(canonical_bytes(artifact))
            if receipt is not None:
                rp = Path(directory) / 'receipt.json'; rp.write_bytes(canonical_bytes(receipt))
                command = ['replay', str(ap), str(rp)]
            elif root is not None:
                command = ['run', str(ap), json.dumps(arguments or []), '--allow-read', 'workspace', str(root), EPOCH]
            else: command = ['check', str(ap)]
            result = subprocess.run([str(BIN), 'hosted-files', *command], capture_output=True, timeout=20)
        if fails:
            self.assertNotEqual(0, result.returncode, result.stdout); return
        self.assertEqual(0, result.returncode, result.stderr.decode(errors='replace'))
        return json.loads(result.stdout)

    def test_examples_and_schemas_are_consistent(self):
        from jsonschema import Draft202012Validator
        artifact,args,observations=fixture();receipt=files.replay(artifact,args,observations)
        for name,data in (('artifact',artifact),('arguments',args),('replay',receipt)):
            self.assertEqual(data,json.loads((ROOT/f'examples/hosted_file_{name}_0_4.json').read_bytes()))
        for name,data in (('artifact',artifact),('receipt',receipt)):
            schema=json.loads((ROOT/f'schemas/hosted-file-{name}-0.4.schema.json').read_bytes())
            Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(data)

    def test_live_python_native_receipts_match_and_replay_after_file_disappears(self):
        artifact, arguments, expected = fixture(extra=True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); target = root / 'input.txt'; target.write_bytes(b'hello')
            with self.authority(artifact, root) as authority:
                receipt = files.execute(artifact, arguments, authority)
                process = authority._process
            self.assertIsNotNone(process.poll())
            self.assertEqual(expected, receipt['observations'])
            self.assertEqual('succeeded', receipt['status'])
            self.assertFalse(receipt['read_only'])
            self.assertEqual(5, receipt['kernel_outcome']['receipt']['result']['value'])
            self.assertEqual(receipt, self.native(artifact, root=root, arguments=arguments))
            target.unlink()
            with patch.object(files.subprocess, 'Popen', side_effect=AssertionError('replay opened provider')):
                self.assertEqual(receipt, files.replay(artifact, arguments, expected))
            self.assertEqual(receipt, self.native(artifact, receipt))

    def test_invalid_paths_types_and_embedded_grants_rejected_before_dispatch(self):
        artifact, arguments, _ = fixture(extra=True)
        for path in ('../secret', '/secret', 'C:/secret', 'input.txt:ads', 'a\\b', 'a//b', './a',
                     'NUL', 'CON.txt', 'com0.txt', 'LPT9', 'a.', 'a ', 'é.txt'):
            changed = copy.deepcopy(artifact); changed['bindings'][0]['path'] = path
            changed['artifact_sha256'] = canonical_hash({k:v for k,v in changed.items() if k != 'artifact_sha256'})
            with self.subTest(path=path):
                with self.assertRaises(ValueError): files.validate_artifact(changed)
                self.native(changed, fails=True)
        with tempfile.TemporaryDirectory() as directory:
            with self.authority(artifact, Path(directory)) as authority:
                bad = copy.deepcopy(artifact); bad['grants'] = {'root': directory}
                with patch.object(authority, '_observe', side_effect=AssertionError('invalid input reached I/O')):
                    for program, args in ((bad, arguments), (artifact, []), (artifact, [dict(arguments[0], value=1)])):
                        with self.assertRaises(ValueError): files.execute(program, args, authority)
        with self.assertRaises(ValueError): files.execute(artifact, arguments, {'root': 'self-granted'})

    def test_missing_directory_oversized_file_and_zero_bound(self):
        for content, expected in ((None, 'not_found'), (b'x' * 17, 'size_exceeded')):
            artifact, args, _ = fixture()
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                if content is not None: (root / 'input.txt').write_bytes(content)
                with self.authority(artifact, root) as authority: receipt = files.execute(artifact, args, authority)
                self.assertEqual(expected, receipt['terminal_failure']['code'])
                self.assertEqual([], receipt['observations'])
                self.assertIsNone(receipt['kernel_outcome'])
                self.assertEqual(receipt, self.native(artifact, receipt))
        artifact, args, _ = fixture(bound=0)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/'input.txt').write_bytes(b'')
            with self.authority(artifact, root) as authority:
                self.assertEqual('succeeded', files.execute(artifact,args,authority)['status'])
        artifact, args, _ = fixture(path='folder')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'folder').mkdir()
            with self.authority(artifact, root) as authority:
                self.assertEqual('failed',files.execute(artifact,args,authority)['status'])

    def test_shared_call_byte_budgets_revocation_cancellation_and_expiry(self):
        artifact, args, _ = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'input.txt').write_bytes(b'hello')
            for config, expected in (({'max_calls':0},'call_budget_exceeded'), ({'max_total_bytes':0},'byte_budget_exceeded')):
                with self.authority(artifact,root,**config) as authority:
                    self.assertEqual(expected,files.execute(artifact,args,authority)['terminal_failure']['code'])
            with self.authority(artifact,root,max_total_bytes=17) as authority:
                self.assertEqual('succeeded',files.execute(artifact,args,authority)['status'])
                self.assertEqual('byte_budget_exceeded',files.execute(artifact,args,authority)['terminal_failure']['code'])
            for method, expected in (('revoke','revoked'),('cancel','cancelled')):
                with self.authority(artifact,root) as authority:
                    getattr(authority,method)()
                    self.assertEqual(expected,files.execute(artifact,args,authority)['terminal_failure']['code'])
            with self.authority(artifact,root,ttl_ms=20) as authority:
                time.sleep(.04)
                self.assertEqual('expired',files.execute(artifact,args,authority)['terminal_failure']['code'])
            with self.authority(artifact,root,max_calls=4) as authority:
                with ThreadPoolExecutor(max_workers=8) as executor:
                    results=list(executor.map(lambda _:files.execute(artifact,args,authority),range(12)))
                self.assertEqual(4,sum(r['status']=='succeeded' for r in results))

    def test_root_handle_survives_rename_or_os_prevents_rename(self):
        artifact,args,_=fixture()
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory); root=parent/'root'; root.mkdir(); (root/'input.txt').write_bytes(b'allowed')
            with self.authority(artifact,root) as authority:
                try: root.rename(parent/'held-root')
                except PermissionError: pass  # Holding the directory can block rename on Windows.
                else:
                    root.mkdir(); (root/'input.txt').write_bytes(b'escape')
                result=files.execute(artifact,args,authority)
                self.assertEqual(value(b'allowed'),result['observations'][0]['value'])

    def test_external_symlink_or_windows_junction_cannot_escape_root(self):
        artifact,args,_=fixture(path='escape/input.txt')
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory); root=parent/'root'; root.mkdir(); outside=parent/'outside'; outside.mkdir()
            (outside/'input.txt').write_bytes(b'DO-NOT-READ')
            link_directory(root/'escape',outside)
            with self.authority(artifact,root) as authority:
                result=files.execute(artifact,args,authority)
            self.assertEqual('failed',result['status'])
            self.assertEqual([],result['observations'])
            self.assertNotIn(str(outside),json.dumps(result))

    def test_directory_swap_race_never_returns_external_content(self):
        artifact,args,_=fixture(path='slot/input.txt')
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory); root=parent/'root'; root.mkdir(); outside=parent/'outside'; outside.mkdir()
            (outside/'input.txt').write_bytes(b'DO-NOT-READ')
            slot=root/'slot'; slot.mkdir(); (slot/'input.txt').write_bytes(b'allowed')
            evil=root/'evil'; link_directory(evil,outside); held=root/'held'
            stopped=threading.Event(); attempted=[]
            def swap():
                while not stopped.is_set():
                    attempted.append(1)
                    try:
                        if slot.exists() and not held.exists(): slot.rename(held)
                        if evil.exists() and not slot.exists(): evil.rename(slot)
                        if held.exists() and slot.exists() and not evil.exists(): slot.rename(evil)
                        if held.exists() and not slot.exists(): held.rename(slot)
                    except (FileNotFoundError,PermissionError,OSError): pass
            with self.authority(artifact,root,max_calls=32) as authority:
                thread=threading.Thread(target=swap); thread.start()
                try:
                    for _ in range(32):
                        result=files.execute(artifact,args,authority)
                        if result['status']=='succeeded':self.assertEqual(value(b'allowed'),result['observations'][0]['value'])
                        else:self.assertEqual([],result['observations'])
                finally: stopped.set(); thread.join(timeout=2)
                self.assertFalse(thread.is_alive())
                self.assertTrue(attempted)

    def test_full_mebibyte_bound_and_kernel_failure_retain_capture(self):
        artifact,args,_=fixture(bound=files.MAX_FILE)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'input.txt').write_bytes(b'x'*files.MAX_FILE)
            with self.authority(artifact,root) as authority:
                receipt=files.execute(artifact,args,authority)
            self.assertEqual(files.MAX_FILE,receipt['kernel_outcome']['receipt']['result']['value'])
            files.validate_receipt(artifact,receipt)
        artifact,args,_=fixture()
        artifact['limits']=build_structured_linked_execution_limits_0_3(8,0,100,files.MAX_TOTAL,files.MAX_TOTAL)
        artifact['artifact_sha256']=canonical_hash({k:v for k,v in artifact.items() if k!='artifact_sha256'})
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'input.txt').write_bytes(b'hello')
            with self.authority(artifact,root) as authority:
                receipt=files.execute(artifact,args,authority)
            self.assertEqual('failed',receipt['status']);self.assertEqual(1,len(receipt['observations']))
            self.assertIsNone(receipt['terminal_failure'])
            self.assertEqual(receipt,self.native(artifact,receipt))

    def test_dispatch_snapshot_cannot_be_retargeted_by_caller_mutation(self):
        artifact,args,_=fixture();pristine=copy.deepcopy(artifact)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'input.txt').write_bytes(b'hello');(root/'other.txt').write_bytes(b'escape')
            with self.authority(artifact,root) as authority:
                original=authority._observe
                def mutate(*values):
                    artifact['bindings'][0]['path']='other.txt'
                    return original(*values)
                with patch.object(authority,'_observe',side_effect=mutate):
                    receipt=files.execute(artifact,args,authority)
            self.assertEqual(value(b'hello'),receipt['observations'][0]['value'])
            files.validate_receipt(pristine,receipt)

    def test_replay_rejects_tampering_and_noncanonical_bytes(self):
        artifact,args,observed=fixture(); receipt=files.replay(artifact,args,observed)
        for field, value_ in (('read_only',True),('status','failed'),('receipt_sha256','0'*64),('observations',[])):
            changed=copy.deepcopy(receipt); changed[field]=value_
            with self.assertRaises(ValueError):files.validate_receipt(artifact,changed)
            self.native(artifact,changed,fails=True)
        for change in ({'value':{'bytes':'aGVsbG8='}}, {'epoch':'BAD'}, {'path':'other'}, {'binding':True}):
            changed=copy.deepcopy(receipt); changed['observations'][0].update(change)
            with self.assertRaises(ValueError):files.validate_receipt(artifact,changed)
            self.native(artifact,changed,fails=True)

    @unittest.skipIf(os.name=='nt','POSIX FIFO fixture; Windows junction fixtures above are mandatory')
    def test_fifo_is_rejected_without_blocking(self):
        artifact,args,_=fixture()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); os.mkfifo(root/'input.txt')
            with self.authority(artifact,root,request_timeout_ms=1000) as authority:
                receipt=files.execute(artifact,args,authority)
            self.assertEqual('not_regular',receipt['terminal_failure']['code'])

    def test_unresponsive_provider_is_terminated_on_timeout(self):
        artifact,args,_=fixture(); original=subprocess.Popen
        def fake(*positional,**kwargs):
            epoch=EPOCH
            code='import sys,time,json;print(json.dumps('+repr({'ready':True,'artifact_sha256':artifact['artifact_sha256'],'epoch':epoch})+'),flush=True);sys.stdin.readline();time.sleep(30)'
            return original([sys.executable,'-I','-c',code],**kwargs)
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(files.subprocess,'Popen',side_effect=fake):
                with self.authority(artifact,Path(directory),request_timeout_ms=300) as authority:
                    result=files.execute(artifact,args,authority)
                    self.assertEqual('backend_timeout',result['terminal_failure']['code'])
                    self.assertIsNotNone(authority._process.poll())


if __name__=='__main__':unittest.main()
