import json
import hashlib
import os
from pathlib import Path
import stat
import sys
import platform
import subprocess
import tempfile
import unittest
import zipfile

from ailig import toolchain_bundle_0_4 as bundle


class ToolchainBundleTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='ailig-bundle-test-');self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.repo=self.root/'repo';self.bin=self.root/'native'
        self.bin.mkdir()
        for directory in ['schemas','spec','examples','validator-rs','conformance']:(self.repo/'ailig'/directory).mkdir(parents=True)
        (self.repo/'ailig/toolchain_bundle_0_4.py').write_bytes(Path(bundle.__file__).read_bytes())
        for name in bundle.REFERENCE_FILES:(self.repo/'ailig'/name).write_text('# reference fixture\n',encoding='utf-8')
        vectors = Path(bundle.__file__).parent / 'conformance/graph_repairs_0_5.json'
        (self.repo / 'ailig/conformance/graph_repairs_0_5.json').write_bytes(vectors.read_bytes())
        for name in ('installed_memory_0_4.json','installed_types_0_3.json','installed_integers_0_3.json','soft_float_candidate_0_4.json','native_float_oracle_0_4.rs','run_installed_0_4.py'):
            (self.repo/'ailig/conformance'/name).write_text('reference fixture\n',encoding='utf-8')
        for name in ['Cargo.toml','Cargo.lock']:(self.repo/'ailig/validator-rs'/name).write_text('test fixture',encoding='utf-8')
        for name in bundle.BINARIES:(self.bin/(name+'.exe')).write_bytes(b'MZ unit-test executable fixture')
        for name in ('artifact','arguments','replay'):
            (self.repo/'ailig/examples'/f'hosted_clock_{name}_0_4.json').write_text('{}',encoding='utf-8')
        for name in ('artifact','arguments','replay'):
            (self.repo/'ailig/examples'/f'hosted_file_{name}_0_4.json').write_text('{}',encoding='utf-8')
        (self.repo/'ailig/examples/hosted_file_root').mkdir()
        (self.repo/'ailig/examples/hosted_file_root/input.txt').write_bytes(b'hello')
        for name in ('artifact','arguments','replay'):
            (self.repo/'ailig/examples'/f'hosted_create_{name}_0_4.json').write_text('{}',encoding='utf-8')
        for name in ('artifact','arguments','request','response'):
            (self.repo/'ailig/examples'/f'hosted_create_provider_{name}_0_4.json').write_text('{}',encoding='utf-8')
        for name in ('m5_device_trace.json', 'm5_mmu.json', 'm5_platform.json', 'm5_shared_tasks.json', 'm5_shared_tso.json', 'm5_shared_bindings.json', 'm5_shared_dynamic.json', 'm5_dma_trace.json', 'm5_dma_irq.json', 'm5_dma_queues.json'):
            (self.repo/'ailig/examples'/name).write_text('{}',encoding='utf-8')
        (self.repo/'ailig/examples/memory_owned_stack.program.json').write_text('{}',encoding='utf-8')
        self.package=self.root/'package.zip'

    def build(self,output=None):
        return bundle.create_bundle(self.repo,self.bin,output or self.package,target='x86_64-pc-windows-gnu',revision='a'*40)

    def test_installed_integrity(self):
        digest = self.build()['sha256']
        prefix = self.root / 'new installation'
        bundle.install(self.package, prefix, digest)
        def check():
            return bundle.verify_installed(self.package, prefix, digest)
        self.assertEqual(check()['status'], 'passed')
        manifest = prefix / 'manifest.json'
        raw = manifest.read_bytes()
        manifest.write_bytes(b' ' * len(raw))
        with self.assertRaisesRegex(ValueError, 'changed installation file'):
            check()
        manifest.write_bytes(raw)
        extra = prefix / 'bin' / 'other'
        extra.write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError, 'unexpected'):
            check()
        extra.unlink()
        tool = prefix / 'bundle.py'
        if os.name == 'posix':
            mode = tool.stat().st_mode
            tool.chmod(0o600)
            with self.assertRaisesRegex(ValueError, 'permissions'):
                check()
            tool.chmod(mode)
            extra.symlink_to(tool)
            with self.assertRaisesRegex(ValueError, 'linked'):
                check()
            extra.unlink()
        tool.unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            check()

    def test_audit_rejects_unexpected_build_before_execution(self):
        digest = self.build()['sha256']
        for target, revision in [('x86_64-pc-windows-msvc', 'a' * 40),
                                 ('x86_64-pc-windows-gnu', 'b' * 40)]:
            with self.assertRaisesRegex(ValueError, 'expected build'):
                bundle.audit_package(self.package, digest, target, revision)
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            bundle.audit_package(self.package, '0' * 64, target, revision)

    def test_identical_inputs_produce_identical_archives_and_verified_install(self):
        first=self.build();second=self.build(self.root/'second.zip')
        self.assertEqual(first['sha256'],second['sha256'])
        self.assertEqual(first['manifest'],bundle.verify(self.package,first['sha256']))
        prefix=self.root/'installed'
        bundle.install(self.package,prefix,first['sha256'])
        for name in bundle.BINARIES:
            self.assertEqual((self.bin/(name+'.exe')).read_bytes(),(prefix/'bin'/(name+'.exe')).read_bytes())
        self.assertTrue((prefix/'bundle.py').is_file())
        self.assertTrue((prefix/'conformance/graph_repairs_0_5.json').is_file())
        self.assertFalse((prefix/'source/.git').exists())

    def test_existing_files_and_installations_are_preserved(self):
        metadata=self.build()
        with self.assertRaises(FileExistsError):self.build()
        prefix=self.root/'installed';prefix.mkdir();sentinel=prefix/'keep';sentinel.write_text('user data')
        with self.assertRaises(FileExistsError):bundle.install(self.package,prefix,metadata['sha256'])
        self.assertEqual('user data',sentinel.read_text())

    def test_wrong_expected_hash_and_traversal_fail_before_installation(self):
        metadata=self.build();prefix=self.root/'installed'
        with self.assertRaises(ValueError):bundle.install(self.package,prefix,'0'*64)
        self.assertFalse(prefix.exists())
        with zipfile.ZipFile(self.package,'a') as archive:
            info=zipfile.ZipInfo('../escape');info.create_system=3;info.external_attr=(stat.S_IFREG|420)<<16
            archive.writestr(info,b'outside')
        changed=hashlib.sha256(self.package.read_bytes()).hexdigest()
        self.assertNotEqual(metadata['sha256'],changed)
        with self.assertRaises(ValueError):bundle.install(self.package,prefix,changed)
        self.assertFalse(prefix.exists());self.assertFalse((self.root/'escape').exists())

    def test_unknown_entries_and_changed_payload_rejected_even_with_new_archive_hash(self):
        self.build()
        original=zipfile.ZipFile(self.package)
        bad=self.root/'bad.zip'
        with original,zipfile.ZipFile(bad,'w') as archive:
            for info in original.infolist():
                data=original.read(info.filename)
                if info.filename=='bin/ailig.exe':data=b'changed'
                archive.writestr(info,data)
        with self.assertRaises(ValueError):bundle.verify(bad,hashlib.sha256(bad.read_bytes()).hexdigest())

    def test_invalid_identity_and_directory_executable_rejected(self):
        with self.assertRaises(ValueError):bundle.create_bundle(self.repo,self.bin,self.package,target='unknown',revision='a'*40)
        exe=self.bin/'ailig.exe';exe.unlink();exe.mkdir()
        with self.assertRaises(ValueError):self.build()
        self.assertFalse(self.package.exists())

    def test_symlink_archive_entry_is_rejected_without_writes(self):
        self.build();bad=self.root/'symlink.zip'
        with zipfile.ZipFile(self.package) as original,zipfile.ZipFile(bad,'w') as archive:
            for info in original.infolist():
                data=original.read(info.filename)
                if info.filename=='bin/ailig.exe':info.external_attr=(stat.S_IFLNK|511)<<16
                archive.writestr(info,data)
        prefix=self.root/'installed'
        with self.assertRaises(ValueError):bundle.install(bad,prefix,hashlib.sha256(bad.read_bytes()).hexdigest())
        self.assertFalse(prefix.exists())

    def test_reserved_and_case_colliding_names_are_not_portable(self):
        for name in ['bin/CON','bin/nul.txt','bin/COM1.log','bin/trailing.']:
            with self.assertRaises(ValueError):bundle._path(name)
        self.build()
        with zipfile.ZipFile(self.package,'a') as archive:
            info=zipfile.ZipInfo('BIN/AILIG.EXE');info.create_system=3;info.external_attr=(stat.S_IFREG|493)<<16
            archive.writestr(info,b'collision')
        with self.assertRaises(ValueError):bundle.verify(self.package,hashlib.sha256(self.package.read_bytes()).hexdigest())




