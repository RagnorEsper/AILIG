"""Execute the other host's structured artifacts against recorded content hashes."""
import argparse
import json
from pathlib import Path
import platform
import re
import tempfile

from tools.m9.migration import bundle, require, run

LINUX = 'x86_64-unknown-linux-gnu'
WINDOWS = 'x86_64-pc-windows-msvc'
ROOT = Path(__file__).resolve().parents[2] / 'docs/m9/a50f52f'


def expected_files(cases):
    expected = {}
    for count, case in cases.items():
        for stage, digest in zip(('baseline', 'upgrade', 'rollback'), case['artifact_sha256'], strict=True):
            expected[f'{count}-{stage}.json'] = digest, case['expected']
        expected[f'{count}-edited.json'] = case['edited_sha256'], case['edited_value']
    return expected


def inventory(directory, cases):
    expected = expected_files(cases)
    require({p.name for p in directory.iterdir()} == set(expected), 'incomplete or extra artifacts')
    for name, (digest, _) in expected.items():
        path = directory / name
        require(not path.is_symlink() and path.is_file() and bundle._sha(path.read_bytes()) == digest,
                f'artifact differs: {name}')
    return expected


def verify_pair(success, failure, value):
    require(success['status'] == 'succeeded' and type(success['value']) is int
            and success['value'] == value, 'unexpected execution result')
    require(failure['status'] == 'failed' and failure['failure']['code'] == 'invalid_arguments'
            and failure['failure']['phase'] == 'arguments' and 'value' not in failure,
            'wrong rejection')
    for field in ('artifact_sha256', 'linked_sha256', 'outcome_sha256'):
        for response in (success, failure):
            require(re.fullmatch('[0-9a-f]{64}', response[field]), 'invalid execution hash')
    for field in ('artifact_sha256', 'linked_sha256'):
        require(success[field] == failure[field], 'different execution identities')
    require(success['outcome_sha256'] != failure['outcome_sha256'], 'outcome collision')


def compare_reports(reports):
    reference = json.loads((ROOT / 'edited-linux.json').read_bytes())
    windows = json.loads((ROOT / 'migration-windows-c1a7f35.json').read_bytes())
    packages = {LINUX: reference['packages'][1], WINDOWS: windows['packages'][1]}
    require(len(reports) == 2 and {r['target'] for r in reports} == set(packages),
            'two distinct targets required')
    for report in reports:
        target = report['target']
        require(report['source'] == (WINDOWS if target == LINUX else LINUX)
                and report['status'] == 'passed' and report['schema'] == 'ailig.portable-replay/0.2'
                and report['package_sha256'] == packages[target]['package_sha256'],
                'unexpected transfer identity')
        expected = expected_files(reference['cases'])
        require(set(report['results']) == set(expected), 'missing or extra result')
        for name, (digest, value) in expected.items():
            row = report['results'][name]
            require(row['sha256'] == digest, 'wrong input hash')
            verify_pair(row['success'], row['failure'], value)
    rows = reports[0]['results']
    require(rows == reports[1]['results'], 'platform outcomes differ')
    return dict(schema='ailig.portable-comparison/0.1', status='passed',
                artifacts=len(rows), executions=4 * len(rows),
                results_sha256=bundle._sha(bundle._json(rows)))


def replay(directory, package):
    windows = platform.system() == 'Windows'
    target, source = (WINDOWS, LINUX) if windows else (LINUX, WINDOWS)
    require(platform.system() in ('Linux', 'Windows') and platform.machine().lower() in ('x86_64', 'amd64'),
            'unsupported host')
    reference = json.loads((ROOT / 'edited-linux.json').read_bytes())
    origin = json.loads((directory / 'migration.json').read_bytes())
    require(origin['cases'] == reference['cases'] and origin['status'] == 'passed'
            and origin['schema'] == reference['schema'], 'migration results differ')
    linux = reference['packages']
    win = json.loads((ROOT / 'migration-windows-c1a7f35.json').read_bytes())['packages']
    require(origin['packages'] == (linux if windows else win), 'unexpected source packages')
    identity = (win if windows else linux)[1]
    artifacts = directory / 'artifacts'
    expected = inventory(artifacts, reference['cases'])
    with tempfile.TemporaryDirectory(prefix='ailig transfer ') as tmp:
        work = Path(tmp)
        prefix = work / 'tools'
        digest = identity['package_sha256']
        bundle.install(package, prefix, digest)
        binary = prefix / 'bin' / ('ailig.exe' if windows else 'ailig')
        require(bundle._sha(binary.read_bytes()) == identity['cli_sha256'], 'wrong destination CLI')
        results = {}
        for name, (sha, value) in expected.items():
            path = (artifacts / name).resolve()
            payload = json.loads(path.read_bytes())
            success = run(binary, work, 'exec', path, '[]')
            failure = run(binary, work, 'exec', path, '[1]')
            verify_pair(success, failure, value)
            require(success['artifact_sha256'] == payload['artifact_sha256']
                    and success['linked_sha256'] == payload['linked']['linked_sha256'],
                    'execution differs from artifact')
            results[name] = dict(sha256=sha, success=success, failure=failure)
        bundle.verify_installed(package, prefix, digest)
    return dict(schema='ailig.portable-replay/0.2', source=source, target=target,
                package_sha256=digest, results=results, status='passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('package', type=Path, nargs='?')
    parser.add_argument('--compare', action='store_true')
    args = parser.parse_args()
    if args.compare:
        result = compare_reports([json.loads(path.read_bytes())
                                  for path in args.directory.glob('replay-*/replay.json')])
    elif args.package:
        result = replay(args.directory, args.package)
    else:
        parser.error('package required for replay')
    print(json.dumps(result, indent=2, sort_keys=True))
