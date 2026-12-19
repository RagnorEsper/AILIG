"""Bounded independent native-float campaign, separate from rational arithmetic.

The oracle is compiled from conformance/native_float_oracle_0_4.rs and imports
no AILIG arithmetic. Results are evidence for the tested host, not all targets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import random
import re
import subprocess

from ailig import soft_float_0_4 as fp
from ailig.soft_float_program_0_4 import execute
from ailig.canonical import canonical_bytes, canonical_hash


def cases(seed: int = 20261028, random_per_width: int = 5000) -> list[tuple[int, str, str, str]]:
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2**64 - 1:
        raise ValueError('seed must be a u64')
    if isinstance(random_per_width, bool) or not isinstance(random_per_width, int) or not 0 <= random_per_width <= 10000:
        raise ValueError('random cases per width must be 0..10000')
    rng = random.Random(seed)
    result = []
    for width in (32, 64):
        fraction, exponent = (23, 8) if width == 32 else (52, 11)
        infinity = ((1 << exponent) - 1) << fraction
        edges = [0, 1, 1 << fraction, (1 << fraction) - 1, infinity - 1, infinity, infinity | (1 << (fraction - 1))]
        edges += [value | (1 << (width - 1)) for value in edges[:-1]]
        def canonical(raw):
            return infinity | (1 << (fraction - 1)) if raw & infinity == infinity and raw & ((1 << fraction) - 1) else raw
        for op in ('add', 'sub', 'mul', 'div'):
            for left in edges:
                for right in edges:
                    result.append((width, op, f'{left:0{width//4}x}', f'{right:0{width//4}x}'))
        for _ in range(random_per_width):
            left, right = canonical(rng.getrandbits(width)), canonical(rng.getrandbits(width))
            result.append((width, rng.choice(('add', 'sub', 'mul', 'div')), f'{left:0{width//4}x}', f'{right:0{width//4}x}'))
    return result


def campaign(oracle: Path, rational_binary: Path, *, source_revision: str, seed: int = 20261028, random_per_width: int = 5000) -> dict:
    if not isinstance(source_revision, str) or not re.fullmatch('[0-9a-f]{40}', source_revision):
        raise ValueError('exact source revision required')
    inputs = cases(seed, random_per_width)
    content = ''.join(f'{width} {op} {left} {right}\n' for width, op, left, right in inputs).encode('ascii')
    native = subprocess.run([str(oracle.resolve())], input=content, capture_output=True, check=True, timeout=30)
    expected = native.stdout.decode('ascii').splitlines()
    if len(expected) != len(inputs):
        raise ValueError('native oracle output count differs')
    for index, ((width, op, left, right), wanted) in enumerate(zip(inputs, expected, strict=True)):
        actual = fp.binary(width, op, left, right)
        if actual != wanted:
            raise ValueError(f'Python/native mismatch at case {index}: {width} {op} {left} {right}: {actual} != {wanted}')
    batches = 0
    for width in (32, 64):
        indices = [i for i, item in enumerate(inputs) if item[0] == width]
        for start in range(0, len(indices), 32):
            batch = indices[start:start+32]
            arguments, operations = {}, []
            for j, index in enumerate(batch):
                _, op, left, right = inputs[index]
                arguments[f'a{j}'] = {'bits': left}
                arguments[f'b{j}'] = {'bits': right}
                operations.append({'id': f'r{j}', 'op': f'float.soft.{op}', 'inputs': [f'a{j}', f'b{j}']})
            program = {'schema': 'ailig.soft-float-program/0.4', 'mode': 'reproducible-soft', 'width': width, 'arguments': arguments, 'operations': operations, 'result': operations[-1]['id']}
            native_rational = subprocess.run([str(rational_binary.resolve())], input=canonical_bytes(program), capture_output=True, check=True, timeout=30)
            receipt = json.loads(native_rational.stdout)
            if canonical_bytes(receipt) != canonical_bytes(execute(program)):
                raise ValueError(f'Python/Rust receipt mismatch at width {width}, batch {batches}')
            for item, index in zip(receipt['trace'], batch, strict=True):
                if item['value']['bits'] != expected[index]:
                    raise ValueError(f'Rust/native mismatch at case {index}')
            batches += 1
    unsigned = {'schema': 'ailig.native-float-campaign/0.4', 'seed': seed, 'cases': len(inputs), 'rational_batches': batches, 'platform': platform.system(), 'machine': platform.machine(), 'oracle': 'native f32/f64 with canonical NaN in the default process rounding environment', 'input_sha256': hashlib.sha256(content).hexdigest(), 'oracle_output_sha256': hashlib.sha256(native.stdout).hexdigest(), 'python_rational': 'passed', 'rust_rational': 'passed', 'source_revision': source_revision, 'read_only': True}
    return {**unsigned, 'report_sha256': canonical_hash(unsigned)}


def expected_vectors(path: Path, rational_binary: Path) -> dict:
    raw = path.read_bytes()
    vectors = json.loads(raw)
    if not isinstance(vectors, list) or len(vectors) != 28:
        raise ValueError('expected the fixed 28-vector corpus')
    for index, vector in enumerate(vectors):
        program = {'schema': 'ailig.soft-float-program/0.4', 'mode': 'reproducible-soft', 'width': vector['width'], 'arguments': {'a': {'bits': vector['left']}, 'b': {'bits': vector['right']}}, 'operations': [{'id': 'answer', 'op': 'float.soft.' + vector['op'], 'inputs': ['a', 'b']}], 'result': 'answer'}
        reference = execute(program)
        if reference['result'] != {'bits': vector['expected']}:
            raise ValueError(f'Python expected-vector mismatch {index}')
        process = subprocess.run([str(rational_binary.resolve())], input=canonical_bytes(program), capture_output=True, check=True, timeout=30)
        if canonical_bytes(json.loads(process.stdout)) != canonical_bytes(reference):
            raise ValueError(f'Rust expected-vector mismatch {index}')
    return {'status': 'passed', 'cases': len(vectors), 'corpus_sha256': hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oracle', required=True, type=Path)
    parser.add_argument('--rational-binary', required=True, type=Path)
    parser.add_argument('--source-revision', required=True)
    parser.add_argument('--random-per-width', default=5000, type=int)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = campaign(args.oracle, args.rational_binary, source_revision=args.source_revision, random_per_width=args.random_per_width)
    content = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        args.output.write_text(content, encoding='utf-8', newline='\n')
    print(content, end='')


if __name__ == '__main__':
    main()
