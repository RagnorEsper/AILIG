"""Trace ordinary load-time imports on the two native M9 build hosts."""
import ctypes
import os
from pathlib import Path
import platform
import re
import subprocess

from ailig import toolchain_bundle_0_4 as bundle


def dependencies(path, windows):
    if windows:
        tool = Path(os.environ['ProgramFiles']) / 'LLVM/bin/llvm-readobj.exe'
        out = subprocess.check_output([str(tool), '--coff-imports', str(path)], timeout=30)
        text = out.decode('utf-8', errors='replace')
        # DelayImport blocks do not describe ordinary load-time edges.
        names = re.findall(r'^Import \{\s+Name: (\S+)', text, re.M)
        if 'Format: COFF-x86-64' not in text or text.count('\nImport {') != len(names):
            raise ValueError('unexpected COFF import table')
        return sorted({name.lower() for name in names})
    out = subprocess.check_output(['objdump', '-p', str(path)], text=True,
                                  env=dict(os.environ, LC_ALL='C'), timeout=30)
    if 'file format elf64-x86-64' not in out or re.search(r'^\s*(?:RPATH|RUNPATH)\s', out, re.M):
        raise ValueError('unexpected ELF format or search path')
    return sorted(set(re.findall(r'^\s*NEEDED\s+(\S+)', out, re.M)))


def resolve(name, windows):
    if not re.fullmatch(r'[A-Za-z0-9_+.-]+', name):
        raise ValueError('invalid library name')
    if windows:
        root = Path(os.environ['SystemRoot']) / 'System32'
        path = root / name
        if name.startswith(('api-ms-', 'ext-ms-')):
            module = ctypes.WinDLL(name, winmode=0x800)
            buf = ctypes.create_unicode_buffer(32768)
            length = ctypes.windll.kernel32.GetModuleFileNameW(
                ctypes.c_void_p(module._handle), buf, len(buf))
            if not 0 < length < len(buf):
                raise ValueError('unresolved API contract')
            path = Path(buf.value)
    else:
        root = Path('/lib/x86_64-linux-gnu')
        path = root / name
    path = path.resolve(strict=True)
    if path.parent != root.resolve() or not path.is_file():
        raise ValueError('unexpected system library location')
    return path


def trace(prefix, target, revision, digest):
    windows = os.name == 'nt'
    suffix = '.exe' if windows else ''
    paths = {n: prefix / 'bin' / (n + suffix) for n in bundle.BINARIES}
    paths['native-float-oracle'] = prefix / 'conformance' / ('native-float-oracle' + suffix)
    roots = {n: dependencies(p, windows) for n, p in paths.items()}
    pending = {lib for row in roots.values() for lib in row}
    nodes = {}
    while pending:
        lib = pending.pop()
        path = resolve(lib, windows)
        imports = dependencies(path, windows)
        nodes[lib] = dict(file=path.name.lower() if windows else path.name,
                          sha256=bundle._sha(path.read_bytes()), imports=imports)
        pending.update(set(imports) - nodes.keys())
    return dict(schema='ailig.runtime-closure/0.1', target=target, source_revision=revision,
                package_sha256=digest, host=platform.platform(), roots=roots, nodes=nodes)


def validate(report, target, revision, digest, direct):
    if (report['schema'], report['target'], report['source_revision'], report['package_sha256']) != (
            'ailig.runtime-closure/0.1', target, revision, digest):
        raise ValueError('wrong runtime closure identity')
    windows = 'windows' in target
    expected = {k: sorted({n.lower() if windows else n for n in v['libraries']})
                for k, v in direct.items()}
    if report['roots'] != expected or not report['host'].startswith('Windows-' if windows else 'Linux-'):
        raise ValueError('wrong runtime closure roots or host')
    nodes = report['nodes']
    pending = {lib for row in expected.values() for lib in row}
    seen = set()
    while pending:
        lib = pending.pop()
        node = nodes.get(lib)
        if not node or not re.fullmatch('[0-9a-f]{64}', node['sha256']):
            raise ValueError('missing runtime library or hash')
        if not re.fullmatch(r'[A-Za-z0-9_+.-]+', node['file']):
            raise ValueError('invalid runtime filename')
        seen.add(lib)
        pending.update(set(node['imports']) - seen)
    if seen != set(nodes):
        raise ValueError('unreachable runtime library')
    return dict(host=report['host'], libraries=len({n['file'] for n in nodes.values()}),
                imports=len(nodes))
