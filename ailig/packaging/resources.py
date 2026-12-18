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


def ledger(count):
    """Unroll a balance update with a threshold, two fees and a join per item."""
    lines = ['ailig 0.3', 'module structured.app', 'profile pure',
             'export fn main() -> i64', '  block entry()',
             '    let start:i64 = 0', '    jump item0(start)']
    balance = 0
    for i in range(count):
        amount = (17 * i + 5) % 23
        balance += amount
        balance -= 1 if balance < 40 else 13
        lines.extend([
            f'  block item{i}(balance:i64)',
            f'    let amount:i64 = {amount}',
            '    let subtotal:i64 = i64.add.checked balance amount',
            '    let threshold:i64 = 40',
            '    let small:bool = i64.lt subtotal threshold',
            f'    branch small then low{i}(subtotal) else high{i}(subtotal)',
        ])
        for label, fee in [('low', 1), ('high', 13)]:
            lines.extend([
                f'  block {label}{i}(value:i64)',
                f'    let fee:i64 = {fee}',
                '    let net:i64 = i64.sub.checked value fee',
                f'    jump item{i+1}(net)',
            ])
    lines.extend([f'  block item{count}(total:i64)', '    return total', 'end'])
    return ('\n'.join(lines) + '\n').encode(), balance



def workload(helper, binary, project, source, expected):
    artifact = project / 'build/ailig-runtime.json'
    subprocess.run([binary, 'structured', 'new', project], check=True, stdout=subprocess.DEVNULL, timeout=30)
    path = project / 'src/main.ailig'
    if source is not None:
        path.write_bytes(source)
        subprocess.run([binary, 'structured', 'seal', project], check=True,
                       stdout=subprocess.DEVNULL, timeout=30)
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
                              lambda b: json.loads(b)['value'] == expected)
    return dict(source_sha256=bundle._sha(path.read_bytes()), expected=expected,
                artifact_sha256=hashes.pop(), artifact_bytes=(project / 'app.json').stat().st_size,
                measurements=results)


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
        baseline = workload(helper, binary, project, None, 42)
        results = baseline['measurements']
        scaled = {}
        for count in (8, 32, 64):
            scaled[str(count)] = workload(helper, binary, Path(tmp) / str(count), *ledger(count))

        def observe(path):
            results['elf'] = measure(helper, [path], lambda b: b == b'', expected=42)

        entry = '    movq $1, %rdi\n    movq $42, %rsi\n    call ailig_entry\n    movq %rax, %rdi\n'
        fixture = bundle._native_fixture(prefix, 'm4_stack_u64.ailig', entry, (b'(%rsp)',), observe=observe)
        cpu = next(line.split(':', 1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                   if line.startswith('model name'))
        return dict(schema='ailig.resources/0.2', cpu_model=cpu, source_revision=revision, package_sha256=digest,
                    kernel=platform.release(), libc=list(platform.libc_ver()), measurements=results,
                    artifact_sha256=baseline['artifact_sha256'], ledger=scaled,
                    elf_sha256=fixture['executable_sha256'])


def compare(previous, current):
    """Return candidate/baseline ratios only for matching ledger inputs."""
    for key in ('schema', 'kernel', 'libc', 'cpu_model'):
        if previous[key] != current[key]:
            raise ValueError(f'incompatible profile: {key}')
    ratios = {}
    for count in ('8', '32', '64'):
        left = previous['ledger'][count]
        right = current['ledger'][count]
        source, expected = ledger(int(count))
        for case in (left, right):
            if case['source_sha256'] != bundle._sha(source) or case['expected'] != expected:
                raise ValueError('different ledger workload')
        row = {'artifact_bytes': right['artifact_bytes'] / left['artifact_bytes']}
        for op in ('check', 'build', 'exec'):
            old, new = (case['measurements'][op] for case in (left, right))
            for measurement in (old, new):
                samples = measurement['samples']
                if len(samples) != 7:
                    raise ValueError('incomplete measurements')
                times = [x['wall_ns'] for x in samples]
                peaks = [x['peak_rss_kib'] for x in samples if x['peak_rss_kib'] is not None]
                if (any(type(x) is not int or x <= 0 for x in times + peaks)
                        or measurement['median_wall_ns'] != statistics.median(times)
                        or measurement['max_rss_kib'] != max(peaks, default=None)):
                    raise ValueError('inconsistent measurements')
            row[op] = {}
            for field in ('median_wall_ns', 'max_rss_kib'):
                a, b = old[field], new[field]
                row[op][field] = b / a if a and b else None
        ratios[count] = row
    return dict(baseline_sha256=previous['package_sha256'], ratios=ratios)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    report = profile(args.package, args.sha256, args.revision)
    if args.baseline:
        report['comparison'] = compare(json.loads(args.baseline.read_bytes()), report)
    print(json.dumps(report, indent=2))
