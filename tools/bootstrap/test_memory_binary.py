"""Check the extended memory arithmetic against the Python compiler and real AMD64."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from ailig.backends.x86_64_scalar_0_1 import _assembly
from ailig.canonical import ValidationError, canonical_bytes
from ailig.g_memory_0_4 import compile

ROOT = Path(__file__).resolve().parents[2]

def run(reader, cmd, payload, accepted=True):
    result = subprocess.run([reader, cmd], input=payload, capture_output=True, timeout=30)
    assert (result.returncode == 0) == accepted, (cmd, result.returncode, result.stderr)
    return result.stdout

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader", type=Path)
    args = parser.parse_args()
    reader = args.reader.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        dst = Path(tmp)
        assemblies = []
        for mode in ("borrowed", "buffer", "span"):
            source = (ROOT / "tools/bootstrap/fixtures" / f"memory_binary_{mode}.ailig").read_text()
            for stage in range(6):
                value = f"binary{stage}:value" if stage < 5 else "final:value"
                variant = source.replace('"source":"final:value"', f'"source":"{value}"')
                raw = canonical_bytes(compile(variant))
                asm = _assembly(raw, terminal_traps=True, entry_symbol="ailig_entry",
                                split_function=None, partition=None, provider_raw=None,
                                export_provider=False)[0]
                wire = variant.encode()
                assert run(reader, "--validate", wire) == b"ok\n"
                assert run(reader, "--cir", wire) == raw
                assert run(reader, "--check-cir", raw) == b"ok\n"
                assert run(reader, "--asm", wire) == asm
                assert run(reader, "--asm-cir", raw) == asm
                path = dst / f"{mode}{stage}.s"
                path.write_bytes(asm.replace(b"ailig_entry", f"check_{mode}{stage}".encode()))
                assemblies.append(path)
            for invalid in (source.replace("u64.xor ", "u64.xor.invalid "),
                            source.replace('"name":"left","source":"binary3:value","type":"u64"',
                                           '"name":"left","source":"binary3:value","type":"ref"')):
                assert invalid != source
                try:
                    compile(invalid)
                except (ValidationError, ValueError):
                    pass
                else:
                    raise AssertionError("invalid memory operation accepted by Python")
                run(reader, "--validate", invalid.encode(), accepted=False)

        cycle = (ROOT / "tools/bootstrap/fixtures/gaps/borrowed_cycle.ailig").read_text()
        try:
            compile(cycle)
        except ValidationError as err:
            assert "must be acyclic" in str(err), err
        else:
            raise AssertionError("cyclic memory graph admitted into the frozen schema")
        run(reader, "--validate", cycle.encode(), accepted=False)

        harness = dst / "check.c"
        lines = ["#include <stdint.h>", "#include <assert.h>", "#include <stddef.h>"]
        for i in range(6):
            lines.extend([f"extern uint64_t check_borrowed{i}(uint64_t*,uint64_t*,uint64_t);",
                          f"extern uint64_t check_buffer{i}(uint64_t*,uint64_t);",
                          f"extern uint64_t check_span{i}(uint8_t*,uint64_t,uint64_t);"])
        lines += ['typedef uint64_t (*borrowed)(uint64_t*,uint64_t*,uint64_t);',
                  'typedef uint64_t (*buffer)(uint64_t*,uint64_t);',
                  'typedef uint64_t (*span)(uint8_t*,uint64_t,uint64_t);']
        for mode in ("borrowed", "buffer", "span"):
            lines.append(f"static {mode} {mode}_fn[]={{"+",".join(f"check_{mode}{i}" for i in range(6))+"};")
        lines += [
            "static uint64_t expected(uint64_t x,uint64_t y,unsigned i){",
            "uint64_t v[]={x-y,(x-y)*x,((x-y)*x)&y,(((x-y)*x)&y)|x,((((x-y)*x)&y)|x)^y,(((((x-y)*x)&y)|x)^y)+x};return v[i];}",
            "int main(void){",
            "uint64_t seed=UINT64_MAX,buf[32];uint8_t bytes[32];",
            "for(unsigned n=0;n<64;n++){",
            "seed=seed*6364136223846793005ULL+1;uint64_t x=seed,y=seed>>17,index=n%32;",
            "if(n==0){x=0;y=UINT64_MAX;}if(n==1){x=UINT64_MAX;y=2;}",
            "buf[index]=x;bytes[index]=(uint8_t)x;",
            "for(unsigned i=0;i<6;i++){uint64_t a=x,b=y;",
            "assert(borrowed_fn[i](&a,&b,1)==expected(x+1,y,i));",
            "assert(a==expected(x+1,y,4)&&b==y);",
            "assert(buffer_fn[i](buf,index)==expected(x,index,i));",
            "assert(span_fn[i](bytes,32,index)==expected((uint8_t)x,index,i));",
            "}}return 0;}"
        ]
        harness.write_text("\n".join(lines)+"\n")
        exe = dst / "check"
        subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", str(harness),
                        *map(str, assemblies), "-o", str(exe)], check=True)
        subprocess.run([exe], check=True)
    print("PASS: 90 CLI oracle comparisons, 7 rejection cases, 1152 AMD64 executions")

if __name__ == "__main__":
    main()
