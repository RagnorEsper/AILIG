"""Execute the other host's structured artifacts against recorded content hashes."""
import argparse
import json
from pathlib import Path
import platform
import tempfile

from tools.m9.migration import bundle, require, run

LINUX = 'x86_64-unknown-linux-gnu'
WINDOWS = 'x86_64-pc-windows-msvc'
ROOT = Path(__file__).resolve().parents[2] / 'docs/m9/a50f52f'


def inventory(directory, cases):
    expected = {}
    for count, case in cases.items():
        for stage, digest in zip(('baseline', 'upgrade', 'rollback'), case['artifact_sha256'], strict=True):
            expected[f'{count}-{stage}.json'] = digest, case['expected']
        expected[f'{count}-edited.json'] = case['edited_sha256'], case['edited_value']
    require({p.name for p in directory.iterdir()} == set(expected), 'incomplete or extra artifacts')
    for name, (digest, _) in expected.items():
        path = directory / name
        require(not path.is_symlink() and path.is_file() and bundle._sha(path.read_bytes()) == digest,
                f'artifact differs: {name}')
    return expected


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
            response = run(binary, work, 'exec', (artifacts / name).resolve(), '[]')
            require(response['status'] == 'succeeded' and response['value'] == value, name)
            results[name] = dict(sha256=sha, value=value)
        bundle.verify_installed(package, prefix, digest)
    return dict(schema='ailig.portable-replay/0.1', source=source, target=target,
                package_sha256=digest, results=results, status='passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('package', type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.directory, args.package), indent=2, sort_keys=True))
