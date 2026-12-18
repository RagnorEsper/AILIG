"""Exercise the distributed M9 suites with just Python, a pinned ZIP and host tools."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def assess(smoke, suite, native, target, revision):
    proof = smoke['independence']
    require(smoke['status'] == smoke['diagnostics'] == smoke['rust_dispatch'] == 'passed'
            and smoke['target'] == proof['target'] == target and proof['result'] == 42
            and proof['status'] == 'passed' and proof['source_revision'] == revision,
            'project lifecycle failed')
    require(suite['status'] == 'passed' and suite['source_revision'] == revision, 'wrong suite')
    counts = {'integers': 181, 'types': 70, 'memory': 45, 'effects': 31, 'expected_vectors': 28}
    for key, count in counts.items():
        require(suite[key]['status'] == 'passed' and suite[key]['cases'] == count, key)
    require(suite['memory']['rejected'] == 20 and len(set(suite['effects']['checks'])) == 31,
            'incomplete rejection or effect coverage')
    campaign = suite['native_campaign']
    require(campaign['source_revision'] == revision and campaign['cases'] == 11352
            and campaign['platform'] == ('Linux' if 'linux' in target else 'Windows')
            and campaign['python_rational'] == campaign['rust_rational'] == 'passed',
            'incomplete floating-point campaign')
    counts['native_float'] = campaign['cases']
    if 'linux' in target:
        require(suite['shared'] == dict(status='passed', cases=16, schedules=704),
                'shared schedules')
        abi = native['abi']
        records = abi['compiled_records']
        require(native['status'] == 'passed' and abi['calls'] == 4
                and abi['aggregate_fixture']['calls'] == 33 and abi['aggregate_fixture']['rejected'] == 6
                and set(records) == set('copy option none nested wrapped empty project calls chain'.split())
                and all(row['calls'] == 4 for row in records.values()), 'ABI coverage')
        counts.update(shared=16, schedules=704, scalar_calls=4, aggregate_calls=33, emitted_calls=36)
    return counts


def evaluate(package, digest, revision):
    package = package.resolve(strict=True)
    require(platform.machine().lower() in ('amd64', 'x86_64'), 'unsupported architecture')
    target = {'Linux': 'x86_64-unknown-linux-gnu', 'Windows': 'x86_64-pc-windows-msvc'}[platform.system()]
    require(hashlib.sha256(package.read_bytes()).hexdigest() == digest, 'wrong ZIP')
    with tempfile.TemporaryDirectory(prefix='ailig external ') as tmp:
        root = Path(tmp)
        prefix = root / 'installed'
        driver = root / 'bundle.py'
        with zipfile.ZipFile(package) as archive:
            manifest = json.loads(archive.read('manifest.json'))
            require(manifest['target'] == target and manifest['source_revision'] == revision,
                    'wrong target or revision')
            driver.write_bytes(archive.read('bundle.py'))

        def invoke(*args):
            return json.loads(subprocess.check_output(
                [sys.executable, '-I', '-B', driver, *args], cwd=root, timeout=420))

        install_args = [package, prefix, '--sha256', digest]
        invoke('install', *install_args)
        before = invoke('verify-installed', *install_args)
        smoke = invoke('smoke', prefix)
        suite = invoke('conformance', prefix)
        native = invoke('native-smoke', prefix) if 'linux' in target else None
        coverage = assess(smoke, suite, native, target, revision)
        # The nested shared-memory probe may write Python bytecode. Only remove
        # generated caches for installed modules inside this disposable prefix.
        for cached in prefix.rglob('__pycache__/*.pyc'):
            source = cached.parent.parent / (cached.name.split('.')[0] + '.py')
            require(source.is_file() and not cached.is_symlink(), 'unexpected bytecode')
            cached.unlink()
        for directory in prefix.rglob('__pycache__'):
            directory.rmdir()
        require(before == invoke('verify-installed', *install_args), 'changed installation')
        return dict(schema='ailig.external-conformance/0.1', status='passed', installation=before,
                    coverage=coverage, python=platform.python_version(), smoke=smoke,
                    conformance=suite, native=native)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.package, args.sha256, args.revision), sort_keys=True, indent=2))
