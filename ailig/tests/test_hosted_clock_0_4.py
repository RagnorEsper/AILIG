"""Real clock effects, deny-by-default authority and cross-runtime replay."""
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from ailig import hosted_clock_0_4 as clock
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.tests.test_float_profile_conformance_0_4 import embed

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / 'validator-rs/target/debug' / ('ailig.exe' if os.name == 'nt' else 'ailig')
EPOCH = '0123456789abcdef' * 2
SOURCE = '''ailig 0.3
module clock.example
profile pure
export fn main(a_start:u64, b_offset:u64, c_finish:u64) -> u64
  block entry(a_start:u64, b_offset:u64, c_finish:u64)
    let elapsed:u64 = u64.sub.checked c_finish a_start
    let answer:u64 = u64.add.checked elapsed b_offset
    return answer
end
'''


def fixture(operation='clock.monotonic-ns'):
    interface, kernel = embed(SOURCE, 'hosted')
    bindings = [{'kind': 'clock', 'capability': 'timer', 'operation': operation},
                {'kind': 'argument', 'index': 0},
                {'kind': 'clock', 'capability': 'timer', 'operation': operation}]
    artifact = clock.build_artifact(kernel, 'main', bindings,
                                   build_structured_linked_execution_limits_0_3(8, 100, 100, 1024, 1024))
    identity = next(t['type_sha256'] for t in interface['types'] if t['type'] == {'kind': 'primitive', 'name': 'u64'})
    arguments = [{'type_sha256': identity, 'value': 7}]
    observations = [{'binding': i, 'capability': 'timer', 'operation': operation,
                     'epoch': EPOCH, 'value': value} for i, value in ((0, 100), (2, 125))]
    return artifact, arguments, observations


