import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig.packaging.signature import LINUX, WINDOWS, bundle, verify


class SignatureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.package = self.root / 'test.zip'
        self.package.write_bytes(b'fixture')
        self.revision = 'a' * 40
        self.data = dict(schema='ailig.package-candidate/0.1', source_revision=self.revision,
                         status='verified-unsigned', release_ready=False, evidence_sha256={},
                         packages={LINUX: dict(sha256=bundle._sha(b'fixture')),
                                   WINDOWS: dict(sha256=bundle._sha(b'other'))})
        self.key = self.generate()
        self.report = self.encode()
        self.sig = self.sign(self.report)

    def openssl(self, *args):
        return subprocess.check_output(['openssl', *args], cwd=self.root)

    def generate(self):
        self.openssl('genpkey', '-algorithm', 'ED25519', '-out', 'private')
        return self.openssl('pkey', '-in', 'private', '-pubout', '-outform', 'DER')[-32:].hex()

    def encode(self):
        return json.dumps(dict(self.data, report_sha256=bundle._sha(bundle._json(self.data)))).encode()

    def sign(self, report):
        (self.root / 'input').write_bytes(report)
        return self.openssl('pkeyutl', '-sign', '-inkey', 'private', '-rawin', '-in', 'input')

    def check(self, **changes):
        args = dict(report=self.report, signature=self.sig, package=self.package,
                    target=LINUX, revision=self.revision, public_key=self.key)
        return verify(**{**args, **changes})

    def test_valid(self):
        result = self.check()
        self.assertTrue(result['signature_verified'])
        self.assertFalse(result['release_ready'])

    def test_substitution(self):
        self.data['evidence_sha256']['added'] = 'b' * 64
        for change in [dict(public_key=self.generate()), dict(report=self.encode()),
                       dict(report=self.report + b' '), dict(signature=self.sig[:-1]),
                       dict(signature=b''), dict(target=WINDOWS), dict(revision='b' * 40)]:
            with self.subTest(field=list(change)), self.assertRaises(ValueError):
                self.check(**change)
        self.package.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'package mismatch'):
            self.check()

    def test_signed_invalid_reports(self):
        report = self.report.replace(b'aaaaaaaa', b'bbbbbbbb')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            self.check(report=report, signature=self.sign(report))
        self.data['release_ready'] = True
        report = self.encode()
        with self.assertRaisesRegex(ValueError, 'unexpected candidate'):
            self.check(report=report, signature=self.sign(report))
