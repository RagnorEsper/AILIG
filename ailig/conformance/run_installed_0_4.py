"""Run installed reference conformance from a verified private installation."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import subprocess
import tempfile


def check_batch(expected, transactions):
    if not isinstance(transactions, list) or len(expected) != len(transactions):
        raise ValueError('incomplete transaction batch')
    for (entry, digest), tx in zip(expected.items(), transactions):
        raw = json.dumps(tx, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                         allow_nan=False).encode()
        if tx['entrypoint'] != entry or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f'transaction mismatch: {entry}')


def integer_campaign(prefix):
    vectors = json.loads((prefix / 'conformance/installed_integers_0_3.json').read_bytes())
    binary = prefix / 'bin' / ('ailig-validator.exe' if os.name == 'nt' else 'ailig-validator')
    seen = set()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'args.json').write_bytes(b'[]')
        (root / 'limits.json').write_bytes(json.dumps(vectors['limits']).encode())
        for batch in vectors['batches']:
            expected = batch['expected']
            if not expected or seen.intersection(expected):
                raise ValueError('empty or repeated integer cases')
            seen.update(expected)
            (root / 'integer.ailig').write_bytes(batch['source'].encode())
            (root / 'entries.json').write_bytes(json.dumps(list(expected)).encode())
            raw = subprocess.check_output([
                binary, 'run-g-structured-transactions-0.3', 'integer.ailig', 'integer.ailig',
                'entries.json', 'args.json', 'limits.json'], cwd=root, timeout=30)
            check_batch(expected, json.loads(raw))
    if len(seen) != 181 or vectors['schema'] != 'ailig.installed-integers/0.3':
        raise ValueError('incomplete integer conformance suite')
    return dict(cases=len(seen), vectors_sha256=vectors['vectors_sha256'], status='passed')


def typed_campaign(prefix):
    vectors = json.loads((prefix / 'conformance/installed_types_0_3.json').read_bytes())
    if vectors['schema'] != 'ailig.installed-types/0.3' or len(vectors['cases']) != 70:
        raise ValueError('incomplete typed conformance suite')
    binary = prefix / 'bin' / ('ailig-validator.exe' if os.name == 'nt' else 'ailig-validator')
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'limits.json').write_bytes(json.dumps(vectors['limits']).encode())
        for name, case in vectors['cases'].items():
            (root / 'typed.ailig').write_bytes(case['source'].encode())
            (root / 'args.json').write_bytes(json.dumps(case['arguments']).encode())
            raw = subprocess.check_output([
                binary, 'run-g-structured-transaction-0.3', 'typed.ailig', 'typed.ailig',
                case['entry'], 'args.json', 'limits.json'], cwd=root, timeout=30)
            try:
                check_batch({case['entry']: case['digest']}, [json.loads(raw)])
            except ValueError as exc:
                raise ValueError(f'typed transaction mismatch: {name}') from exc
    return dict(cases=len(vectors['cases']), status='passed')


def memory_campaign(prefix):
    vectors = json.loads((prefix / 'conformance/installed_memory_0_4.json').read_bytes())
    if vectors['schema'] != 'ailig.installed-memory/0.4' or len(vectors['cases']) != 45:
        raise ValueError('incomplete memory suite')
    binary = prefix / 'bin' / ('ailig.exe' if os.name == 'nt' else 'ailig')
    rejected = 0
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'program.json'
        for name, case in vectors['cases'].items():
            model = name.split('/')[0]
            program = json.loads((prefix / f"examples/m5_{case['example']}.json").read_bytes())
            steps = case['path']
            if steps:
                node = program
                for key in steps[:-1]:
                    node = node[key]
                node[steps[-1]] = case['value']
            raw = json.dumps(program, sort_keys=True, separators=(',', ':')).encode()
            if hashlib.sha256(raw).hexdigest() != case['input_sha256']:
                raise ValueError(f'memory input mismatch: {name}')
            path.write_bytes(raw)
            process = subprocess.run([binary, f'simulate-{model}-0.1', path],
                                     cwd=directory, timeout=30, capture_output=True)
            result = json.loads(process.stdout or process.stderr)
            if case['receipt'] is None:
                if process.returncode != 2 or result.get('valid') is not False or not result.get('error'):
                    raise ValueError(f'expected rejection: {name}')
                rejected += 1
            else:
                receipt = json.dumps(result, sort_keys=True, separators=(',', ':')).encode()
                if process.returncode or hashlib.sha256(receipt).hexdigest() != case['receipt']:
                    raise ValueError(f'memory receipt mismatch: {name}')
    if rejected != 20:
        raise ValueError('incomplete rejection coverage')
    return dict(cases=45, rejected=rejected, status='passed')


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode()


def altered_receipts(original):
    yield 'hash', dict(original, receipt_sha256='0' * 64)
    for label in ('artifact', 'result', 'read-only', 'extra'):
        changed = json.loads(canonical(original))
        del changed['receipt_sha256']
        if label == 'artifact':
            changed['artifact_sha256'] = '0' * 64
        elif label == 'result':
            changed['kernel_outcome']['receipt']['result']['value'] = 0
        elif label == 'read-only':
            changed['read_only'] = True
        else:
            changed['extra'] = True
        changed['receipt_sha256'] = hashlib.sha256(canonical(changed)).hexdigest()
        yield label, changed


def effect_campaign(prefix):
    binary = prefix / 'bin' / ('ailig.exe' if os.name == 'nt' else 'ailig')
    passed = []
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        root, state = work / 'root', work / 'state'
        root.mkdir()
        state.mkdir()
        source = root / 'input.txt'
        source.write_bytes(b'hello')
        target = root / 'result.txt'
        record = work / 'receipt.json'

        def invoke(family, label, *args, reject=False):
            process = subprocess.run([binary, 'hosted-' + family, *args], cwd=work,
                                     capture_output=True, timeout=30)
            result = json.loads(process.stdout or process.stderr)
            if process.returncode != (2 if reject else 0) or (
                    reject and (result.get('valid') is not False or not result.get('error'))):
                raise ValueError(f'unexpected effect response: {family}/{label}')
            passed.append(family + '/' + label)
            return result

        for stem, family, grants in (
            ('clock', 'clock', ['--allow-clock', 'timer', 'a' * 32]),
            ('file', 'files', ['--allow-read', 'workspace', root, 'b' * 32]),
            ('create', 'create', ['--approve-create', 'workspace', root, state, 'c' * 32, 'd' * 32]),
        ):
            artifact, arguments, replay = [
                prefix / f'examples/hosted_{stem}_{part}_0_4.json'
                for part in ('artifact', 'arguments', 'replay')]
            original = json.loads(replay.read_bytes())
            if canonical(invoke(family, 'fixed', 'replay', artifact, replay)) != canonical(original):
                raise ValueError('fixed replay differs')
            for label, changed in altered_receipts(original):
                record.write_bytes(canonical(changed))
                invoke(family, label, 'replay', artifact, record, reject=True)
            invoke(family, 'missing', 'run', artifact, arguments, reject=True)
            denied = invoke(family, 'wrong', 'run', artifact, arguments, grants[0], 'other',
                            *grants[2:], reject=stem == 'create')
            if stem != 'create' and (denied['status'] != 'failed' or denied['observations'] != []
                    or denied['terminal_failure']['code'] != 'authority_denied'
                    or denied['kernel_outcome'] is not None):
                raise ValueError('denied operation produced an observation or kernel outcome')
            if target.exists() or any(state.iterdir()) or source.read_bytes() != b'hello':
                raise ValueError('unexpected filesystem change before approval')
            live = invoke(family, 'approved', 'run', artifact, arguments, *grants)
            if live['status'] != original['status']:
                raise ValueError('approved operation failed')
            if stem == 'file':
                if live['kernel_outcome']['receipt']['result']['value'] != 5:
                    raise ValueError('wrong file length')
                source.unlink()
            if stem == 'create':
                if target.read_bytes() != b'hello!':
                    raise ValueError('unexpected created content')
                target.write_bytes(b'preserve')
                conflict = invoke(family, 'conflict', 'run', artifact, arguments,
                                  *grants[:-2], 'e' * 32, 'f' * 32)
                if conflict['status'] != 'conflict' or target.read_bytes() != b'preserve':
                    raise ValueError('create overwrote an existing file')
                target.unlink()
            record.write_bytes(canonical(live))
            if canonical(invoke(family, 'captured', 'replay', artifact, record)) != canonical(live):
                raise ValueError('captured replay differs')
            if target.exists() or (stem == 'file' and source.exists()):
                raise ValueError('replay changed filesystem')
            if stem == 'file':
                source.write_bytes(b'hello')
    return dict(status='passed', cases=len(passed), checks=passed)


def main():
    prefix = Path(sys.argv[1]).resolve(strict=True)
    if (prefix / 'manifest.json').stat().st_size > 512 * 1024:
        raise ValueError('installed manifest exceeds limit')
    manifest = json.loads((prefix / 'manifest.json').read_text(encoding='utf-8'))
    if not isinstance(manifest['files'], list) or not 1 <= len(manifest['files']) <= 2048:
        raise ValueError('installed inventory exceeds limit')
    for item in manifest['files']:
        name = item['path']
        parts = PurePosixPath(name)
        if not re.fullmatch(r'[A-Za-z0-9_./-]+', name) or parts.is_absolute() or any(p in ('', '.', '..') for p in name.split('/')):
            raise ValueError('invalid installed file path')
        path = prefix.joinpath(*parts.parts)
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(prefix):
            raise ValueError('installed file escapes private prefix')
        if not isinstance(item['bytes'], int) or not 0 <= item['bytes'] <= 64 * 1024**2 or path.stat().st_size != item['bytes']:
            raise ValueError('installed file size mismatch')
        raw = path.read_bytes()
        if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
            raise ValueError('installed file integrity mismatch')
    # The script is launched as a file in an isolated child process: only this
    # explicitly bundled reference package supplies AILIG imports.
    sys.path.insert(0, str(prefix / 'reference'))
    from ailig.float_native_differential_0_4 import campaign, expected_vectors
    suffix = '.exe' if os.name == 'nt' else ''
    rational = prefix / 'bin' / ('ailig-float' + suffix)
    result = {'schema': 'ailig.installed-numeric-conformance/0.4', 'source_revision': manifest['source_revision'], 'expected_vectors': expected_vectors(prefix / 'conformance/soft_float_candidate_0_4.json', rational)}
    oracle = prefix / 'conformance' / ('native-float-oracle' + suffix)
    if oracle.is_file():
        result['native_campaign'] = campaign(oracle, rational, source_revision=manifest['source_revision'])
    result['integers'] = integer_campaign(prefix)
    result['types'] = typed_campaign(prefix)
    result['memory'] = memory_campaign(prefix)
    result['effects'] = effect_campaign(prefix)
    if manifest['target'] == 'x86_64-unknown-linux-gnu':
        result['shared'] = json.loads(subprocess.check_output(
            [sys.executable, '-E', '-S', '-m', 'ailig.installed_shared_0_4'], cwd=prefix, timeout=30))
    result['status'] = 'passed'
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
