"""Cross-check CI reports and inspect direct binary imports without running the ZIP."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from ailig import toolchain_bundle_0_4 as bundle


def check_report(report, schema):
    unsigned = dict(report)
    digest = unsigned.pop('report_sha256', None)
    if unsigned.get('schema') != schema or bundle._sha(bundle._json(unsigned)) != digest:
        raise ValueError('invalid report digest or schema')


def imports(path, windows):
    output = subprocess.check_output(['objdump', '-p', str(path)], text=True,
                                     env=dict(os.environ, LC_ALL='C'), timeout=30)
    fmt = 'pei-x86-64' if windows else 'elf64-x86-64'
    pattern = r'DLL Name:\s+(\S+)' if windows else r'NEEDED\s+(\S+)'
    libraries = sorted(set(re.findall(pattern, output)))
    if 'file format ' + fmt not in output or not libraries:
        raise ValueError('unexpected executable format or missing imports')
    result = dict(libraries=libraries, format=fmt)
    if not windows:
        versions = re.findall(r'\bGLIBC_([0-9.]+)', output)
        result['highest_glibc_symbol'] = max(versions, key=lambda v: tuple(map(int, v.split('.'))))
    return result


def inspect(package, report, revision, target):
    check_report(report, 'ailig.package-audit/0.1')
    proof = report['independence']
    check_report(proof, 'ailig.independence/0.1')
    windows = 'windows' in target
    if (report['host'] != ('Windows' if windows else 'Linux') or report['runs'] != 2
            or proof['target'] != target or proof['source_revision'] != revision
            or proof['status'] != 'passed' or proof['result'] != 42):
        raise ValueError('unexpected audit outcome or build')
    digest = report['package_sha256']
    with tempfile.TemporaryDirectory() as directory:
        prefix = Path(directory) / 'installed'
        manifest = bundle.install(package, prefix, digest)
        if manifest['source_revision'] != revision or manifest['target'] != target:
            raise ValueError('unexpected package identity')
        suffix = '.exe' if windows else ''
        binaries = {name: prefix / 'bin' / (name + suffix) for name in bundle.BINARIES}
        identities = {name: bundle._sha(binaries[name].read_bytes())
                      for name in ('ailig', 'ailig-graph')}
        if identities != proof['binaries']:
            raise ValueError('audited binaries differ from package')
        binaries['native-float-oracle'] = prefix / 'conformance' / ('native-float-oracle' + suffix)
        dependencies = {name: imports(path, windows) for name, path in binaries.items()}
    return dict(audit=report, direct_imports=dependencies)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--target', required=True, choices=bundle.TARGETS)
    args = parser.parse_args()
    result = inspect(args.package, json.loads(args.report.read_bytes()), args.revision, args.target)
    print(json.dumps(result, indent=2, sort_keys=True))
