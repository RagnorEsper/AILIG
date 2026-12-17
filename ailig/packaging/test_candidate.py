import unittest

from ailig.packaging import candidate as c


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.name = 'licenses/example-1/LICENSE'
        self.inventory = dict(schema='ailig.cargo-third-party/0.1', target=c.LINUX, runtime_review='pending',
                              packages=[dict(name='example', version='1', review_required=False,
                                             texts=[dict(path=self.name, sha256='a' * 64)])])
        self.members = {self.name: 'a' * 64}

    def test_recorded_candidate(self):
        report = c.decode((c.ROOT / 'docs/m9/candidate-a7c0a00.json').read_bytes())
        c.check_report(report, 'ailig.package-candidate/0.1')
        self.assertIs(report['release_ready'], False)
        self.assertEqual(report['status'], 'verified-unsigned')
        self.assertEqual(set(report['packages']), {c.WINDOWS, c.LINUX})
        self.assertEqual(len(report['evidence_sha256']), 13)

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            c.decode(b'{"status":"failed","status":"passed"}')

    def test_license_coverage(self):
        self.assertEqual(c.notices(self.inventory, c.LINUX, self.members)['texts'], 1)
        for changed in [{}, {self.name: 'b' * 64}, {**self.members, 'licenses/other': 'a' * 64}]:
            with self.assertRaises(ValueError):
                c.notices(self.inventory, c.LINUX, changed)

    def test_wrong_platform_or_review_required(self):
        with self.assertRaises(ValueError):
            c.notices(self.inventory, c.WINDOWS, self.members)
        self.inventory['packages'][0]['review_required'] = True
        with self.assertRaises(ValueError):
            c.notices(self.inventory, c.LINUX, self.members)

    def test_duplicate_cargo_package(self):
        self.inventory['packages'] *= 2
        with self.assertRaises(ValueError):
            c.notices(self.inventory, c.LINUX, self.members)

    def test_wrong_build_or_incomplete_suite(self):
        data = dict(target=c.LINUX, package_sha256='abc',
                    report=dict(source_revision='xyz', status='passed', integers=dict(status='passed', cases=180)))
        for target, rev, digest in [(c.WINDOWS, 'xyz', 'abc'), (c.LINUX, 'other', 'abc'),
                                    (c.LINUX, 'xyz', 'other'), (c.LINUX, 'xyz', 'abc')]:
            with self.assertRaises(ValueError):
                c.installed(data, target, rev, digest, {}, {})