class HostedClockTests(unittest.TestCase):
    def authority(self, artifact, **kwargs):
        kwargs.setdefault('ttl_ms', 60000)
        return clock.ClockAuthority(artifact['artifact_sha256'], {'timer': list(clock.OPERATIONS)}, epoch=EPOCH, **kwargs)

    def rust(self, artifact, receipt=None, *, live=False, fails=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'artifact.json'
            path.write_bytes(canonical_bytes(artifact))
            if live:
                _, arguments, _ = fixture()
                command = ['run', str(path), json.dumps(arguments), '--allow-clock', 'timer', EPOCH]
            elif receipt is not None:
                receipt_path = Path(directory) / 'receipt.json'
                receipt_path.write_bytes(canonical_bytes(receipt))
                command = ['replay', str(path), str(receipt_path)]
            else:
                command = ['check', str(path)]
            result = subprocess.run([str(BIN), 'hosted-clock', *command], capture_output=True, timeout=20)
        if fails:
            self.assertNotEqual(0, result.returncode, result.stdout)
            return
        self.assertEqual(0, result.returncode, result.stderr.decode(errors='replace'))
        return json.loads(result.stdout)

    def test_versioned_examples_and_public_schemas(self):
        from jsonschema import Draft202012Validator
        artifact, arguments, observations = fixture()
        receipt = clock.replay(artifact, arguments, observations)
        for name, value in (('artifact', artifact), ('arguments', arguments), ('replay', receipt)):
            self.assertEqual(value, json.loads((ROOT / f'examples/hosted_clock_{name}_0_4.json').read_bytes()))
        for name, value in (('artifact', artifact), ('receipt', receipt)):
            schema = json.loads((ROOT / f'schemas/hosted-clock-{name}-0.4.schema.json').read_bytes())
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema).validate(value)
        failed = clock.execute(artifact, arguments, self.authority(artifact, max_calls=0))
        Draft202012Validator(schema).validate(failed)

    def test_replay_is_identical_and_does_not_access_clocks(self):
        artifact, arguments, observations = fixture()
        with patch.object(clock.time, 'monotonic_ns', side_effect=AssertionError('replay read clock')), \
                patch.object(clock.time, 'time_ns', side_effect=AssertionError('replay read clock')):
            receipt = clock.replay(artifact, arguments, observations)
            clock.validate_receipt(artifact, receipt)
        self.assertFalse(receipt['read_only'])
        self.assertEqual(32, receipt['kernel_outcome']['receipt']['result']['value'])
        self.assertEqual(canonical_bytes(receipt), canonical_bytes(self.rust(artifact, receipt)))

    def test_live_python_and_native_observations_replay_in_other_runtime(self):
        for operation in clock.OPERATIONS:
            with self.subTest(operation=operation):
                artifact, arguments, _ = fixture(operation)
                receipt = clock.execute(artifact, arguments, self.authority(artifact))
                self.assertEqual(2, len(receipt['observations']))
                self.assertIsNone(receipt['terminal_failure'])
                self.assertEqual(canonical_bytes(receipt), canonical_bytes(self.rust(artifact, receipt)))
                native = self.rust(artifact, live=True)
                clock.validate_receipt(artifact, native)
                self.assertEqual(2, len(native['observations']))
                if operation == 'clock.unix-ns':
                    self.assertGreater(native['observations'][0]['value'], 1_000_000_000_000_000_000)

    def test_missing_wrong_revoked_cancelled_and_exhausted_authorities(self):
        artifact, arguments, _ = fixture()
        authorities = [
            (clock.ClockAuthority(artifact['artifact_sha256'], {}, epoch=EPOCH), 'authority_denied'),
            (clock.ClockAuthority('0' * 64, {'timer': list(clock.OPERATIONS)}, epoch=EPOCH), 'authority_denied'),
            (clock.ClockAuthority(artifact['artifact_sha256'], {'timer': ['clock.unix-ns']}, epoch=EPOCH), 'authority_denied'),
            (self.authority(artifact, max_calls=0), 'call_budget_exceeded'),
        ]
        revoked = self.authority(artifact); revoked.revoke('timer'); authorities.append((revoked, 'revoked'))
        cancelled = self.authority(artifact); cancelled.cancel(); authorities.append((cancelled, 'cancelled'))
        for authority, expected in authorities:
            with self.subTest(code=expected):
                receipt = clock.execute(artifact, arguments, authority)
                self.assertEqual([], receipt['observations'])
                self.assertIsNone(receipt['kernel_outcome'])
                self.assertEqual(expected, receipt['terminal_failure']['code'])
                self.assertEqual(receipt, self.rust(artifact, receipt))

    def test_expiry_and_partial_failure_preserve_observations(self):
        artifact, arguments, _ = fixture()
        authority = self.authority(artifact)
        with patch.object(clock.time, 'monotonic_ns', return_value=authority._start + authority._ttl):
            expired = clock.execute(artifact, arguments, authority)
        self.assertEqual('expired', expired['terminal_failure']['code'])
        partial = clock.execute(artifact, arguments, self.authority(artifact, max_calls=1))
        self.assertEqual(1, len(partial['observations']))
        self.assertEqual({'binding': 2, 'code': 'call_budget_exceeded'}, partial['terminal_failure'])
        self.assertIsNone(partial['kernel_outcome'])
        self.assertEqual(partial, self.rust(artifact, partial))

    def test_unavailable_clock_consumes_call_and_does_not_leak_error_text(self):
        artifact, arguments, _ = fixture('clock.unix-ns')
        authority = self.authority(artifact, max_calls=1)
        with patch.object(clock.time, 'time_ns', side_effect=OSError('private host detail')):
            result = clock.execute(artifact, arguments, authority)
        self.assertEqual('clock_unavailable', result['terminal_failure']['code'])
        self.assertNotIn('private host detail', json.dumps(result))
        again = clock.execute(artifact, arguments, authority)
        self.assertEqual('call_budget_exceeded', again['terminal_failure']['code'])

    def test_static_validation_precedes_observation(self):
        artifact, arguments, _ = fixture()
        authority = self.authority(artifact)
        changed = copy.deepcopy(artifact)
        changed['grants'] = {'timer': list(clock.OPERATIONS)}
        for program, args in ((changed, arguments), (artifact, []),
                              (artifact, [dict(arguments[0], value=True)])):
            with patch.object(authority, '_sample', side_effect=AssertionError('invalid input reached effect')):
                with self.assertRaises(ValueError):
                    clock.execute(program, args, authority)
        self.rust(changed, fails=True)
        with self.assertRaises(ValueError):
            clock.execute(artifact, arguments, {'timer': 'self-authorized'})

    def test_rehashed_invalid_imports_and_nonhosted_kernels_fail_closed(self):
        artifact, arguments, _ = fixture()
        variants = []
        for key, value in (('operation', 'clock.shell'), ('operation', []), ('capability', '../timer')):
            changed = copy.deepcopy(artifact); changed['bindings'][0][key] = value; variants.append(changed)
        changed = copy.deepcopy(artifact); changed['bindings'][1]['index'] = True; variants.append(changed)
        changed = copy.deepcopy(artifact); _, changed['kernel'] = embed(SOURCE, 'pure'); variants.append(changed)
        for changed in variants:
            changed['artifact_sha256'] = canonical_hash({k: v for k, v in changed.items() if k != 'artifact_sha256'})
            with self.assertRaises(ValueError): clock.validate_artifact(changed)
            self.rust(changed, fails=True)

    def test_live_dispatch_snapshots_mutable_caller_data(self):
        artifact, arguments, _ = fixture()
        pristine = copy.deepcopy(artifact)
        authority = self.authority(artifact)
        sample = authority._sample
        def mutate(*args):
            artifact['bindings'][0]['operation'] = 'clock.unix-ns'
            arguments[0]['value'] = 2**64 - 1
            return sample(*args)
        with patch.object(authority, '_sample', side_effect=mutate):
            receipt = clock.execute(artifact, arguments, authority)
        self.assertEqual(7, receipt['arguments'][0]['value'])
        self.assertTrue(all(v['operation'] == 'clock.monotonic-ns' for v in receipt['observations']))
        clock.validate_receipt(pristine, receipt)

    def test_replay_rejects_tampering_truncation_reordering_and_epoch_mix(self):
        artifact, arguments, observations = fixture()
        receipt = clock.replay(artifact, arguments, observations)
        for field, value in (('read_only', True), ('status', 'failed'), ('artifact_sha256', '0' * 64),
                             ('kernel_outcome', None), ('receipt_sha256', '0' * 64)):
            changed = copy.deepcopy(receipt); changed[field] = value
            with self.subTest(field=field):
                with self.assertRaises(ValueError): clock.validate_receipt(artifact, changed)
                self.rust(artifact, changed, fails=True)
        variants = [[], observations[::-1], [dict(observations[0], value=True), observations[1]],
                    [observations[0], dict(observations[1], value=99)],
                    [observations[0], dict(observations[1], epoch='f' * 32)]]
        for observed in variants:
            with self.assertRaises(ValueError): clock.replay(artifact, arguments, observed)
            changed = dict(receipt, observations=observed)
            self.rust(artifact, changed, fails=True)

    def test_parallel_calls_share_budget(self):
        artifact, arguments, _ = fixture()
        authority = self.authority(artifact, max_calls=4, ttl_ms=60000)
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _: clock.execute(artifact, arguments, authority), range(12)))
        self.assertEqual(4, sum(len(r['observations']) for r in results))
        for receipt in results: clock.validate_receipt(artifact, receipt)

    def test_kernel_failure_keeps_clock_effects_and_separate_receipt(self):
        artifact, arguments, observations = fixture()
        arguments[0]['value'] = 2**64 - 1
        receipt = clock.replay(artifact, arguments, observations)
        self.assertEqual('failed', receipt['status'])
        self.assertIsNone(receipt['terminal_failure'])
        self.assertEqual('arithmetic_overflow', receipt['kernel_outcome']['failure']['code'])
        self.assertEqual(observations, receipt['observations'])
        self.assertEqual(receipt, self.rust(artifact, receipt))


if __name__ == '__main__': unittest.main()
