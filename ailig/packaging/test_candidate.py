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


class RuntimeTests(unittest.TestCase):
    def profile(self, target):
        return c.decode((c.ROOT / 'docs/m9' / (target + '.json')).read_bytes())['direct_imports']

    def test_supported_targets(self):
        for target in (c.LINUX, c.WINDOWS):
            rows = self.profile(target)
            self.assertEqual(c.runtime_profile(target, rows)['direct_imports'], rows)

    def test_changed_library_or_version(self):
        for target in (c.LINUX, c.WINDOWS):
            rows = self.profile(target)
            rows['ailig']['libraries'].append('unexpected')
            with self.assertRaisesRegex(ValueError, 'changed: ailig'):
                c.runtime_profile(target, rows)
        rows = self.profile(c.LINUX)
        rows['ailig']['highest_glibc_symbol'] = '2.99'
        with self.assertRaisesRegex(ValueError, 'changed: ailig'):
            c.runtime_profile(c.LINUX, rows)

    def test_missing_or_wrong_target(self):
        with self.assertRaises(ValueError):
            c.runtime_profile(c.LINUX, self.profile(c.WINDOWS))
        rows = self.profile(c.WINDOWS)
        del rows['native-float-oracle']
        with self.assertRaisesRegex(ValueError, 'executable set'):
            c.runtime_profile(c.WINDOWS, rows)


class ClosureTests(unittest.TestCase):
    def setUp(self):
        self.report = dict(schema='ailig.runtime-closure/0.1', target=c.LINUX, host='Linux-test',
                           source_revision='rev', package_sha256='zip', roots={'tool': ['a']},
                           nodes={n: dict(file=n, sha256='a' * 64, imports=[m])
                                  for n, m in [('a', 'b'), ('b', 'a')]})

    def validate(self):
        return c.transitive.validate(self.report, c.LINUX, 'rev', 'zip', {'tool': {'libraries': ['a']}})

    def test_cycle(self):
        self.assertEqual(self.validate()['libraries'], 2)

    def test_unresolved(self):
        del self.report['nodes']['b']
        with self.assertRaises(ValueError):
            self.validate()

    def test_orphan(self):
        self.report['nodes']['a']['imports'] = []
        with self.assertRaises(ValueError):
            self.validate()

    def test_substitution(self):
        for field in ('target', 'source_revision', 'package_sha256', 'roots'):
            previous = self.report[field]
            self.report[field] = 'other'
            with self.assertRaises(ValueError):
                self.validate()
            self.report[field] = previous


class RuntimeReviewTests(unittest.TestCase):
    def test_map_formats(self):
        parse = c.runtime_review.components
        self.assertEqual(parse('/lib/libstd-abc.rlib(foo.o)', False), ['libstd-abc.rlib'])
        self.assertEqual(parse(' std-abc:std.x.rcgu.o\r\n libcmt:crt.obj\r\n', True),
                         ['libcmt', 'std-abc'])
        for windows in (True, False):
            with self.assertRaises(ValueError):
                parse('', windows)

    def test_reject_missing_tools(self):
        with self.assertRaises(ValueError):
            c.runtime_review.validate(dict(schema='ailig.runtime-review/0.1', tools={}), {}, {})

    def test_real_closure_with_synthetic_loads(self):
        path = c.ROOT / 'docs/m9/82a57f9' / ('ailig-installed-' + c.LINUX) / 'closure.json'
        closure = c.decode(path.read_bytes())
        members, tools = {}, {}
        for name in c.runtime_review.TOOLS:
            folder = 'conformance' if name == 'native-float-oracle' else 'bin'
            members[folder + '/' + name] = 'a' * 64
            tools[name] = dict(binary_sha256='a' * 64, map_sha256='b' * 64, components=['fixture'],
                               loaded={'libc.so.6': dict(path='libc.so.6',
                                                         sha256=closure['nodes']['libc.so.6']['sha256'])})
        report = dict(closure, schema='ailig.runtime-review/0.1', rustc='rustc 1.99.0 (fixture)',
                      tools=tools, components=dict(fixture=dict(source='test', version='1',
                                                               sha256='c' * 64, notice='LICENSE')))
        validate = c.runtime_review.validate
        self.assertEqual(validate(report, closure, members)['static_inputs'], 1)
        tools['ailig']['loaded']['libc.so.6']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            validate(report, closure, members)
        report['components'].clear()
        with self.assertRaisesRegex(ValueError, 'inventory'):
            validate(report, closure, members)
