"""Execute the emitted heap ABI and bounded byte transducer under Linux AMD64."""
import argparse
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

from ailig import g_memory_0_4
from ailig.canonical import canonical_bytes
from tools.bootstrap.audit_composition import assembly, run, ROOT


def check(reader, obj):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        for name, symbol in (("borrowed_heap", "heap_one"), ("borrowed_heap_multi", "heap_multi"), ("borrowed_heap_branch", "heap_branch")):
            source = (ROOT / f"tools/bootstrap/fixtures/gaps/{name}.ailig").read_bytes()
            raw = canonical_bytes(g_memory_0_4.compile(source.decode()))
            expected = assembly(raw)
            for mode, value, conclusion in (("--validate", source, b"ok\n"), ("--cir", source, raw),
                                             ("--check-cir", raw, b"ok\n"), ("--asm", source, expected),
                                             ("--asm-cir", raw, expected)):
                result = run(reader, mode, value)
                assert (result.returncode, result.stdout) == (0, conclusion), (name,mode)
            # The real freestanding path must normalize CRLF and a missing
            # terminal LF before validating/compiling the same canonical document.
            crlf=source.rstrip(b"\n").replace(b"\n",b"\r\n")
            for mode, conclusion in (("--validate",b"ok\n"),("--cir",raw),("--asm",expected)):
                normalized=run(reader,mode,crlf)
                assert (normalized.returncode,normalized.stdout)==(0,conclusion),(name,mode,"CRLF")
            assert b".globl ailig_entry_heap_v1\n" in expected
            assert b".globl ailig_entry\n" not in expected
            (root / f"{name}.s").write_bytes(result.stdout.replace(b"ailig_entry",symbol.encode()))
        # Valid hosted documents outside the native ABI must fail closed.
        source = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_heap_multi.ailig").read_text()
        alloc = next(line for line in source.splitlines() if line.startswith("let a:"))
        release = next(line for line in source.splitlines() if line.startswith("let fa:"))
        def extra(n):
            lines = []
            for i in range(n):
                name = f"extra{i}"
                lines.extend((alloc.replace("let a:",f"let {name}:"),
                              release.replace("let fa:",f"let free{i}:").replace("a:value",f"{name}:value")))
            return source.replace("let sum:", "\n".join(lines)+"\nlet sum:")
        five = extra(2)
        raw = canonical_bytes(g_memory_0_4.compile(five))
        result=run(reader,"--asm-cir",raw)
        assert result.returncode==0 and result.stdout==assembly(raw)
        for invalid in (extra(3),source.replace('"capability":"heap"','"capability":"other"',1),
                        source.replace('"capability":"heap"','"capability":null',1).replace('"storage":"heap"','"storage":"stack"',1),
                        source.replace(release+"\n",""),
                        source.replace(release,release+"\n"+release.replace("let fa:","let doublefree:")),
                        source.replace('"source":"b:value","type":"ref"}]}\nlet x:', '"source":"a:value","type":"ref"}]}\nlet x:',1)):
            raw = canonical_bytes(g_memory_0_4.compile(invalid))
            try:
                assembly(raw)
            except ValueError:
                pass
            else:
                raise AssertionError("invalid heap ownership/capability emitted")
            for mode, value in (("--validate",invalid.encode()),("--cir",invalid.encode()),
                                ("--check-cir",raw),("--asm",invalid.encode()),("--asm-cir",raw)):
                result=run(reader,mode,value)
                assert result.returncode==1, (mode,invalid)
                if mode.startswith("--asm"):
                    assert not result.stdout
        subprocess.run(["cc","-Dmain=reader_main","-c",ROOT/"tools/bootstrap/linux_host.S",
                        "-o",root/"host.o"],check=True)
        subprocess.run(["cc","-DAILIG_NATIVE_TEMP","-std=c11","-D_GNU_SOURCE","-O2","-Wall","-Wextra","-Werror",
                        ROOT/"tools/bootstrap/test_runtime.c",ROOT/"tools/bootstrap/scopes.c",
                        root/"host.o",obj,*root.glob("*.s"),"-o",root/"probe"],check=True)
        subprocess.run([root/"probe"],check=True,timeout=10)
        # Exercise the actual native JSON parser before schema validation
        # can mask lexical/parser regressions.
        subprocess.run(["cc","-DAILIG_NATIVE_TEMP","-std=c11","-O2","-Wall","-Wextra","-Werror",
                        ROOT/"tools/bootstrap/test_json.c",root/"host.o",obj,"-o",root/"json"],
                       check=True)
        subprocess.run([root/"json",ROOT/"bootstrap/storage/slot_write.ailig"],check=True,timeout=15)
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                        ROOT/"tools/bootstrap/test_json.c",obj,"-o",root/"json-portable"],
                       check=True)
        subprocess.run([root/"json-portable",ROOT/"bootstrap/storage/slot_write.ailig"],check=True,timeout=15)
        subprocess.run([sys.executable,ROOT/"tools/bootstrap/generate_json_plan.py","--check"],check=True)
        subprocess.run([sys.executable,ROOT/"tools/bootstrap/generate_index_plans.py","--check"],check=True)
        from tools.bootstrap.audit_json_index import audit
        audit(root/"json-portable",root/"json")
        subprocess.run(["cc","-DAILIG_NATIVE_TEMP","-D_GNU_SOURCE","-std=c11","-O2",
                        "-Wall","-Wextra","-Werror",ROOT/"tools/bootstrap/test_machine.c",
                        ROOT/"tools/bootstrap/scopes.c",root/"host.o",obj,"-o",root/"machine"],check=True)
        subprocess.run([root/"machine"],check=True,timeout=30)
        subprocess.run(["cc","-DAILIG_NATIVE_TEMP","-D_GNU_SOURCE","-std=c11","-O2",
                        "-Wall","-Wextra","-Werror",ROOT/"tools/bootstrap/test_format.c",
                        root/"host.o",obj,"-Wl,--wrap=ailig_temp_resize","-o",root/"format"],check=True)
        subprocess.run([root/"format"],check=True,timeout=15)
        # Scalar lowering must not re-execute already validated projections.
        scalar = run(reader, "--cir", (ROOT/"bootstrap/flow.ailig").read_bytes())
        assert scalar.returncode==0 and scalar.stdout
        (root/"reuse.json").write_bytes(scalar.stdout)
        subprocess.run(["cc","-DAILIG_NATIVE_TEMP","-D_GNU_SOURCE","-std=c11","-O2",
                        "-Wall","-Wextra","-Werror",ROOT/"tools/bootstrap/test_verified_reuse.c",
                        ROOT/"tools/bootstrap/scopes.c",root/"host.o",obj,
                        "-Wl,--wrap=ailig_word_machine_v3,--wrap=ailig_word_machine_v5,--wrap=ailig_word_machine_v6,--wrap=ailig_word_machine_fixed",
                        "-o",root/"reuse"],check=True)
        subprocess.run([root/"reuse",root/"reuse.json"],check=True,timeout=30)
        for mode in ("1","2","3","4","5"):
            result=subprocess.run([root/"machine",mode],timeout=10)
            assert result.returncode == -signal.SIGILL, ("machine",mode,result.returncode)
        for mode in range(1,11):
            result=subprocess.run([root/"probe",str(mode)],timeout=10)
            assert result.returncode == -signal.SIGILL, (mode,result.returncode)
    print("PASS: explicit heap grant, lifetime and multiple allocations; ten terminal traps; bounded byte filter, region lifetimes and scalar/prefix runners")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reader",type=Path);p.add_argument("object",type=Path)
    args=p.parse_args()
    check(args.reader.resolve(),args.object.resolve())
