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
        root = Path(os.environ['SystemRoot'] if windows else '/usr/lib').resolve()
        origins = {}
        for path in paths:
            # Windows reports extended-length paths. Compare normalized host paths.
            resolved = Path(str(path).removeprefix(chr(92) * 2 + '?' + chr(92))).resolve(strict=True)
            relative = resolved.relative_to(root)
            key = path.name.lower()
            if key in origins:
                raise ValueError('ambiguous loader basename')
            origins[key] = dict(path=relative.as_posix(), sha256=bundle._sha(resolved.read_bytes()))
        return origins


def provenance(prefix, target, rows):
    """Resolve the archive identifiers from both linkers against the build inputs."""
    rust = Path(subprocess.check_output(
        ['rustc', '--print', 'target-libdir', '--target', target], text=True).strip())
    deps = Path('ailig/validator-rs/target') / target / 'release/deps'
    cargo = json.loads((prefix / 'metadata/third-party-cargo.json').read_bytes())
    packages = {item['name'].replace('-', '_'): item for item in cargo['packages']}
    result = {}
    for name in sorted({item for row in rows.values() for item in row['components']}):
        if name.endswith('.o'):
            path = Path(subprocess.check_output(['cc', '-print-file-name=' + name], text=True).strip()).resolve()
            package = ('libgcc-' + subprocess.check_output(['cc', '-dumpversion'], text=True).strip()
                       + '-dev') if name.startswith(('crtbegin', 'crtend')) else 'libc6-dev'
            query = subprocess.run(['dpkg-query', '-W', '-f=${Version}', package],
                                   capture_output=True, text=True)
            if query.returncode:
                # Stripped development images may omit the dpkg database.
                command = ['getconf', 'GNU_LIBC_VERSION'] if package == 'libc6-dev' else ['cc', '-dumpfullversion']
                version = 'host toolchain: ' + subprocess.check_output(command, text=True).strip()
            else:
                version = query.stdout
            notice = Path('/usr/share/doc') / package / 'copyright'
            record = dict(source=package, version=version, notice_sha256=bundle._sha(notice.read_bytes()))
        elif name.lower() in ('libcmt', 'libucrt', 'libvcruntime'):
            paths = [Path(folder) / (name + '.lib') for folder in os.environ['LIB'].split(';') if folder]
            path = next(p for p in paths if p.is_file())
            version = next(part for part in path.parts if re.fullmatch(r'\d+(?:\.\d+){2,}', part))
            record = dict(source='Windows SDK' if name.lower() == 'libucrt' else 'MSVC',
                          version=version, notice='Microsoft build tools terms; distribution review pending')
        else:
            archive = name.removesuffix('.rlib') + '.rlib'
            path = rust / archive
            if path.is_file():
                record = dict(source='rust-std', version='1.99.0', notice='metadata/rust/COPYRIGHT-library.html')
            else:
                path = deps / archive
                crate = archive.removeprefix('lib').rsplit('-', 1)[0]
                if crate == 'ailig_validator':
                    record = dict(source='AILIG', version='0.1.0', notice='LICENSE')
                else:
                    item = packages[crate]
                    record = dict(source=item['source'], package=item['name'], version=item['version'],
                                  license=item['license_expression'], notice=item['texts'][0]['path'])
        result[name] = dict(record, sha256=bundle._sha(path.read_bytes()))
    return result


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
                components=provenance(prefix, target, rows),
                rustc=subprocess.check_output(['rustc', '-Vv'], text=True).strip(), tools=rows)


def validate(report, closure, members):
    if (report['schema'] != 'ailig.runtime-review/0.1' or set(report['tools']) != set(TOOLS)
            or not report['rustc'].startswith('rustc 1.99.0 ')
            or any(report[key] != closure[key] for key in ('target', 'source_revision', 'package_sha256'))):
        raise ValueError('invalid runtime review identity')
    suffix = '.exe' if 'windows' in closure['target'] else ''
    expected = {item for row in report['tools'].values() for item in row['components']}
    if set(report['components']) != expected:
        raise ValueError('incomplete linker input inventory')
    for record in report['components'].values():
        if (not record['source'] or not record['version'] or not re.fullmatch('[0-9a-f]{64}', record['sha256'])
                or not (record.get('notice') or record.get('notice_sha256'))):
            raise ValueError('missing component provenance')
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
        for lib, origin in row['loaded'].items():
            digest = origin['sha256']
            location = Path(origin['path'])
            if location.is_absolute() or '..' in location.parts or location.name.lower() != lib:
                raise ValueError('invalid load location')
            if not re.fullmatch('[0-9a-f]{64}', digest) or known.get(lib, digest) != digest:
                raise ValueError('runtime library hash mismatch')
        extra[name] = sorted(set(row['loaded']) - known.keys())
    return dict(static_inputs=len(expected), compiler=report['rustc'].splitlines()[0], additional_loads=extra)