class IndependenceTests(unittest.TestCase):
    def test_rejects_changed_tool_before_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            prefix = Path(directory)
            (prefix / 'bin').mkdir()
            suffix = '.exe' if os.name == 'nt' else ''
            files = []
            for name in ('ailig', 'ailig-graph'):
                path = 'bin/' + name + suffix
                (prefix / path).write_bytes(name.encode())
                files.append(dict(path=path, sha256=hashlib.sha256(name.encode()).hexdigest()))
            target = 'x86_64-pc-windows-msvc' if suffix else 'x86_64-unknown-linux-gnu'
            manifest = prefix / 'manifest.json'
            manifest.write_text(json.dumps(dict(target=target, files=files)))
            (prefix / files[1]['path']).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'installed binary differs: bin/ailig-graph'):
                bundle.independence(prefix)
            manifest.write_text(json.dumps(dict(target='unsupported', files=files)))
            with self.assertRaisesRegex(ValueError, 'incompatible package target'):
                bundle.independence(prefix)


@unittest.skipUnless(sys.platform == 'linux' and platform.machine() == 'x86_64', 'Linux x86-64')
class AggregateProbeTests(unittest.TestCase):
    fixture = Path(__file__).resolve().parents[2] / 'docs/fixtures/ailig_m3_aggregate_call.s'

    def test_full_aggregate_matrix(self):
        report = bundle.aggregate_probe(self.fixture)
        self.assertEqual((report['calls'], report['rejected']), (33, 6))
        self.assertEqual(report['fixture_sha256'], hashlib.sha256(self.fixture.read_bytes()).hexdigest())

    def test_rejects_partial_return_and_out_of_bounds_writes(self):
        self.check_mutations([
            ('movq $1, (%rdi)', 'movl $1, (%rdi)'),
            ('movq %rax, 8(%rdi)', 'movl %eax, 8(%rdi)'),
            ('movq $1, (%rdi)', 'movq $0, -8(%rdi)\n    movq $1, (%rdi)'),
            ('movq $1, (%rdi)', 'movq $0, 16(%rdi)\n    movq $1, (%rdi)'),
        ])

    def test_rejects_writes_on_failure_and_wrong_extension(self):
        self.check_mutations([
            ('bad_padding:', 'bad_padding:\n    movq $0, (%rdi)'),
            ('bad_index:', 'bad_index:\n    movq $0, 8(%rdi)'),
            ('movzwl 2(%rsi)', 'movswl 2(%rsi)'),
            ('cmpb $0, 5(%rsi)', 'cmpb $0, 1(%rsi)'),
        ])

    def check_mutations(self, pairs):
        original = self.fixture.read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'changed.s'
            for before, after in pairs:
                with self.subTest(change=after):
                    self.assertEqual(original.count(before), 1)
                    path.write_text(original.replace(before, after), encoding='utf-8')
                    with self.assertRaisesRegex(RuntimeError, 'aggregate ABI'):
                        bundle.aggregate_probe(path)


