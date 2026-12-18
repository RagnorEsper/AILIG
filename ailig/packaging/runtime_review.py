"""M9 linker inputs and loader observations for installed native programs."""
import ctypes
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from ailig import toolchain_bundle_0_4 as bundle

TOOLS = (*bundle.BINARIES, 'native-float-oracle')


def link_flag(directory, name):
    path = Path(directory) / (name + '.map')
    return 'link-arg=' + ('/MAP:' if os.name == 'nt' else '-Wl,-Map,') + str(path)


def components(text, windows):
    # MSVC displays Lib:Object, lld/ELF displays archive(member).
    if windows:
        found = re.findall(r'\s([\w.+-]+):[^\s:]+\.(?:obj|o)\s*$', text, re.M | re.I)
    else:
        found = re.findall(r'([\w.+-]+\.(?:rlib|a))\(', text)
        found += re.findall(r'/(\w*crt\w*\.o):', text)
    if not any(re.match(r'(?:lib)?std-', x) for x in found):
        raise ValueError('missing Rust standard library in map')
    return sorted(set(found))


def windows_loads(process):
    """Observe DLL load events only for our own x64 test child."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    event = ctypes.create_string_buffer(256)
    paths = set()
    while True:
        if not kernel.WaitForDebugEvent(event, 30000):
            raise ctypes.WinError(ctypes.get_last_error())
        code, pid, tid = (ctypes.c_uint32.from_buffer(event, i).value for i in (0, 4, 8))
        # The x64 DEBUG_EVENT union starts at offset 16.
        disposition = 0x10002
        if code == 1 and ctypes.c_uint32.from_buffer(event, 16).value != 0x80000003:
            disposition = 0x80010001
        if code in (3, 6):
            handle = ctypes.c_void_p.from_buffer(event, 16)
            if handle.value:
                try:
                    if code == 6:
                        buf = ctypes.create_unicode_buffer(32768)
                        size = kernel.GetFinalPathNameByHandleW(handle, buf, len(buf), 0)
                        if not 0 < size < len(buf):
                            raise ctypes.WinError(ctypes.get_last_error())
                        paths.add(Path(buf.value))
                finally:
                    kernel.CloseHandle(handle)
            elif code == 6:
                raise ValueError('missing DLL event handle')
        if not kernel.ContinueDebugEvent(pid, tid, disposition):
            raise ctypes.WinError(ctypes.get_last_error())
        if code == 5:
            return paths


def observe(argv, data):
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as stdin:
        stdin.write(data)
        stdin.seek(0)
        windows = os.name == 'nt'
        env = dict(os.environ)
        if not windows:
            env.update(LD_DEBUG='libs', LD_DEBUG_OUTPUT=str(Path(tmp) / 'loader'))
        with subprocess.Popen(argv, cwd=tmp, stdin=stdin, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, env=env, creationflags=2 if windows else 0) as p:
            try:
                if windows:
                    paths = windows_loads(p)
                if p.wait(timeout=30):
                    raise ValueError(f'probe failed: {argv[0]} ({p.returncode})')
                if not windows:
                    log = (Path(tmp) / f'loader.{p.pid}').read_text()
                    paths = {Path(x) for x in re.findall(r'calling init: (\S+)', log)}
            except BaseException:
                p.kill()
                raise
        if not paths:
            raise ValueError('empty loader trace')
        return {path.name.lower(): bundle._sha(path.read_bytes()) for path in paths}


def review(prefix, directory, closure):
    target = closure['target']
    windows = os.name == 'nt'
    suffix = '.exe' if windows else ''
    example = prefix / 'examples/calculator_add.ailig'
    graph = dict(command='diagnose', source=example.read_text(), source_name='main.ailig')
    floats = dict(schema='ailig.soft-float-program/0.4', mode='reproducible-soft', width=32,
                  arguments=dict(a=dict(bits='3fc00000'), b=dict(bits='40000000')),
                  operations=[dict(id='sum', op='float.soft.add', inputs=['a', 'b'])], result='sum')
    inputs = {'ailig-graph': bundle._json(graph), 'ailig-float': bundle._json(floats),
              'native-float-oracle': b'32 add 3fc00000 40000000\n'}
    rows = {}
    for name in TOOLS:
        folder = 'conformance' if name == 'native-float-oracle' else 'bin'
        binary = prefix / folder / (name + suffix)
        raw = (directory / (name + '.map')).read_bytes()
        args = [binary] if name in inputs else [binary, 'check', example]
        rows[name] = dict(binary_sha256=bundle._sha(binary.read_bytes()), map_sha256=bundle._sha(raw),
                          components=components(raw.decode(errors='replace'), windows),
                          loaded=observe(args, inputs.get(name, b'')))
    return dict(schema='ailig.runtime-review/0.1', target=target,
                package_sha256=closure['package_sha256'], source_revision=closure['source_revision'],
                rustc=subprocess.check_output(['rustc', '-Vv'], text=True).strip(), tools=rows)


def validate(report, closure, members):
    if (report['schema'] != 'ailig.runtime-review/0.1' or set(report['tools']) != set(TOOLS)
            or not report['rustc'].startswith('rustc 1.99.0 ')
            or any(report[key] != closure[key] for key in ('target', 'source_revision', 'package_sha256'))):
        raise ValueError('invalid runtime review identity')
    suffix = '.exe' if 'windows' in closure['target'] else ''
    extra = {}
    for name, row in report['tools'].items():
        folder = 'conformance' if name == 'native-float-oracle' else 'bin'
        if (row['binary_sha256'] != members[f'{folder}/{name}{suffix}']
                or not re.fullmatch('[0-9a-f]{64}', row['map_sha256'])
                or not row['components'] or not row['loaded']):
            raise ValueError('incomplete runtime review')
        pending = set(closure['roots'][name])
        seen, known = set(), {}
        while pending:
            lib = pending.pop()
            node = closure['nodes'][lib]
            known[node['file'].lower()] = node['sha256']
            seen.add(lib)
            pending.update(set(node['imports']) - seen)
        if not set(known).intersection(row['loaded']):
            raise ValueError('no expected system libraries observed')
        for lib, digest in row['loaded'].items():
            if not re.fullmatch('[0-9a-f]{64}', digest) or known.get(lib, digest) != digest:
                raise ValueError('runtime library hash mismatch')
        extra[name] = sorted(set(row['loaded']) - known.keys())
    return dict(compiler=report['rustc'].splitlines()[0], additional_loads=extra)
