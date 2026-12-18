"""Rehearse upgrade and rollback using two independently pinned experimental ZIPs."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

from ailig import toolchain_bundle_0_4 as bundle
from ailig.packaging.resources import ledger


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def run(binary, work, *args, code=0):
    result = subprocess.run([binary, *args], cwd=work, capture_output=True, timeout=60,
                            env=dict(os.environ, PATH='', PYTHONPATH=''))
    require(result.returncode == code, f'{binary.name} {args[0]} exited {result.returncode}')
    return json.loads(result.stdout or result.stderr)


def exercise(work, tools, count):
    original = work / 'original'
    old, new = tools
    require(run(old, work, 'structured', 'new', original)['created'], 'creation failed')
    source = original / 'src/main.ailig'
    manifest = original / 'ailig-project.json'
    expected = 42
    if count:
        data, balance = ledger(count)
        # Preserve the sealed test contract while exercising a larger graph.
        correction = (f"    let adjustment:i64 = {expected - balance}\n"
                      "    let answer:i64 = i64.add.checked total adjustment\n"
                      "    return answer").encode()
        source.write_bytes(data.replace(b"    return total", correction))
        run(old, work, 'structured', 'seal', original)
    snapshot = (source.read_bytes(), manifest.read_bytes())
    artifacts = []
    for stage, binary in [('baseline', old), ('upgrade', new), ('rollback', old)]:
        project = work / stage
        shutil.copytree(original, project)
        require(run(binary, work, 'structured', 'check', project)['valid'], stage)
        tests = run(binary, work, 'structured', 'test', project)
        require(tests['passed'] and tests['results'][0]['observed']['value'] == expected, stage)
        run(binary, work, 'structured', 'build', project)
        artifact = work / (stage + '.json')
        (project / 'build/ailig-runtime.json').replace(artifact)
        artifacts.append(artifact)
        require(((project / 'src/main.ailig').read_bytes(),
                 (project / manifest.name).read_bytes()) == snapshot, 'project inputs changed')
        if stage == 'upgrade':
            (project / 'src/main.ailig').write_bytes(snapshot[0] + b'\n')
            require(run(binary, work, 'structured', 'check', project, code=2)['valid'] is False,
                    'stale seal accepted')
        shutil.rmtree(project)
    require((source.read_bytes(), manifest.read_bytes()) == snapshot, 'original changed')
    shutil.rmtree(original)
    hashes = [bundle._sha(path.read_bytes()) for path in artifacts]
    require(hashes[0] == hashes[2], 'rollback changed the artifact')
    for binary in tools:
        for artifact in artifacts:
            outcome = run(binary, work, 'exec', artifact, '[]')
            require(outcome['status'] == 'succeeded' and outcome['value'] == expected, 'execution mismatch')
    return dict(expected=expected, source_sha256=bundle._sha(snapshot[0]), artifact_sha256=hashes,
                byte_identical=len(set(hashes)) == 1, executions=len(tools) * len(artifacts))


def rehearse(packages):
    require(len(packages) == 2 and packages[0][1] != packages[1][1], 'two distinct packages required')
    windows = platform.system() == 'Windows'
    target = 'x86_64-pc-windows-msvc' if windows else 'x86_64-unknown-linux-gnu'
    require(platform.system() in ('Windows', 'Linux') and platform.machine().lower() in ('amd64', 'x86_64'),
            'unsupported host')
    with tempfile.TemporaryDirectory(prefix='ailig migration ') as tmp:
        root = Path(tmp)
        tools, identities = [], []
        for index, (package, digest) in enumerate(packages):
            prefix = root / str(index)
            bundle.install(package, prefix, digest)
            identity = bundle.verify_installed(package, prefix, digest)
            require(identity['target'] == target, 'wrong target')
            identities.append(identity)
            tools.append(prefix / 'bin' / ('ailig.exe' if windows else 'ailig'))
            identity["cli_sha256"] = bundle._sha(tools[-1].read_bytes())
        require(identities[0]['source_revision'] != identities[1]['source_revision'], 'same revision')
        cases = {}
        for count in (0, 8, 32, 64):
            directory = root / f'case {count}'
            directory.mkdir()
            cases[str(count)] = exercise(directory, tools, count)
        for index, (package, digest) in enumerate(packages):
            require(dict(bundle.verify_installed(package, root / str(index), digest),
                         cli_sha256=bundle._sha(tools[index].read_bytes())) == identities[index],
                    'installation changed')
        return dict(schema='ailig.migration/0.1', packages=identities, cases=cases, status='passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--baseline-sha256', required=True)
    parser.add_argument('--candidate-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(rehearse([(args.baseline, args.baseline_sha256),
                               (args.candidate, args.candidate_sha256)]), indent=2, sort_keys=True))
