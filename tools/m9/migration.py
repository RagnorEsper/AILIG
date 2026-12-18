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


def edited_project(work, project, tools, count, source):
    """Edit with the candidate and reopen the resealed project with the older CLI."""
    old, new = tools
    changed = 73 + count
    token = b'let answer:i64 = 42'
    balance = 0
    if count:
        _, balance = ledger(count)
        token = f'let adjustment:i64 = {42 - balance}'.encode()
    require(source.count(token) == 1, 'unexpected project template')
    replacement = token.split(b'=')[0] + b'= ' + str(changed - balance).encode()
    (project / 'src/main.ailig').write_bytes(source.replace(token, replacement))
    require(run(new, work, 'structured', 'check', project, code=2)['valid'] is False,
            'stale seal accepted')
    run(new, work, 'structured', 'seal', project)
    for tool in (new, old):
        require(run(tool, work, 'structured', 'check', project)['valid'], 'new seal unreadable')
        tests = run(tool, work, 'structured', 'test', project, code=1)
        result = tests['results'][0]
        require(tests['passed'] is False and result['expected']['value'] == 42
                and result['observed']['value'] == changed, 'regression undetected')
    run(new, work, 'structured', 'build', project)
    artifact = work / 'edited.json'
    (project / 'build/ailig-runtime.json').replace(artifact)
    return artifact, changed


def rejection_checks(work, tools, artifact):
    original = json.loads(artifact.read_bytes())
    damaged = work / 'invalid.json'
    for key, value in [('artifact_sha256', '0' * 64), ('schema', 'ailig.unsupported/99')]:
        damaged.write_bytes(bundle._json({**original, key: value}))
        for tool in tools:
            response = run(tool, work, 'exec', damaged, '[]', code=2)
            require(response['valid'] is False and response.get('error'), 'invalid artifact accepted')
    for tool in tools:
        response = run(tool, work, 'exec', artifact, '[1]')
        require(response['status'] == 'failed' and response['failure']['code'] == 'invalid_arguments',
                'unexpected argument outcome')
    return 3 * len(tools)


def exercise(work, tools, count, export=None):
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
            edited, changed = edited_project(work, project, tools, count, snapshot[0])
        shutil.rmtree(project)
    require((source.read_bytes(), manifest.read_bytes()) == snapshot, 'original changed')
    shutil.rmtree(original)
    hashes = [bundle._sha(path.read_bytes()) for path in artifacts]
    require(hashes[0] == hashes[2], 'rollback changed the artifact')
    for binary in tools:
        for artifact in artifacts:
            outcome = run(binary, work, 'exec', artifact, '[]')
            require(outcome['status'] == 'succeeded' and outcome['value'] == expected, 'execution mismatch')
    for binary in tools:
        outcome = run(binary, work, 'exec', edited, '[]')
        require(outcome['status'] == 'succeeded' and outcome['value'] == changed,
                'edited artifact returned stale output')
    if export is not None:
        for path in [*artifacts, edited]:
            shutil.copyfile(path, export / f'{count}-{path.name}')
    return dict(edited_value=changed, edited_sha256=bundle._sha(edited.read_bytes()),
                edited_executions=len(tools), rejected=rejection_checks(work, tools, edited),
                expected=expected, source_sha256=bundle._sha(snapshot[0]), artifact_sha256=hashes,
                byte_identical=len(set(hashes)) == 1, executions=len(tools) * len(artifacts))


def rehearse(packages, export=None):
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
        if export is not None:
            export.mkdir()
        cases = {}
        for count in (0, 8, 32, 64):
            directory = root / f'case {count}'
            directory.mkdir()
            cases[str(count)] = exercise(directory, tools, count, export)
        for index, (package, digest) in enumerate(packages):
            require(dict(bundle.verify_installed(package, root / str(index), digest),
                         cli_sha256=bundle._sha(tools[index].read_bytes())) == identities[index],
                    'installation changed')
        return dict(schema='ailig.migration/0.2', packages=identities, cases=cases, status='passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--baseline-sha256', required=True)
    parser.add_argument('--candidate-sha256', required=True)
    parser.add_argument('--export', type=Path)
    args = parser.parse_args()
    print(json.dumps(rehearse([(args.baseline, args.baseline_sha256),
                               (args.candidate, args.candidate_sha256)], args.export), indent=2, sort_keys=True))
