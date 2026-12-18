import json
from pathlib import Path
import unittest
from unittest.mock import patch

from ailig.packaging import audit_distribution as audit


class DistributionTests(unittest.TestCase):
    def test_recorded_reports(self):
        for target in ('x86_64-unknown-linux-gnu', 'x86_64-pc-windows-msvc'):
            data = json.loads((Path(__file__).resolve().parents[2] / 'docs/m9' /
                               (target + '.json')).read_bytes())
            report = data['audit']
            proof = report['independence']
            audit.check_report(report, 'ailig.package-audit/0.1')
            audit.check_report(proof, 'ailig.independence/0.1')
            self.assertEqual(proof['target'], target)
            self.assertEqual(set(data['direct_imports']),
                             set(audit.bundle.BINARIES) | {'native-float-oracle'})
            with self.assertRaisesRegex(ValueError, 'unexpected audit'):
                audit.inspect(None, report, 'wrong', target)
            proof['result'] = 43
            with self.assertRaisesRegex(ValueError, 'invalid report'):
                audit.check_report(proof, 'ailig.independence/0.1')

    @patch('subprocess.check_output')
    def test_symbol_versions_and_wrong_format(self, output):
        output.return_value = 'file format elf64-x86-64\n NEEDED libc.so.6\n GLIBC_2.9 GLIBC_2.34'
        self.assertEqual(audit.imports('sample', False)['highest_glibc_symbol'], '2.34')
        with self.assertRaises(ValueError):
            audit.imports('sample', True)
        output.return_value = 'file format pei-x86-64\n DLL Name: kernel32.dll'
        self.assertEqual(audit.imports('sample', True)['libraries'], ['kernel32.dll'])
