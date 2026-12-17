"""Linux process measurements for a verified AILIG package and emitted ELF."""
import argparse
import json
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile

from ailig import toolchain_bundle_0_4 as bundle


def measure(helper, argv, validate, expected=0, repeats=7):
    samples = []
    for i in range(repeats + 1):
        process = subprocess.run([helper, *argv], env={'PATH': '', 'LC_ALL': 'C'},
                                 capture_output=True, timeout=30)
        if process.returncode != expected or not validate(process.stdout):
            raise ValueError('resource probe returned an unexpected result')
        sample = json.loads(process.stderr)
        if sample['peak_rss_kib'] == 0:
            sample['peak_rss_kib'] = None
        if i:
            samples.append(sample)
    return dict(samples=samples, median_wall_ns=statistics.median(x['wall_ns'] for x in samples),
                max_rss_kib=max((x['peak_rss_kib'] for x in samples if x['peak_rss_kib']), default=None))


def profile(package, digest, revision):
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('requires Linux x86_64')
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / 'prefix'
        manifest = bundle.install(package, prefix, digest)
        if manifest['target'] != 'x86_64-unknown-linux-gnu' or manifest['source_revision'] != revision:
            raise ValueError('unexpected build')
        helper = Path(tmp) / 'measure'
        subprocess.run(['cc', '-O2', '-Wall', '-Werror', Path(__file__).with_name('measure_linux.c'),
                        '-o', helper], check=True, timeout=30)
        binary = prefix / 'bin/ailig'
        project = Path(tmp) / 'demo'
        artifact = project / 'build/ailig-runtime.json'
        subprocess.run([binary, 'structured', 'new', project], check=True, stdout=subprocess.DEVNULL, timeout=30)
        results = {}
        results['check'] = measure(helper, [binary, 'structured', 'check', project],
                                   lambda b: json.loads(b)['valid'] is True)
        hashes = set()

        def verify_build(raw):
            hashes.add(json.loads(raw)['artifact_sha256'])
            valid = hashes == {json.loads(artifact.read_bytes())['artifact_sha256']}
            artifact.rename(project / 'app.json')
            return valid

        results['build'] = measure(helper, [binary, 'structured', 'build', project], verify_build)
        results['exec'] = measure(helper, [binary, 'exec', project / 'app.json', '[]'],
                                  lambda b: json.loads(b)['value'] == 42)

        def observe(path):
            results['elf'] = measure(helper, [path], lambda b: b == b'', expected=42)

        entry = '    movq $1, %rdi\n    movq $42, %rsi\n    call ailig_entry\n    movq %rax, %rdi\n'
        fixture = bundle._native_fixture(prefix, 'm4_stack_u64.ailig', entry, (b'(%rsp)',), observe=observe)
        return dict(schema='ailig.resources/0.1', source_revision=revision, package_sha256=digest,
                    kernel=platform.release(), libc=platform.libc_ver(), measurements=results,
                    artifact_sha256=hashes.pop(), elf_sha256=fixture['executable_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--revision', required=True)
    args = parser.parse_args()
    print(json.dumps(profile(args.package, args.sha256, args.revision), indent=2))
