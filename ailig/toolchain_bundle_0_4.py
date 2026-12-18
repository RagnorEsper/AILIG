"""Deterministic local toolchain bundle and stdlib-only integrity/installation CLI.

This is an experimental local package, not a signed or promoted public release.
ZIP reproducibility here is for identical input bytes in the same zlib runtime.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import platform
import stat
import subprocess
import sys
import tempfile
import zipfile

BINARIES=('ailig','ailig-validator','ailig-float','ailig-graph')
REFERENCE_FILES=('__init__.py','canonical.py','soft_float_0_4.py','soft_float_program_0_4.py','float_native_differential_0_4.py')
TARGETS=('x86_64-pc-windows-gnu','x86_64-pc-windows-msvc','x86_64-unknown-linux-gnu')
MAX_FILE=64*1024**2
MAX_TOTAL=256*1024**2
INSTALL_TEXT='''AILIG local experimental toolchain

This package is not Developer Preview or a signed public release. Inspect the
manifest for its exact source revision, target and checksums. Checksums provide
integrity against your expected package hash; they are not publisher identity.
The Rust crate declares Apache-2.0 in Cargo.toml. Public redistribution still
requires the project's provenance/license review and dependency notices.

Python 3.10+ supports bundle verification, installation and smoke tests.
The native binaries do not require Python or the development checkout.

Verify: python bundle.py verify PACKAGE.zip --sha256 EXPECTED_SHA256
Install into a new private directory:
  python bundle.py install PACKAGE.zip PREFIX --sha256 EXPECTED_SHA256
Check a clean installation using a trusted external copy of bundle.py:
  python -I bundle.py verify-installed PACKAGE.zip PREFIX --sha256 EXPECTED_SHA256
This reads the installed files without executing them. Stop writers first.
Extra files (including Python caches), missing files, changed contents, links
and changed POSIX payload permissions fail the check. Keep projects outside
PREFIX. For upgrades, install into a separate directory, verify, run the
lifecycle test and rebuild your projects from source. Keep the old directory
for rollback. Do not overlay packages or assume cross-version artifact support.
Verify the isolated native project lifecycle: python PREFIX/bundle.py independence PREFIX
Test installed binaries: python PREFIX/bundle.py smoke PREFIX
bin/ailig-graph accepts audit_projection, verify_projection, diagnose and verify_diagnostics on JSON stdin.
Linux x86-64 Python projection from PREFIX: python -m ailig.audit_projection
Run independent numeric conformance: python PREFIX/bundle.py conformance PREFIX
Linux x86-64 fixed repair benchmark from PREFIX: python -m ailig.cfg_benchmark_0_5 --check --measure
Linux x86-64 local model evaluation from PREFIX: python -m ailig.cfg_model_eval_0_5 --check --measure
Linux x86-64 native compiler smoke (GNU binutils and cc required):
  python PREFIX/bundle.py native-smoke PREFIX
From PREFIX, run python -m ailig.backends.x86_64_scalar_0_1 --help.
From PREFIX, use python -m ailig.freestanding_0_1 --help for build, inspect and smoke.

Run PREFIX/bin/ailig (ailig.exe on Windows). Commands: new DIR, check DIR,
test DIR, fmt --check DIR, build DIR. The default project uses the stable
bootstrap project format. Structured projects: ailig structured new DIR, then
structured check/test/build DIR or structured run DIR "[]". After source edits,
use structured seal DIR, test and build again. Run build/ailig-runtime.json with
ailig exec ARTIFACT "[]" without source/store. These pure structured programs
remain experimental. Hosted clock: hosted-clock check ARTIFACT; replay ARTIFACT
RECEIPT; run ARTIFACT ARGUMENTS --allow-clock CAPABILITY EPOCH_HEX32. Example
JSON files are under examples/hosted_clock_*_0_4.json. Clock imports require
explicit host authority; replay grants no authority and performs no I/O.
Read-only files: hosted-files check/replay/run with --allow-read CAP ROOT EPOCH.
Examples: examples/hosted_file_*_0_4.json and examples/hosted_file_root/input.txt.
The filesystem root is configured by the host, retained by handle, never granted
by the program. Explicit operator create-new: hosted-create check/replay/run;
run requires --approve-create CAP ROOT PRIVATE_STATE SESSION_HEX32 NONCE_HEX32.
Examples: examples/hosted_create_*_0_4.json. Existing targets are never replaced.
This is not automatic guest consent. A persistent serve-approved provider can
execute one already approved intent; its guest wire cannot issue approval or
change paths/arguments. See spec/HOSTED_FILE_CREATE_ABI_0_4.md. Flow 0.5 sequences
clock, read, approved creation, direct child processes and connected TCP.
Bindings must exactly match the declared imports. The Flow CLI grants only
clock and read. Signed approval, completion audit and recovery require the
embedded Rust host with private state. Its TCP policy permits loopback only.
Persistent charges count imports. Physical disk quotas remain outside scope.
See spec/HOSTED_CAPABILITY_ABI_0_5.md and spec/AILIG_M7_PROTECTED_HOST_0_5.md.
Low-level float/graph tools and contracts are included.

This installer does not edit PATH, registry, services or system settings. Its
destination must be a new directory in a parent controlled by the caller.
It never overwrites an existing installation. On an OS write error, a partial
new directory may remain for inspection. No automatic recursive cleanup occurs.
'''


def _json(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
def _sha(data):return hashlib.sha256(data).hexdigest()


def _unique_members(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate manifest member')
        result[key]=value
    return result


def _path(name):
    if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_./-]+',name) or name.startswith('/') or any(p in ('','..','.') for p in name.split('/')) or PurePosixPath(name).as_posix()!=name:
        raise ValueError('invalid portable bundle path')
    reserved={'con','prn','aux','nul'}|{f'{prefix}{n}' for prefix in ('com','lpt') for n in range(1,10)}
    if any(part.endswith('.') or part.split('.')[0].lower() in reserved for part in name.split('/')):
        raise ValueError('reserved portable bundle path')
    return name


def create_bundle(repository:Path,binary_dir:Path,output:Path,*,target:str,revision:str,version:str='0.1.0-local',oracle_binary:Path|None=None):
    if target not in TARGETS or not re.fullmatch(r'[0-9a-f]{40}',revision) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?',version):
        raise ValueError('invalid bundle target/revision/version')
    repository=repository.resolve();binary_dir=binary_dir.resolve()
    suffix='.exe' if 'windows' in target else ''
    inputs={f'bin/{name}{suffix}':binary_dir/f'{name}{suffix}' for name in BINARIES}
    for name in ('m5_device_trace.json', 'm5_mmu.json', 'm5_platform.json', 'm5_shared_tasks.json', 'm5_shared_tso.json', 'm5_shared_bindings.json', 'm5_shared_dynamic.json', 'm5_dma_trace.json', 'm5_dma_irq.json', 'm5_dma_queues.json'):
        inputs['examples/' + name] = repository / 'ailig/examples' / name
    inputs['conformance/graph_repairs_0_5.json'] = repository / 'ailig/conformance/graph_repairs_0_5.json'
    inputs['bundle.py']=repository/'ailig/toolchain_bundle_0_4.py'
    inputs['examples/memory_owned_stack.program.json']=repository/'ailig/examples/memory_owned_stack.program.json'
    for name in REFERENCE_FILES:inputs[f'reference/ailig/{name}']=repository/'ailig'/name
    for name in ('installed_memory_0_4.json','installed_types_0_3.json','installed_integers_0_3.json','soft_float_candidate_0_4.json','native_float_oracle_0_4.rs','run_installed_0_4.py'):
        inputs[f'conformance/{name}']=repository/'ailig/conformance'/name
    if oracle_binary is not None:inputs[f'conformance/native-float-oracle{suffix}']=oracle_binary
    for folder,pattern in [('schemas','*.json'),('examples','*.ailig'),('examples','*.flow'),('spec','*.md')]:
        for path in sorted((repository/'ailig'/folder).glob(pattern)):
            inputs[f'{folder}/{path.name}']=path
    for name in ('artifact','arguments','replay'):
        path=repository/'ailig/examples'/f'hosted_clock_{name}_0_4.json'
        inputs[f'examples/{path.name}']=path
    for name in ('artifact','arguments','replay'):
        path=repository/'ailig/examples'/f'hosted_file_{name}_0_4.json'
        inputs[f'examples/{path.name}']=path
    inputs['examples/hosted_file_root/input.txt']=repository/'ailig/examples/hosted_file_root/input.txt'
    for name in ('artifact','arguments','replay'):
        path=repository/'ailig/examples'/f'hosted_create_{name}_0_4.json'
        inputs[f'examples/{path.name}']=path
    for name in ('artifact','arguments','request','response'):
        path=repository/'ailig/examples'/f'hosted_create_provider_{name}_0_4.json'
        inputs[f'examples/{path.name}']=path
    if target == 'x86_64-unknown-linux-gnu':
        inputs['metadata/ailig_m3_aggregate_call.s'] = repository / 'docs/fixtures/ailig_m3_aggregate_call.s'
        inputs['ailig/audit_projection.py'] = repository / 'tools/m8/projection.py'
        for path in sorted((repository / 'ailig').glob('*.py')):
            inputs[f'ailig/{path.name}'] = path
        for name in ('backends/x86_64_scalar_0_1.py', 'spec/OPERATION_REGISTRY_0_1.json', 'evidence/cfg_benchmark_0_5.json', 'evidence/cfg_model_eval_0_5.json'):
            inputs[f'ailig/{name}'] = repository / 'ailig' / name
        inputs['metadata/ailig_m3_target_abi_0_1.json'] = (
            repository / 'docs/fixtures/ailig_m3_target_abi_0_1.json'
        )
    inputs['metadata/Cargo.toml']=repository/'ailig/validator-rs/Cargo.toml'
    inputs['metadata/Cargo.lock']=repository/'ailig/validator-rs/Cargo.lock'
    payload={'INSTALL.txt':INSTALL_TEXT.encode()}
    for name,path in sorted(inputs.items()):
        _path(name);metadata=path.lstat()
        if not stat.S_ISREG(metadata.st_mode) or getattr(metadata,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0) or metadata.st_size>MAX_FILE:
            raise ValueError(f'input must be a bounded regular file: {path}')
        payload[name]=path.read_bytes()
    if sum(map(len,payload.values()))>MAX_TOTAL:raise ValueError('bundle size limit exceeded')
    executable=lambda name:name.startswith('bin/') or name in ('conformance/native-float-oracle','conformance/native-float-oracle.exe')
    files=[{'path':name,'sha256':_sha(data),'bytes':len(data),'mode':493 if executable(name) else 420} for name,data in sorted(payload.items())]
    manifest={'schema':'ailig.local-toolchain-bundle/0.4','status':'local-experimental','version':version,'target':target,'source_revision':revision,'files':files}
    payload['manifest.json']=_json(manifest)
    if len({name.casefold() for name in payload})!=len(payload):raise ValueError('case-colliding portable bundle paths')
    output=output.absolute()
    # Exclusive creation is deliberate: never replace a user's existing package.
    with output.open('xb') as raw:
        with zipfile.ZipFile(raw,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
            for name,data in sorted(payload.items()):
                info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
                info.create_system=3
                info.external_attr=(stat.S_IFREG|(493 if executable(name) else 420))<<16
                info.compress_type=zipfile.ZIP_DEFLATED
                archive.writestr(info,data,compresslevel=9)
    return {'path':str(output),'sha256':_sha(output.read_bytes()),'manifest':manifest}


def _verified(archive):
    entries=archive.infolist();names=[i.filename for i in entries]
    if not 1<=len(entries)<=2048 or len(names)!=len(set(names)) or 'manifest.json' not in names:
        raise ValueError('bundle entries invalid')
    if len({name.casefold() for name in names})!=len(names):raise ValueError('case-colliding portable bundle paths')
    total=0
    for info in entries:
        _path(info.filename)
        if info.is_dir() or stat.S_IFMT(info.external_attr>>16)!=stat.S_IFREG or info.file_size>MAX_FILE:
            raise ValueError('bundle requires bounded regular files')
        total+=info.file_size
    if total>MAX_TOTAL:raise ValueError('bundle size limit exceeded')
    if archive.getinfo('manifest.json').file_size>512*1024:raise ValueError('manifest limit exceeded')
    manifest=json.loads(archive.read('manifest.json'),object_pairs_hook=_unique_members)
    if not isinstance(manifest,dict) or set(manifest)!={'schema','status','version','target','source_revision','files'} or manifest['schema']!='ailig.local-toolchain-bundle/0.4' or manifest['status']!='local-experimental' or manifest['target'] not in TARGETS or not isinstance(manifest['source_revision'],str) or not re.fullmatch('[0-9a-f]{40}',manifest['source_revision']) or not isinstance(manifest['version'],str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?',manifest['version']):
        raise ValueError('bundle manifest invalid')
    files=manifest['files']
    if not isinstance(files,list) or not files:raise ValueError('bundle file inventory invalid')
    seen=[]
    for item in files:
        if not isinstance(item,dict) or set(item)!={'path','sha256','bytes','mode'}:raise ValueError('bundle file members invalid')
        name=_path(item['path']);seen.append(name)
        if name=='manifest.json':raise ValueError('manifest cannot list itself')
        if item['mode'] not in (420,493) or not isinstance(item['bytes'],int) or isinstance(item['bytes'],bool) or not isinstance(item['sha256'],str) or not re.fullmatch('[0-9a-f]{64}',item['sha256']):
            raise ValueError('bundle file metadata invalid')
        if name not in names or archive.getinfo(name).file_size!=item['bytes'] or _sha(archive.read(name))!=item['sha256']:
            raise ValueError('bundle file integrity mismatch')
        if stat.S_IMODE(archive.getinfo(name).external_attr>>16)!=item['mode']:raise ValueError('bundle mode mismatch')
    if seen!=sorted(set(seen)) or set(seen)|{'manifest.json'}!=set(names):raise ValueError('bundle inventory mismatch')
    suffix='.exe' if 'windows' in manifest['target'] else ''
    if not {f'bin/{n}{suffix}' for n in BINARIES}<=set(seen):raise ValueError('missing toolchain executable')
    return manifest


def verify(package:Path,expected_sha256:str):
    if not isinstance(expected_sha256,str) or not re.fullmatch('[0-9a-f]{64}',expected_sha256):raise ValueError('expected SHA-256 required')
    if package.stat().st_size>MAX_TOTAL or _sha(package.read_bytes())!=expected_sha256:raise ValueError('package SHA-256 mismatch')
    with zipfile.ZipFile(package) as archive:return _verified(archive)


def install(package:Path,prefix:Path,expected_sha256:str):
    manifest=verify(package,expected_sha256)
    if prefix.exists() or prefix.is_symlink():raise FileExistsError('installation prefix already exists')
    parent=prefix.absolute().parent.resolve(strict=True)
    prefix=parent/prefix.name
    # A new private directory gives us ownership of every child path written.
    # Reopen/revalidate before creating it so changing an input cannot bypass hashes.
    with zipfile.ZipFile(package) as archive:
        if _verified(archive)!=manifest:raise ValueError('package changed during installation')
        prefix.mkdir(exist_ok=False)
        for item in manifest['files']:
            path=prefix.joinpath(*PurePosixPath(item['path']).parts)
            path.parent.mkdir(parents=True,exist_ok=True)
            data=archive.read(item['path'])
            if len(data)!=item['bytes'] or _sha(data)!=item['sha256']:raise ValueError('package changed during installation')
            with path.open('xb') as output:output.write(data)
            path.chmod(item['mode'])
        with (prefix/'manifest.json').open('xb') as output:output.write(_json(manifest))
    return {'installed':str(prefix),'target':manifest['target'],'source_revision':manifest['source_revision']}


def verify_installed(package: Path, prefix: Path, digest: str):
    """Compare a quiescent installation with an externally pinned ZIP, without running it."""
    manifest = verify(package, digest)
    expected = {item['path']: item for item in manifest['files']}
    raw = _json(manifest)
    expected['manifest.json'] = dict(bytes=len(raw), sha256=_sha(raw))
    directories = {parent.as_posix() for name in expected for parent in PurePosixPath(name).parents}
    pending = [prefix]
    seen = set()
    while pending:
        path = pending.pop()
        name = path.relative_to(prefix).as_posix()
        metadata = path.lstat()
        if stat.S_ISLNK(metadata.st_mode) or getattr(metadata, 'st_file_attributes', 0) & 0x400:
            raise ValueError(f'linked installation path: {name}')
        if name in directories:
            if not stat.S_ISDIR(metadata.st_mode):
                raise ValueError(f'expected directory: {name}')
            pending.extend(path.iterdir())
            continue
        item = expected.get(name)
        if not item or not stat.S_ISREG(metadata.st_mode):
            raise ValueError(f'unexpected installation entry: {name}')
        if metadata.st_size != item['bytes'] or _sha(path.read_bytes()) != item['sha256']:
            raise ValueError(f'changed installation file: {name}')
        if os.name == 'posix' and 'mode' in item and stat.S_IMODE(metadata.st_mode) != item['mode']:
            raise ValueError(f'changed installation permissions: {name}')
        seen.add(name)
    missing = expected.keys() - seen
    if missing:
        raise ValueError(f'missing installation file: {min(missing)}')
    return dict(status='passed', files=len(seen), package_sha256=digest,
                source_revision=manifest['source_revision'], target=manifest['target'])


def _repair_smoke(vectors, invoke):
    expected = {
        'first': 'examples-passed', 'retry': 'examples-passed',
        'no-match': 'abstained', 'denied': 'abstained',
        'ambiguous': 'examples-passed', 'linked': 'examples-passed',
        'consumer-veto': 'abstained',
    }
    if vectors.get('schema') != 'ailig.repair-vectors/0.5' or set(vectors['tasks']) != set(expected):
        raise ValueError('invalid repair inventory')
    hashes = {}
    for name, status in expected.items():
        vector = vectors['tasks'][name]
        req = vector['request']
        linked = name in ('linked', 'consumer-veto')
        if req['command'] != ('repair_linked' if linked else 'repair_cfg'):
            raise ValueError('wrong repair command')
        report = invoke(req)
        unsigned = {k: v for k, v in report.items() if k != 'report_sha256'}
        digest = _sha(_json(unsigned))
        if (digest != report.get('report_sha256') or digest != vector['report_sha256']
                or report.get('status') != status or ('result' in report) != (status == 'examples-passed')):
            raise ValueError(f'repair result differs for {name}')
        verify = 'verify_linked_repair' if linked else 'verify_cfg_repair'
        if _json(invoke(dict(req, command=verify, report=report))) != _json(report):
            raise ValueError(f'repair replay differs for {name}')
        if 'result' in report:
            patch = req['candidates'][len(report['attempts']) - 1]
            edit = dict(req, command='apply_linked' if linked else 'apply_cfg', patch=patch)
            del edit['cases'], edit['candidates']
            if _json(invoke(edit)) != _json(report['result']):
                raise ValueError(f'edit differs for {name}')
        hashes[name] = digest
    return hashes


def independence(prefix: Path):
    """Run a project lifecycle with only the two installed native CLIs on PATH."""
    prefix = prefix.resolve(strict=True)
    manifest = json.loads((prefix / 'manifest.json').read_bytes())
    suffix = '.exe' if os.name == 'nt' else ''
    target = manifest['target']
    if target not in TARGETS or ('windows' in target) != (os.name == 'nt'):
        raise ValueError('incompatible package target')
    inventory = {row['path']: row for row in manifest['files']}
    identities = {}
    with tempfile.TemporaryDirectory(prefix='ailig-m9-') as temp:
        work = Path(temp)
        tools = work / 'native'
        tools.mkdir()
        for name in ('ailig', 'ailig-graph'):
            filename = name + suffix
            key = 'bin/' + filename
            data = (prefix / key).read_bytes()
            if _sha(data) != inventory[key]['sha256']:
                raise ValueError(f'installed binary differs: {key}')
            tool = tools / filename
            tool.write_bytes(data)
            tool.chmod(0o755)
            identities[name] = _sha(data)
        env = {'PATH': str(tools), 'HOME': str(work), 'TMPDIR': str(work),
               'TEMP': str(work), 'TMP': str(work)}
        if os.name == 'nt':
            env['SystemRoot'] = os.environ['SystemRoot']

        def invoke(*args, code=0, request=None):
            binary = 'ailig-graph' if request is not None else 'ailig'
            process = subprocess.run([tools / (binary + suffix), *args], cwd=work, env=env,
                                     input=_json(request) if request is not None else b'',
                                     capture_output=True, timeout=30)
            if process.returncode != code:
                raise RuntimeError(f'{binary} {args} exit {process.returncode}, expected {code}')
            return json.loads(process.stdout or process.stderr)

        def require(condition, step):
            if not condition:
                raise RuntimeError(f'independence check failed: {step}')

        with tempfile.TemporaryDirectory(dir=work, prefix='project ') as directory:
            project = Path(directory) / 'app'
            require(invoke('structured', 'new', project)['created'] is True, 'create')
            source = project / 'src/main.ailig'
            initial = source.read_text(encoding='utf-8')
            invalid = initial.replace('return answer', 'return missing')
            diagnosis = invoke(request=dict(command='diagnose', source=invalid, source_name='main.ailig'))
            require(diagnosis['status'] == 'rejected' and
                    diagnosis['diagnostics'][0]['code'] == 'unknown_value', 'diagnostic')
            source.write_bytes(initial.replace('= 42', '= 43').encode())
            require(invoke('structured', 'check', project, code=2)['valid'] is False, 'stale seal')
            require(invoke('structured', 'seal', project)['sealed'] is True, 'reseal')
            failure = invoke('structured', 'test', project, code=1)
            require(failure['passed'] is False and failure['results'][0]['observed']['value'] == 43,
                    'detect regression')
            fixed = initial.replace('let answer:i64 = 42',
                                    'let half:i64 = 21\n    let answer:i64 = i64.add.checked half half')
            require(fixed != initial, 'fixture')
            source.write_bytes(fixed.encode())
            invoke('structured', 'fmt', project)
            invoke('structured', 'fmt', '--check', project)
            invoke('structured', 'seal', project)
            checked = invoke('structured', 'check', project)
            tests = invoke('structured', 'test', project)
            require(checked['valid'] is True and tests['passed'] is True and tests['results']
                    and tests['build_sha256'] == checked['build_sha256'], 'test corrected build')
            build = invoke('structured', 'build', project)
            path = project / 'build/ailig-runtime.json'
            artifact = path.read_bytes()
            path.unlink()
            repeat = invoke('structured', 'build', project)
            require(artifact == path.read_bytes() and repeat == build, 'repeat build')
            (work / 'app.json').write_bytes(artifact)
        require(not project.exists(), 'remove source')
        executed = invoke('exec', 'app.json', '[]')
        require(executed['status'] == 'succeeded' and executed['value'] == 42 and
                executed['artifact_sha256'] == build['artifact_sha256'], 'standalone execution')
        modified = json.loads(artifact)
        modified['artifact_sha256'] = '0' * 64
        (work / 'modified.json').write_bytes(_json(modified))
        require(invoke('exec', 'modified.json', '[]', code=2)['valid'] is False, 'tamper rejection')
        record = dict(schema='ailig.independence/0.1', status='passed', target=manifest['target'],
                      source_revision=manifest['source_revision'], binaries=identities,
                      diagnostic=diagnosis['report_sha256'], failed_test=failure['report_sha256'],
                      corrected_test=tests['report_sha256'], build=checked['build_sha256'],
                      artifact=build['artifact_sha256'], result=executed['value'])
        return dict(record, report_sha256=_sha(_json(record)))


def audit_package(package: Path, digest: str, target: str, revision: str):
    """Match external build expectations before executing any installed command."""
    manifest = verify(package, digest)
    if manifest['target'] != target or manifest['source_revision'] != revision:
        raise ValueError('package target or revision differs from expected build')
    if (platform.machine().lower() not in ('amd64', 'x86_64') or
            platform.system() != ('Windows' if 'windows' in target else 'Linux')):
        raise ValueError('package incompatible with audit host')
    with tempfile.TemporaryDirectory(prefix='ailig-audit-') as temp:
        prefix = Path(temp) / 'installed tools'
        install(package, prefix, digest)
        verify_installed(package, prefix, digest)

        def run():
            raw = subprocess.check_output(
                [sys.executable, '-I', str(prefix / 'bundle.py'), 'independence', str(prefix)],
                cwd=temp, timeout=180)
            result = json.loads(raw)
            signature = result.pop('report_sha256')
            if (_sha(_json(result)) != signature or result['status'] != 'passed'
                    or result['target'] != target or result['source_revision'] != revision
                    or result['result'] != 42):
                raise ValueError('invalid independence evidence')
            return dict(result, report_sha256=signature)

        evidence = run()
        if run() != evidence:
            raise ValueError('non-repeatable independence evidence')
        verify_installed(package, prefix, digest)
    report = dict(schema='ailig.package-audit/0.1', package_sha256=digest,
                  host=platform.system(), release=platform.release(), machine=platform.machine(),
                  python=platform.python_version(), runs=2, independence=evidence)
    return dict(report, report_sha256=_sha(_json(report)))


def smoke(prefix:Path):
    lifecycle = independence(prefix)
    prefix=prefix.resolve();suffix='.exe' if os.name=='nt' else ''
    binary=prefix/'bin'/f'ailig{suffix}'
    isolated=dict(os.environ)
    for key in ('PYTHONPATH','CARGO_HOME','RUSTUP_HOME','LD_LIBRARY_PATH','DYLD_LIBRARY_PATH'):
        isolated.pop(key,None)
    if os.name=='nt':
        system=Path(os.environ['SystemRoot'])
        isolated['PATH']=str(system/'System32')+os.pathsep+str(system)
    else:isolated['PATH']='/usr/bin:/bin'
    def run(argv,cwd,stdin=None):
        result=subprocess.run([str(a) for a in argv],cwd=cwd,env=isolated,input=None if stdin is None else _json(stdin),capture_output=True,timeout=30)
        if result.returncode:raise RuntimeError(result.stderr.decode('utf-8',errors='replace')[:2048])
        return json.loads(result.stdout)
    with tempfile.TemporaryDirectory(prefix='ailig-bundle-smoke-') as temp:
        cwd=Path(temp);project=cwd/'example'
        checked = {}
        for example in sorted((prefix / 'examples').glob('*.ailig')):
            report = run([binary, 'check', example], cwd)
            if report.get('valid') is not True:
                raise RuntimeError(f'installed check failed for {example.name}')
            checked[example.name] = report.get('format', 'function-0.2')
        results={}
        for command in [('new',str(project)),('check',str(project)),('test',str(project)),('fmt','--check',str(project)),('build',str(project))]:
            results[command[0]]=run([binary,*command],cwd)
        for command in ('run','exec'):
            results[command]=run([binary,command,project,'[]'],cwd)
            if results[command].get('status')!='succeeded' or results[command].get('value')!=42:
                raise RuntimeError(f'{command} did not execute the generated project correctly')
        structured=cwd/'structured'
        structured_results={}
        for command in ('new','check','test','fmt','seal','build'):
            structured_results[command]=run([binary,'structured',command,structured],cwd)
        structured_results['run']=run([binary,'structured','run',structured,'[]'],cwd)
        if structured_results['run'].get('receipt',{}).get('result',{}).get('value')!=42:
            raise RuntimeError('structured project did not return 42')
        artifact=cwd/'isolated-runtime.json'
        artifact.write_bytes((structured/'build/ailig-runtime.json').read_bytes())
        (structured/'src/main.ailig').unlink()
        (structured/'ailig-project.json').unlink()
        structured_results['exec']=run([binary,'exec',artifact,'[]'],cwd)
        if structured_results['exec'].get('value')!=42:
            raise RuntimeError('isolated structured artifact did not return 42')
        flow_source = prefix / 'examples/m7_base.flow'
        flow_result = run([binary,'flow-0.5','run',flow_source],cwd)
        flow_bindings, flow_receipt = cwd/'flow-imports.json', cwd/'flow-receipt.json'
        flow_bindings.write_bytes(b'{}')
        flow_receipt.write_bytes(_json(flow_result))
        if (flow_result.get('value') != 42 or flow_result.get('status') != 'succeeded'
                or run([binary,'flow-0.5','replay',flow_source,flow_bindings,flow_receipt],cwd) != flow_result):
            raise RuntimeError('installed Rust Flow receipt differs')
        live_src = prefix/'examples/m7_hosted.flow'
        live_imports = cwd/'live-imports.json'
        def hosted_item(kind, stem):
            def part(key):
                return json.loads((prefix/f'examples/hosted_{stem}_{key}_0_4.json').read_bytes())
            return dict(kind=kind,artifact=part('artifact'),arguments=part('arguments'))
        live_imports.write_bytes(_json(dict(timer=hosted_item('clock','clock'),
                                            input=hosted_item('read','file'))))
        journal = cwd/'native-journal'
        run([binary,'flow-0.5','init-journal',journal,'4'],cwd)
        checked_flow = run([binary,'flow-0.5','check',live_src,live_imports],cwd)
        fixture = [live_src,live_imports,journal,'a'*32]
        live_result = run([binary,'flow-0.5','dispatch',*fixture,
                           '--approved-sha256',_sha(_json(checked_flow)),
                           '--allow-read','input','workspace',prefix/'examples/hosted_file_root','b'*32,
                           '--allow-clock','timer','timer','clock.monotonic-ns','c'*32],cwd)
        if (live_result.get('value') != 10 or len(live_result['events']) != 4
                or run([binary,'flow-0.5','recover',*fixture],cwd) != live_result):
            raise RuntimeError('native hosted dispatch differs')
        clock_artifact=prefix/'examples/hosted_clock_artifact_0_4.json'
        clock_arguments=prefix/'examples/hosted_clock_arguments_0_4.json'
        clock_replay=prefix/'examples/hosted_clock_replay_0_4.json'
        run([binary,'hosted-clock','check',clock_artifact],cwd)
        fixed=run([binary,'hosted-clock','replay',clock_artifact,clock_replay],cwd)
        if fixed.get('kernel_outcome',{}).get('receipt',{}).get('result',{}).get('value')!=32:
            raise RuntimeError('hosted clock replay differs')
        live=run([binary,'hosted-clock','run',clock_artifact,clock_arguments,'--allow-clock','timer','1'*32],cwd)
        if live.get('status')!='succeeded' or len(live.get('observations',[]))!=2:
            raise RuntimeError('hosted clock live execution differs')
        captured=cwd/'clock-receipt.json';captured.write_bytes(_json(live))
        if run([binary,'hosted-clock','replay',clock_artifact,captured],cwd)!=live:
            raise RuntimeError('hosted clock captured replay differs')
        file_artifact=prefix/'examples/hosted_file_artifact_0_4.json'
        file_arguments=prefix/'examples/hosted_file_arguments_0_4.json'
        file_replay=prefix/'examples/hosted_file_replay_0_4.json'
        run([binary,'hosted-files','check',file_artifact],cwd)
        fixed_file=run([binary,'hosted-files','replay',file_artifact,file_replay],cwd)
        if fixed_file.get('kernel_outcome',{}).get('receipt',{}).get('result',{}).get('value')!=5:
            raise RuntimeError('file replay differs')
        file_live=run([binary,'hosted-files','run',file_artifact,file_arguments,'--allow-read','workspace',prefix/'examples/hosted_file_root','2'*32],cwd)
        if file_live.get('status')!='succeeded' or file_live['kernel_outcome']['receipt']['result']['value']!=5:
            raise RuntimeError('file live read differs')
        captured_file=cwd/'file-receipt.json';captured_file.write_bytes(_json(file_live))
        if run([binary,'hosted-files','replay',file_artifact,captured_file],cwd)!=file_live:
            raise RuntimeError('captured file replay differs')
        create_artifact=prefix/'examples/hosted_create_artifact_0_4.json'
        create_arguments=prefix/'examples/hosted_create_arguments_0_4.json'
        run([binary,'hosted-create','check',create_artifact],cwd)
        run([binary,'hosted-create','replay',create_artifact,prefix/'examples/hosted_create_replay_0_4.json'],cwd)
        create_root=cwd/'create-root';create_state=cwd/'create-private-state'
        create_root.mkdir();create_state.mkdir()
        created=run([binary,'hosted-create','run',create_artifact,create_arguments,'--approve-create','workspace',create_root,create_state,'c'*32,'d'*32],cwd)
        if created.get('status')!='created' or (create_root/'result.txt').read_bytes()!=b'hello!':
            raise RuntimeError('create-new publication differs')
        conflict=run([binary,'hosted-create','run',create_artifact,create_arguments,'--approve-create','workspace',create_root,create_state,'e'*32,'f'*32],cwd)
        if conflict.get('status')!='conflict' or (create_root/'result.txt').read_bytes()!=b'hello!':
            raise RuntimeError('create-new conflict changed existing target')
        captured_create=cwd/'create-receipt.json';captured_create.write_bytes(_json(created))
        (create_root/'result.txt').unlink()
        if run([binary,'hosted-create','replay',create_artifact,captured_create],cwd)!=created or (create_root/'result.txt').exists():
            raise RuntimeError('create-new replay changed filesystem')
        provider_artifact=prefix/'examples/hosted_create_provider_artifact_0_4.json'
        provider_arguments=prefix/'examples/hosted_create_provider_arguments_0_4.json'
        request=json.loads((prefix/'examples/hosted_create_provider_request_0_4.json').read_bytes())
        provider_root=cwd/'approved-root';provider_state=cwd/'approved-private-state'
        provider_root.mkdir();provider_state.mkdir()
        denied={**request,'approve':True}
        process=subprocess.run([str(binary),'hosted-create','serve-approved',str(provider_artifact),str(provider_arguments),
            '--approve-create','workspace',str(provider_root),str(provider_state),request['session'],request['nonce'],
            request['intent_sha256'],'60000','4'],input=b'\n'.join((_json(request),_json(request),_json(denied)))+b'\n',
            capture_output=True,timeout=30)
        if process.returncode:raise RuntimeError('approved create provider failed')
        frames=[json.loads(line) for line in process.stdout.splitlines()]
        expected=json.loads((prefix/'examples/hosted_create_provider_response_0_4.json').read_bytes())
        if (len(frames)!=4 or frames[0]!={'ready':True,**{k:request[k] for k in ('artifact_sha256','session','nonce','intent_sha256')}}
                or frames[1]!=expected or frames[2]!=expected or frames[3].get('failure')!='authority_denied'
                or (provider_root/'result.txt').read_bytes()!=b'hello!'):
            raise RuntimeError('approved provider repeat/denial differs')
        program={'schema':'ailig.soft-float-program/0.4','mode':'reproducible-soft','width':32,'arguments':{'a':{'bits':'3fc00000'},'b':{'bits':'40000000'}},'operations':[{'id':'sum','op':'float.soft.add','inputs':['a','b']},{'id':'answer','op':'float.soft.mul','inputs':['sum','b']}],'result':'answer'}
        numerical=run([prefix/'bin'/f'ailig-float{suffix}'],cwd,program)
        if numerical['result']!={'bits':'40e00000'}:raise RuntimeError('float smoke result differs')
        integer_limits={'schema':'ailig.structured-linked-execution-limits/0.3','max_call_depth':8,'max_operations':100,'max_trace_entries':100,'max_argument_bytes':128,'max_live_value_bytes':1024,'read_only':True}
        integer_limits['limits_sha256']=_sha(_json(integer_limits))
        integer_result=run([binary,'run-g-structured-transaction-0.3',prefix/'examples/systems_integer.ailig','installed','main','[]',_json(integer_limits).decode('utf-8')],cwd)
        if integer_result.get('status')!='succeeded' or integer_result['execution']['receipt']['result']['value']!=56:
            raise RuntimeError('systems integer installed smoke differs')
        source=(prefix/'examples/soft_float_structured.ailig').read_text(encoding='utf-8')
        graph_binary=prefix/'bin'/f'ailig-graph{suffix}'
        vectors = json.loads((prefix / 'conformance/graph_repairs_0_5.json').read_bytes())
        repairs = _repair_smoke(vectors, lambda req: run([graph_binary], cwd, req))
        snapshot=run([graph_binary],cwd,{'command':'snapshot','source':source,'source_name':'module.ailig'})
        projected=run([graph_binary],cwd,{'command':'project','snapshot':snapshot})
        if projected!=source:raise RuntimeError('graph projection differs')
        diagnostic_req = dict(command='diagnose', source=source, source_name='module.ailig')
        accepted = run([graph_binary], cwd, diagnostic_req)
        if accepted['snapshot_sha256'] != snapshot['snapshot_sha256']:
            raise RuntimeError('installed diagnostic snapshot differs')
        invalid = dict(diagnostic_req, source=source.replace('return result', 'return missing'))
        rejected = run([graph_binary], cwd, invalid)
        if rejected['status'] != 'rejected' or rejected['diagnostics'][0]['code'] != 'unknown_value':
            raise RuntimeError('installed diagnostic classification differs')
        replay = dict(invalid, command='verify_diagnostics', report=rejected)
        if run([graph_binary], cwd, replay) != rejected:
            raise RuntimeError('installed diagnostic replay differs')
        selection = dict(snapshot=snapshot, node_ids=[node['node_id'] for node in snapshot['nodes']])
        report = run([graph_binary], cwd, dict(selection, command='audit_projection'))
        verified = run([graph_binary], cwd, dict(selection, command='verify_projection', report=report))
        context = run([graph_binary], cwd, dict(selection, command='select'))
        if (verified != report or report['context_sha256'] != context['context_sha256']
                or not any(node['targets'] == ['double'] for node in report['nodes'])):
            raise RuntimeError('installed graph audit differs')
        if json.loads((prefix/'manifest.json').read_text())['target'] == 'x86_64-unknown-linux-gnu':
            audit = [sys.executable, '-B', '-E', '-S', '-m', 'ailig.audit_projection']
            if run(audit, prefix, replay) != rejected or run(audit, prefix, diagnostic_req) != accepted:
                raise RuntimeError('installed Python diagnostics differ from Rust')
            if run(audit, prefix, dict(selection, command='verify', report=report)) != report:
                raise RuntimeError('installed Python projection differs from Rust')
        dma = run([binary, 'simulate-dma-0.1', prefix / 'examples/m5_dma_trace.json'], cwd)
        irq = run([binary, 'simulate-dma-irq-0.1', prefix / 'examples/m5_dma_irq.json'], cwd)
        queues = run([binary, 'simulate-dma-queues-0.1', prefix / 'examples/m5_dma_queues.json'], cwd)
        if [e['vector'] for e in queues['deliveries']] != [41, 40, 40, 41]:
            raise ValueError('DMA queue arbitration mismatch')
        if irq['delivered'] != 2 or irq['dma_receipt_sha256'] != dma['receipt_sha256'] or irq['final'] != dma['final']:
            raise ValueError('DMA interrupt replay mismatch')
        if dma['cycles'] != 2 or dma['final'] != [233, 3, 0, 0, 0, 0, 0, 0] or dma['trace'][-1]['value'] != 1001:
            raise RuntimeError('installed DMA handoff differs')
        mmu = run([binary, 'simulate-mmu-0.1', prefix / 'examples/m5_mmu.json'], cwd)
        if mmu['receipt_sha256'] != 'f6509615d96e814f13801a5156b104ad70b736b84454e79bd5792aa774567884':
            raise RuntimeError('installed MMU replay differs')
        device = run([binary, 'simulate-device-0.1', prefix / 'examples/m5_device_trace.json'], cwd)
        if device['final'] != [42, 65535, 0] or [r['value'] for r in device['trace']] != [42, 42, 65535, 65535, 7, 0]:
            raise RuntimeError('installed device trace differs')
        memory_source=prefix/'examples/memory_owned_stack.ailig'
        memory_program_path=prefix/'examples/memory_owned_stack.program.json'
        memory_program=json.loads(memory_program_path.read_bytes())
        memory_module=run([binary,'compile-g-memory-0.4',memory_source],cwd)
        if memory_module!=memory_program['module']:raise RuntimeError('installed memory source/CIR differs')
        memory_receipt=run([binary,'execute-structured-memory-program-0.4',memory_program_path],cwd)
        if memory_receipt['result']['value']!=7 or memory_receipt['memory_state']['total_bytes']!=0:
            raise RuntimeError('installed memory execution differs')
        check=cwd/'memory-check.json';check.write_bytes(_json({'program':memory_program,'receipt':memory_receipt}))
        run([binary,'check-structured-memory-execution-receipt-0.4',check],cwd)
        return {'status':'passed','rust_dispatch':'passed','independence':lifecycle,'mmu_receipt_sha256':mmu['receipt_sha256'],'queues_receipt_sha256':queues['receipt_sha256'],'irq_receipt_sha256':irq['receipt_sha256'],'dma_receipt_sha256':dma['receipt_sha256'],'device_receipt_sha256':device['receipt_sha256'],'checked_examples':checked,'project_commands':list(results),'structured_commands':list(structured_results),'hosted_clock':{'live':'passed','replay':'passed'},'hosted_files':{'live':'passed','replay':'passed'},'hosted_create':{'live':'passed','conflict':'passed','replay':'passed'},'approved_create_provider':{'live':'passed','repeat':'passed','denied':'passed'},'systems_integer_result':56,'memory_result':7,'float_result':numerical['result'],'repair_reports':repairs,'diagnostics':'passed','projection_sha256':report['projection_sha256'],'graph_nodes':len(snapshot['nodes']),'target':json.loads((prefix/'manifest.json').read_text())['target']}


PRESERVED = ('rbx', 'rbp', 'r12', 'r13', 'r14', 'r15')
STACK_VALUES = (42, 0, 1 << 63, (1 << 64) - 1)


def stack_probe():
    """Check full u64 returns, preserved state and DF on repeated ABI calls."""
    lines = ['cld', 'testq $15, %rsp', 'jnz .Lbad', 'movq %rsp, .Lsaved(%rip)']
    markers = {reg: 0x1234567800000001 + i for i, reg in enumerate(PRESERVED)}
    for reg, value in markers.items():
        lines.append(f'movabsq ${value}, %{reg}')
    for value in STACK_VALUES:
        lines.extend(['movq $1, %rdi', f'movabsq ${value}, %rsi', 'call ailig_entry',
                      'cmpq .Lsaved(%rip), %rsp', 'jne .Lbad',
                      f'movabsq ${value}, %r10', 'cmpq %r10, %rax', 'jne .Lbad',
                      'pushfq', 'popq %r10', 'testq $1024, %r10', 'jnz .Lbad'])
        for reg, marker in markers.items():
            lines.extend([f'movabsq ${marker}, %r10', f'cmpq %r10, %{reg}', 'jne .Lbad'])
    lines.extend(['movl $42, %edi', 'jmp .Ldone', '.Lbad:', 'movl $1, %edi', '.Ldone:'])
    return '\n'.join(lines) + '\n', '.data\n.balign 8\n.Lsaved: .quad 0\n'


def aggregate_cases():
    """Input record bytes, dispatch index, fixture status, expected option payload."""
    for a in (0, 1, 255):
        for b in (0, 256, 65535):
            for c in (0, 2, 255):
                yield bytes((a, 0, b & 255, b >> 8, c, 0)), 0, 0, a + b + c
    for offset in (1, 5):
        for value in (1, 255):
            data = bytearray(6)
            data[offset] = value
            yield bytes(data), 0, 2, None
    for index in (1, 0xffffffff):
        yield bytes(6), index, 1, None


def aggregate_probe(fixture):
    """Exercise the M3 assembly dispatcher with a second, independent caller."""
    cases = list(aggregate_cases())
    lines = ['.text', '.globl probe', 'probe:', 'cld', 'subq $32, %rsp']
    records = ['.section .rodata', '.balign 2']
    for i, (record, index, status, payload) in enumerate(cases):
        records.append(f'input_{i}: .byte ' + ','.join(map(str, record)))
        # Fill the output and both guard words before *each* call.
        lines.extend(['movq $-1, (%rsp)', 'movq $-1, 8(%rsp)', 'movq $-1, 16(%rsp)',
                      'movq $-1, 24(%rsp)', 'leaq 8(%rsp), %rdi',
                      f'leaq input_{i}(%rip), %rsi', f'movl ${index}, %edx', 'call dispatch',
                      f'cmpl ${status}, %eax', 'jne .Lprobe_fail'])
        expected = (-1, -1) if payload is None else (1, payload)
        for offset, value in enumerate((-1, *expected, -1)):
            lines.extend([f'cmpq ${value}, {8 * offset}(%rsp)', 'jne .Lprobe_fail'])
    lines.extend(['xorl %edi, %edi', 'jmp .Lprobe_exit', '.Lprobe_fail:', 'movl $1, %edi',
                  '.Lprobe_exit:', 'movl $60, %eax', 'syscall'])
    source = fixture.read_bytes()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        asm, obj, exe = [work / name for name in ('probe.s', 'probe.o', 'probe')]
        asm.write_bytes(source + b'\n' + ('\n'.join(lines + records) + '\n').encode('ascii'))
        subprocess.run(['/usr/bin/as', '--64', '-o', obj, asm], check=True, timeout=10)
        subprocess.run(['/usr/bin/ld', '-e', 'probe', '-o', exe, obj], check=True, timeout=10)
        if subprocess.run([exe], timeout=10).returncode:
            raise RuntimeError('aggregate ABI fixture failed')
        return dict(calls=len(cases), rejected=sum(case[2] != 0 for case in cases),
                    fixture_sha256=_sha(source), executable_sha256=_sha(exe.read_bytes()))


def compiled_records(prefix):
    """Call real AILIG objects with read-only input and guarded result slots."""
    reports = {}
    for mode in ('copy', 'option', 'none', 'nested', 'wrapped', 'empty', 'project', 'calls', 'chain'):
        lines = ['subq $48, %rsp']
        records = ['.section .rodata', '.balign 8']
        for i, value in enumerate((0, 42, 1 << 63, (1 << 64) - 1)):
            a, c = 255 - i, 65535 - i
            records.extend([f'.Lrecord{i}:', f'.quad {a}, {value}, {c}'])
            lines.extend([f'movq $-1, {offset}(%rsp)' for offset in (0, 8, 16, 24, 32)])
            lines.extend(['leaq 8(%rsp), %rdi', f'leaq .Lrecord{i}(%rip), %rsi', 'call ailig_entry'])
            expected = {'copy': (c | (a << 16), value), 'option': (1, value), 'none': (0, 0),
                        'nested': (c, a, value), 'wrapped': (1, a, value),
                        'empty': (0, 0, 0), 'project': (a, value),
                        'calls': (1, a, value), 'chain': (1, a, value)}[mode]
            for j, word in enumerate((-1, *expected, -1)):
                lines.extend([f'movabsq ${word}, %r10', f'cmpq %r10, {j * 8}(%rsp)', 'jne .Lbad'])
        lines.extend(['movl $42, %edi', 'jmp .Ldone', '.Lbad:', 'movl $1, %edi', '.Ldone:'])
        result = _native_fixture(prefix, f'm9_record_{mode}.ailig', '\n'.join(lines) + '\n',
                                 (b'ud2',), data='\n'.join(records) + '\n', terminal_traps=True)
        reports[mode] = dict(calls=4, object_sha256=result['emission']['object_sha256'],
                             source_sha256=result['emission']['source_sha256'])
    return reports


def native_smoke(prefix: Path):
    prefix = prefix.resolve(strict=True)
    if json.loads((prefix / 'manifest.json').read_bytes())['target'] != 'x86_64-unknown-linux-gnu':
        raise ValueError('native compiler smoke requires the Linux x86-64 bundle')
    stack_entry, stack_data = stack_probe()
    atomic_entry = (
        '    leaq .Lpayload(%rip), %rdi\n    leaq .Lsignal(%rip), %rsi\n'
        '    movq $21, %rdx\n    call ailig_entry\n    xorl %edi, %edi\n'
        '    cmpq $42, %rax\n    jne .Lexit\n'
        '    cmpq $42, .Lpayload(%rip)\n    jne .Lexit\n'
        '    cmpq $42, .Lsignal(%rip)\n    jne .Lexit\n'
        '    movl $42, %edi\n.Lexit:\n'
    )
    cells = '.data\n.balign 8\n.Lpayload: .quad 0\n.Lsignal: .quad 0\n'
    stack = _native_fixture(prefix, 'm4_stack_u64.ailig', stack_entry, (b'(%rsp)',), data=stack_data)
    stack['abi'] = dict(calls=len(STACK_VALUES), preserved=[*PRESERVED, 'rsp'], direction_flag='clear')
    stack['abi']['compiled_records'] = compiled_records(prefix)
    stack['abi']['aggregate_fixture'] = aggregate_probe(prefix / 'metadata/ailig_m3_aggregate_call.s')
    atomic = _native_fixture(
        prefix, 'm5_atomic_u64.ailig', atomic_entry, (b'lock xadd', b'mfence', b'ud2'),
        data=cells, terminal_traps=True,
    )
    cas_entry = (
        '    movq $40, %rdi\n    movq $99, %rsi\n    call ailig_entry\n'
        '    cmpq $40, %rax\n    jne .Lfail\n'
        '    movq $41, %rdi\n    movq $42, %rsi\n    call ailig_entry\n'
        '    movq %rax, %rdi\n    jmp .Lexit\n'
        '.Lfail:\n    xorl %edi, %edi\n.Lexit:\n'
    )
    cas = _native_fixture(prefix, 'm5_structured_cas_u64.ailig', cas_entry, (b'lock cmpxchg', b'(%rsp)'))
    flow_entry = (
        '    movq $40, %rdi\n    movq $42, %rsi\n    call ailig_entry\n'
        '    cmpq $-2, %rax\n    jne .Lfail\n'
        '    movq $41, %rdi\n    movq $42, %rsi\n    call ailig_entry\n'
        '    movq %rax, %rdi\n    jmp .Lexit\n'
        '.Lfail:\n    xorl %edi, %edi\n.Lexit:\n'
    )
    flow = _native_fixture(prefix, 'm5_atomic_flow.ailig', flow_entry,
                           (b'lock cmpxchg', b'je ', b'add ', b'sub '), expected=84)
    return_entry = (
        '    movq $19, %rdi\n    xorl %esi, %esi\n    call ailig_entry\n'
        '    cmpq $19, %rax\n    jne .Lfail\n'
        '    movq $41, %rdi\n    movq $1, %rsi\n    call ailig_entry\n'
        '    movq %rax, %rdi\n    jmp .Lexit\n'
        '.Lfail:\n    xorl %edi, %edi\n.Lexit:\n'
    )
    returned = _native_fixture(prefix, 'm5_return_borrow.ailig', return_entry,
                               (b'lock xadd', b'call', b'lea'))
    selected_entry = (
        '    movq $19, %rdi\n    movq $5, %rsi\n    call ailig_entry\n'
        '    cmpq $19, %rax\n    jne .Lfail\n'
        '    movq $41, %rdi\n    movq $1, %rsi\n    call ailig_entry\n'
        '    movq %rax, %rdi\n    jmp .Lexit\n'
        '.Lfail:\n    xorl %edi, %edi\n.Lexit:\n'
    )
    selected = _native_fixture(prefix, 'm5_select_borrow.ailig', selected_entry,
                               (b'lock xadd', b'call', b'lea'))
    shared = json.loads(subprocess.check_output([
        sys.executable, '-B', '-E', '-S', '-m', 'ailig.shared_cir_0_4',
        'examples/m5_shared_cir.ailig', 'examples/m5_shared_bindings.json',
    ], cwd=prefix, timeout=30))
    report = shared['execution']['exploration']
    if report['schedules'] != 80 or [o['count'] for o in report['outcomes']] != [18, 22, 22, 18]:
        raise RuntimeError('installed shared CIR differs')
    branch = json.loads(subprocess.check_output([
        sys.executable, '-B', '-E', '-S', '-m', 'ailig.shared_cir_0_4',
        'examples/m5_shared_branch.ailig', 'examples/m5_shared_bindings.json',
    ], cwd=prefix, timeout=30))
    if branch['execution'] != shared['execution'] or branch['memory_module_sha256'] == shared['memory_module_sha256']:
        raise RuntimeError('installed shared branch specialization differs')
    dynamic = json.loads(subprocess.check_output([
        sys.executable, '-B', '-E', '-S', '-m', 'ailig.shared_cir_0_4',
        'examples/m5_shared_dynamic.ailig', 'examples/m5_shared_dynamic.json',
    ], cwd=prefix, timeout=30))
    if [pair['schedules'] for pair in dynamic['execution']['pairs']] != [0, 4, 4, 12]:
        raise RuntimeError('installed dynamic branch exploration differs')
    nested_result = _shared_branch_fixture(prefix, 'm5_shared_nested.ailig', 0)
    paired_result = _shared_branch_fixture(prefix, 'm5_shared_paired.ailig', 1)
    with tempfile.TemporaryDirectory() as tmp:
        image = Path(tmp) / 'fixture.elf'
        command = [sys.executable, '-B', '-E', '-S', '-m', 'ailig.freestanding_0_1']
        inputs = ['examples/m5_atomic_flow.ailig', '--abi', 'metadata/ailig_m3_target_abi_0_1.json']
        def invoke(args):
            return json.loads(subprocess.check_output(command + args, cwd=prefix, timeout=60))
        built = invoke(['build', *inputs, '--output', image,
                        '--assembler-sha256', _sha(Path('/usr/bin/as').read_bytes()),
                        '--linker-sha256', _sha(Path('/usr/bin/ld').read_bytes())])
        inspected = invoke(['inspect', image])
        boot = invoke(['smoke', *inputs])
        if (boot['mailbox'] != 84 or boot['trap'] != 3
                or inspected['sha256'] != built['sha256'] or boot['sha256'] != built['sha256']):
            raise RuntimeError('installed freestanding image differs')
    flow_check = json.loads(subprocess.check_output([sys.executable, "-B", "-E", "-S", "-m",
        "ailig.hosted_flow_0_4"], cwd=prefix, timeout=45))
    if flow_check != {"status":"passed","charges":4}:
        raise RuntimeError("installed hosted flow differs")
    resources = json.loads(subprocess.check_output([sys.executable, "-B", "-E", "-S", "-m",
        "ailig.hosted_resources_0_5"], cwd=prefix, timeout=45))
    if resources != {"status":"passed","value":42}:
        raise RuntimeError("installed resource effects differ")
    return {**stack, 'resources': resources, 'hosted_flow': flow_check, 'freestanding': boot, 'selected_borrow': selected, 'borrowed_return': returned, 'paired_branch': paired_result, 'nested_branch': nested_result, 'shared_dynamic': dynamic['receipt_sha256'], 'shared_branch': branch['receipt_sha256'], 'shared_cir': shared['receipt_sha256'], 'atomic': atomic, 'structured_compare_exchange': cas, 'atomic_flow': flow}


def _shared_branch_fixture(prefix, name, expected_left):
    module = json.loads(subprocess.check_output([
        prefix / 'bin/ailig', 'compile-g-memory-0.4', prefix / 'examples' / name,
    ], cwd=prefix, timeout=30))
    bindings = json.loads((prefix / 'examples/m5_shared_dynamic.json').read_bytes())
    bindings['cells'][1]['initial'] = 1
    envelope = dict(schema='ailig.shared-dynamic-native/0.1', module=module, bindings=bindings, task=0)
    nested_entry = (
        '    leaq .Lleft(%rip), %rdi\n    leaq .Lright(%rip), %rsi\n'
        '    movq $1, %rdx\n    movq %rsp, %r12\n    call ailig_entry\n'
        '    xorl %edi, %edi\n    cmpq %rsp, %r12\n    jne .Lexit\n'
        f'    cmpq ${expected_left}, .Lleft(%rip)\n    jne .Lexit\n    movq %rax, %rdi\n.Lexit:\n'
    )
    return _native_fixture(
        prefix, name, nested_entry, (b'mfence', b'xchg', b'ud2'),
        data='.data\n.balign 8\n.Lleft: .quad 0\n.Lright: .quad 1\n',
        terminal_traps=True, expected=1, envelope=envelope)


def _native_fixture(prefix, name, entry, instructions, *, data='', terminal_traps=False, expected=42, envelope=None, observe=None):
    assembler, linker, disassembler = (Path('/usr/bin') / name for name in ('as', 'ld', 'objdump'))
    source = prefix / 'examples' / name
    env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}
    with tempfile.TemporaryDirectory(prefix='ailig-native-smoke-') as directory:
        work = Path(directory)
        objects = [work / name for name in ('first.o', 'second.o')]
        if envelope is not None:
            source = work / "task.json"
            source.write_bytes(_json(envelope))
        command = [
            sys.executable, '-B', '-E', '-S', '-m', 'ailig.backends.x86_64_scalar_0_1',
            *(['--source'] if envelope is None else []), str(source), '--target-abi', str(prefix / 'metadata/ailig_m3_target_abi_0_1.json'),
            '--assembler', str(assembler), '--assembler-sha256', _sha(assembler.read_bytes()),
        ]
        if terminal_traps:
            command.append('--terminal-traps')
        receipts = [
            json.loads(subprocess.check_output(
                command + ['--output', str(obj)], cwd=prefix, env=env, timeout=45
            )) for obj in objects
        ]
        if receipts[0] != receipts[1] or objects[0].read_bytes() != objects[1].read_bytes():
            raise RuntimeError('installed native compiler emitted different objects')
        identity = 'source_sha256' if envelope is None else 'cir_sha256'
        if receipts[0][identity] != _sha(source.read_bytes()):
            raise RuntimeError('installed native compiler source identity differs')
        harness = work / 'start.s'
        harness.write_text(
            '.text\n.globl _start\n_start:\n' + entry
            + '    movq $60, %rax\n    syscall\n' + data
            + '.section .note.GNU-stack,"",@progbits\n', encoding='ascii',
        )
        shim = work / 'start.o'
        executable = work / 'fixture'
        subprocess.run([assembler, '--64', '-o', shim, harness], cwd=work, env=env, check=True, timeout=10)
        subprocess.run([linker, '-o', executable, shim, objects[0]], cwd=work, env=env, check=True, timeout=10)
        disassembly = subprocess.check_output(
            [disassembler, '-d', objects[0].name], cwd=work, env=env, timeout=10
        )
        if b'<ailig_entry>:' not in disassembly or any(marker not in disassembly for marker in instructions):
            raise RuntimeError(f'installed native fixture disassembly differs: {name}')
        if observe is not None:
            observe(executable)
        process = subprocess.run([executable], cwd=work, env=env, timeout=10)
        if process.returncode != expected:
            raise RuntimeError(f'installed native fixture did not return {expected}: {name}')
        return {
            'status': 'passed', 'result': process.returncode, 'emission': receipts[0],
            'linker_sha256': _sha(linker.read_bytes()), 'executable_sha256': _sha(executable.read_bytes()),
            'disassembly_sha256': _sha(disassembly),
        }


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    build=sub.add_parser('build');build.add_argument('repository',type=Path);build.add_argument('binary_dir',type=Path);build.add_argument('output',type=Path);build.add_argument('--target',required=True);build.add_argument('--revision',required=True);build.add_argument('--oracle-binary',type=Path)
    for command in ('verify','install','verify-installed'):
        child=sub.add_parser(command);child.add_argument('package',type=Path);child.add_argument('--sha256',required=True)
        if command!='verify':child.add_argument('prefix',type=Path)
    audit = sub.add_parser('audit')
    audit.add_argument('package', type=Path)
    audit.add_argument('--sha256', required=True)
    audit.add_argument('--target', choices=TARGETS, required=True)
    audit.add_argument('--revision', required=True)
    standalone=sub.add_parser('independence');standalone.add_argument('prefix',type=Path)
    check=sub.add_parser('smoke');check.add_argument('prefix',type=Path)
    native=sub.add_parser('native-smoke');native.add_argument('prefix',type=Path)
    conformance=sub.add_parser('conformance');conformance.add_argument('prefix',type=Path)
    args=parser.parse_args()
    if args.command=='build':
        head=subprocess.run(['git','-C',str(args.repository),'rev-parse','HEAD'],capture_output=True,check=True,text=True).stdout.strip()
        dirty=subprocess.run(['git','-C',str(args.repository),'status','--porcelain'],capture_output=True,check=True,text=True).stdout
        if head!=args.revision or dirty:raise ValueError('bundle CLI requires the exact clean source revision')
        result=create_bundle(args.repository,args.binary_dir,args.output,target=args.target,revision=args.revision,oracle_binary=args.oracle_binary)
        result={'path':result['path'],'sha256':result['sha256'],'target':result['manifest']['target'],'source_revision':result['manifest']['source_revision'],'files':len(result['manifest']['files'])}
    elif args.command == 'audit':
        result = audit_package(args.package, args.sha256, args.target, args.revision)
    elif args.command=='verify':result=verify(args.package,args.sha256)
    elif args.command=='verify-installed':result=verify_installed(args.package,args.prefix,args.sha256)
    elif args.command=='install':result=install(args.package,args.prefix,args.sha256)
    elif args.command=='independence':result=independence(args.prefix)
    elif args.command=='smoke':result=smoke(args.prefix)
    elif args.command=='native-smoke':result=native_smoke(args.prefix)
    else:
        prefix=args.prefix.resolve(strict=True)
        env=dict(os.environ);env.pop('PYTHONPATH',None)
        process=subprocess.run([sys.executable,'-B',str(prefix/'conformance/run_installed_0_4.py'),str(prefix)],env=env,cwd=prefix,capture_output=True,check=True,timeout=120)
        result=json.loads(process.stdout)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