class InstalledEffectsTests(unittest.TestCase):
    def test_rehashed_mutations_leave_original_unchanged(self):
        from ailig.conformance.run_installed_0_4 import altered_receipts, canonical
        for stem in ('clock', 'file', 'create'):
            path = Path(bundle.__file__).parent / f'examples/hosted_{stem}_replay_0_4.json'
            original = json.loads(path.read_bytes())
            mutations = dict(altered_receipts(original))
            self.assertEqual(set(mutations), {'hash', 'result', 'read-only', 'extra', 'artifact'})
            self.assertEqual(original, json.loads(path.read_bytes()))
            for name, changed in mutations.items():
                self.assertNotEqual(original, changed)
                digest = changed.pop('receipt_sha256')
                self.assertEqual(name != 'hash', digest == hashlib.sha256(canonical(changed)).hexdigest())

    @unittest.skipUnless(sys.platform == 'linux' and platform.machine() == 'x86_64', 'Linux x86-64')
    def test_stack_probe_detects_corruption(self):
        entry, data = bundle.stack_probe()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, obj, exe = (root / name for name in ('test.s', 'test.o', 'test'))
            for mutation in ['', 'movl %esi, %eax', 'std', *[f'xorq %{reg}, %{reg}' for reg in bundle.PRESERVED]]:
                with self.subTest(mutation=mutation):
                    source.write_text('.text\n.globl _start\n_start:\n' + entry +
                                      'movq $60, %rax\nsyscall\nailig_entry:\nmovq %rsi, %rax\n' +
                                      mutation + '\nret\n' + data, encoding='ascii')
                    subprocess.run(['as', '--64', '-o', obj, source], check=True, timeout=10)
                    subprocess.run(['ld', '-o', exe, obj], check=True, timeout=10)
                    self.assertEqual(subprocess.run([exe], timeout=10).returncode, 1 if mutation else 42)


