import json
from pathlib import Path
import unittest

from ailig.packaging.resources import compare
from tools.m9.migration import rehearse


class EvidenceTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[2] / 'docs/m9/a50f52f'

    def read(self, name):
        return json.loads((self.root / name).read_bytes())

    def test_distinct_packages_required(self):
        with self.assertRaisesRegex(ValueError, 'distinct'):
            rehearse([(Path('unopened'), '0' * 64)] * 2)

    def test_migrations(self):
        candidate = None
        for revision in ('c1a7f35', '5ed4010'):
            report = self.read(f'migration-{revision}.json')
            old, new = report['packages']
            self.assertTrue(old['source_revision'].startswith(revision))
            self.assertTrue(new['source_revision'].startswith('a50f52f'))
            self.assertEqual(old['cli_sha256'] == new['cli_sha256'], revision == '5ed4010')
            if candidate:
                self.assertEqual(candidate, new)
            candidate = new
            self.assertEqual(set(report['cases']), {'0', '8', '32', '64'})
            self.assertEqual(len({c['source_sha256'] for c in report['cases'].values()}), 4)
            for case in report['cases'].values():
                self.assertEqual(case['executions'], 6)
                self.assertEqual(case['expected'], 42)
                self.assertEqual(len(case['artifact_sha256']), 3)
                self.assertEqual(len(set(case['artifact_sha256'])), 1)

    def test_resource_control(self):
        control = self.read('migration-5ed4010.json')
        data = self.read('resources.json')
        self.assertEqual(compare(*data['profiles']), data['comparison'])
        for identity, profile in zip(control['packages'], data['profiles'], strict=True):
            for field in ('source_revision', 'package_sha256'):
                self.assertEqual(identity[field], profile[field])

    def test_edited_projects(self):
        import os
        path = os.environ.get('AILIG_MIGRATION_REPORT')
        report = json.loads(Path(path).read_bytes()) if path else self.read('edited-linux.json')
        self.assertEqual(report['schema'], 'ailig.migration/0.2')
        self.assertEqual(report['status'], 'passed')
        windows = 'windows' in report['packages'][0]['target']
        reference = self.read('migration-' + ('windows-' if windows else '') + 'c1a7f35.json')
        self.assertEqual(report['packages'], reference['packages'])
        self.assertEqual(report['cases'].keys(), reference['cases'].keys())
        for count, case in report['cases'].items():
            for key, value in reference['cases'][count].items():
                self.assertEqual(case[key], value)
            self.assertEqual(case['edited_value'], 73 + int(count))
            self.assertEqual(case['edited_executions'], 2)
            self.assertEqual(case['rejected'], 6)
            self.assertNotIn(case['edited_sha256'], case['artifact_sha256'])

    def test_transfer_inventory(self):
        import tempfile
        from tools.m9.portable import inventory, bundle
        digest = bundle._sha(b'fixture')
        cases = {'0': dict(artifact_sha256=[digest] * 3, expected=42,
                           edited_sha256=digest, edited_value=73)}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                inventory(root, cases)
            for name in ('baseline', 'upgrade', 'rollback', 'edited'):
                (root / f'0-{name}.json').write_bytes(b'fixture')
            self.assertEqual(inventory(root, cases)['0-edited.json'], (digest, 73))
            (root / '0-edited.json').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'differs'):
                inventory(root, cases)

    def test_compare_reports(self):
        from tools.m9.portable import compare_reports
        linux = self.read('replay-linux.json')
        win = self.read('replay-windows.json')
        self.assertEqual(compare_reports([linux, win])['executions'], 64)
        with self.assertRaisesRegex(ValueError, 'distinct targets'):
            compare_reports([linux, linux])
        row = win['results']['0-edited.json']
        row['failure']['failure']['detail'] = 'different detail'
        with self.assertRaisesRegex(ValueError, 'platform outcomes differ'):
            compare_reports([linux, win])
        row['failure']['artifact_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'different execution identities'):
            compare_reports([linux, win])
        del win['results']['0-edited.json']
        with self.assertRaisesRegex(ValueError, 'missing or extra'):
            compare_reports([linux, win])

    def test_archived_evidence(self):
        from tools.m9.evidence import archived, check
        summary = archived()
        reports = [self.read(f'replay-{host}.json') for host in ('linux', 'windows')]
        with self.assertRaisesRegex(ValueError, 'summary differs'):
            check(reports, dict(summary, executions=63))
        for report in reports:
            report['results']['8-edited.json']['success']['outcome_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'recorded run'):
            check(reports, summary)

    def test_duplicate_report_fields(self):
        import tempfile
        from tools.m9.evidence import read
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.json'
            path.write_bytes(b'{"status":"failed","status":"passed"}')
            with self.assertRaises(ValueError):
                read(path)

    def test_acceptance(self):
        from tools.m9.acceptance import evaluate, verify_host, LINUX
        result = evaluate()
        self.assertFalse(result['release_ready'])
        self.assertEqual(result['technical_status'], 'passed')
        report = self.read('external-' + LINUX + '.json')
        digest = result['hosts'][LINUX]['package_sha256']
        with self.assertRaisesRegex(ValueError, 'package mismatch'):
            verify_host(LINUX, report, '0' * 64)
        report['conformance']['memory']['cases'] -= 1
        with self.assertRaisesRegex(ValueError, 'external results differ'):
            verify_host(LINUX, report, digest)
