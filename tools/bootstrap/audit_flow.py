"""Probe the M9 native backend without executing any hosted effect."""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import zipfile

if not sys.flags.isolated or not sys.flags.no_site:
    raise SystemExit("use python -I -S tools/bootstrap/audit_flow.py PACKAGE.zip")
data=Path(sys.argv[1]).read_bytes()
if hashlib.sha256(data).hexdigest()!='a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439':
    raise SystemExit("M9 Linux ZIP digest mismatch")
with tempfile.TemporaryDirectory() as tmp:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(tmp,[n for n in z.namelist() if n.startswith(('ailig/','examples/'))])
    sys.path.insert(0,tmp)
    from ailig import g_flow_0_5, hosted_flow_0_4, g_memory_0_4
    from ailig.backends.x86_64_scalar_0_1 import _assembly,canonical_bytes
    examples=Path(tmp)/'examples'
    def emit(raw):
        return _assembly(raw, terminal_traps=True, entry_symbol="ailig_entry",
                         split_function=None, partition=None, provider_raw=None,
                         export_provider=False)[0]

    # A positive control distinguishes missing support from a broken install.
    control = g_memory_0_4.compile((examples / "m4_stack_u64.ailig").read_text())
    print("m4_stack_u64 assembly", hashlib.sha256(emit(canonical_bytes(control))).hexdigest())
    missing = False
    for name in ('m7_base','m7_hosted'):
        text=(examples/(name+'.flow')).read_text()
        bindings=hosted_flow_0_4.example(examples)['imports'] if name=='m7_hosted' else {}
        program=g_flow_0_5.compile(text,bindings)
        raw=canonical_bytes(program)
        print(name,program['schema'],hashlib.sha256(raw).hexdigest())
        try:
            asm = emit(raw)
        except ValueError as e:
            print('rejected:',str(e)[:180])
            missing = True
        else:
            print('assembly bytes:',len(asm))
    raise SystemExit(int(missing))