class InstalledMemoryTests(unittest.TestCase):
    def test_memory_model_reference(self):
        from ailig.packaging.memory_reference import OUTPUT, generate
        vectors = json.loads(OUTPUT.read_bytes())
        self.assertEqual(vectors, generate())
        cases = vectors['cases']
        self.assertEqual(len(cases), 45)
        self.assertEqual(sum(c['receipt'] is None for c in cases.values()), 20)

    def test_shared_model_counts(self):
        from ailig.installed_shared_0_4 import campaign
        self.assertEqual(campaign(Path(bundle.__file__).parent / 'examples'),
                         dict(status='passed', cases=16, schedules=704))

    def test_memory_input_mismatch_before_execution(self):
        from ailig.conformance.run_installed_0_4 import memory_campaign
        from ailig.packaging.memory_reference import OUTPUT
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp)
            (prefix / 'examples').mkdir()
            (prefix / 'conformance').mkdir()
            (prefix / 'conformance' / OUTPUT.name).write_bytes(OUTPUT.read_bytes())
            (prefix / 'examples/m5_device_trace.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'memory input mismatch'):
                memory_campaign(prefix)


class InstalledTypeTests(unittest.TestCase):
    def test_typed_reference_matches_python_transactions(self):
        from ailig.packaging.typed_reference import OUTPUT, generate
        vectors = json.loads(OUTPUT.read_bytes())
        self.assertEqual(vectors, generate())
        self.assertEqual(len(vectors['cases']), 70)

    def test_incomplete_suite_fails_before_launch(self):
        from ailig.conformance.run_installed_0_4 import typed_campaign
        with tempfile.TemporaryDirectory() as directory:
            prefix = Path(directory)
            (prefix / 'conformance').mkdir()
            data = dict(schema='ailig.installed-types/0.3', cases={})
            (prefix / 'conformance/installed_types_0_3.json').write_bytes(json.dumps(data).encode())
            with self.assertRaisesRegex(ValueError, 'incomplete typed'):
                typed_campaign(prefix)


class InstalledIntegerTests(unittest.TestCase):
    def test_reference_matches_python_transactions(self):
        from ailig.packaging.integer_reference import OUTPUT, generate
        self.assertEqual(json.loads(OUTPUT.read_bytes()), generate())

    def test_missing_reordered_or_modified_transactions_fail(self):
        from ailig.conformance.run_installed_0_4 import check_batch
        rows = [dict(entrypoint=name, result=True) for name in ('one', 'two')]
        expected = {row['entrypoint']: bundle._sha(bundle._json(row)) for row in rows}
        check_batch(expected, rows)
        for changed in (rows[:1], rows[::-1], [dict(rows[0], result=1), rows[1]]):
            with self.assertRaises(ValueError):
                check_batch(expected, changed)


if __name__ == '__main__':
    unittest.main()
