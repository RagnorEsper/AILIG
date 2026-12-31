"""Generate and run native Flow differential tests on Linux x86-64."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

from ailig import g_flow_0_5 as flow, hosted_flow_0_4 as host
from ailig.backends.flow_x86_64_0_5 import assembly, replay_assembly
from ailig.canonical import canonical_hash

EXAMPLES = Path(__file__).resolve().parents[2] / "ailig/examples"


def generate(directory):
    programs = [flow.compile((EXAMPLES / "m7_base.flow").read_text())]
    for code in (
        "const 9;push;const 3;push;get 0;max 12;min 10;add 8;sub 1;mul 3",
        "const 1;push;length;push;pop;clear;sum",
        "alloc 16;fill 255;load_be 1;store_le 7;load_le 7;free",
        "alloc 8;const 42;store_be 0;load_le 0;free",
        "alloc 8;free;alloc 8;load_be 0", "pop", "get 0", "free", "fill 3",
        "alloc 1;alloc 2", "alloc 8;store_le 1", "alloc 8;byte 8",
        "const 18446744073709551615;add 1", "sub 1",
        "const 18446744073709551615;mul 2",
        "const 18446744073709551615;push;const 1;push;sum",
    ):
        programs.append(flow.compile("ailig flow 0.5\nprofile freestanding\nfn main\n"
                                     + code.replace(";", "\n") + "\nend\n"))
    hosted = flow.compile((EXAMPLES / "m7_hosted.flow").read_text(),
                          host.example(EXAMPLES)["imports"])
    code = ['#include <stdint.h>', '#include <string.h>', '#include <stdio.h>',
            'typedef uint64_t U;', 'typedef int (*Fn)(void*,const char*,unsigned,U*);']
    calls = []
    for i, program in enumerate(programs + [hosted]):
        name = f"flow{i}"
        text = assembly(program).replace("ailig_flow", name)
        (directory / (name + ".s")).write_bytes(text.encode())
        code.append(f"extern int {name}(U*,Fn,void*);")
        if program is hosted:
            break
        result = flow.run(program)
        status = int(result["status"] != "succeeded")
        expected = 99 if status else result["value"]
        calls.append(f"out=99; if ({name}(&out,0,0)!={status} || out!={expected}ULL) return {i+1};")
    receipt = json.loads((EXAMPLES.parents[1] / "bootstrap/flow-receipt.json").read_bytes())
    (directory / "replay.s").write_bytes(replay_assembly(hosted, receipt).encode())
    code.append("extern int ailig_replay(U*);")
    code.append(f'#define HOSTED {name}')
    code.append(f'#define DIGEST "{canonical_hash(hosted)}"')
    code.append("""
/* Deterministic mock. No authority, files or clock access. */
static int dispatch(void *ctx, const char *digest, unsigned index, U *out) {
    int *pos = ctx;
    unsigned order[] = {0,1,0,0};
    U values[] = {5,7,3,11};
    if (*pos < 0 || *pos >= 4 || strcmp(digest,DIGEST) || index != order[*pos]) return 1;
    *out = values[(*pos)++];
    return 0;
}
int main(void) {
    U out;
""")
    code.extend(calls)
    code.append("""
    if (ailig_replay(&out) || out!=10 || !ailig_replay(0)) return 89;
    puts("Verified read/clock receipt: native replay returned 10");
    int pos = -1;
    out = 99;
    if (HOSTED(&out,0,0)!=2 || out!=99) return 90;
    if (HOSTED(&out,dispatch,&pos)!=2 || out!=99) return 91;
    pos = 0;
    if (HOSTED(&out,dispatch,&pos) || out!=8 || pos!=4) return 92;
    puts("Flow: differential cases, both branches, ordered imports and denials passed");
    return 0;
}
""")
    (directory / "test.c").write_bytes("\n".join(code).encode())


class NativeFlowTests(unittest.TestCase):
    def test_tampered_receipt(self):
        program = flow.compile((EXAMPLES / "m7_hosted.flow").read_text(),
                               host.example(EXAMPLES)["imports"])
        r = json.loads((EXAMPLES.parents[1] / "bootstrap/flow-receipt.json").read_bytes())
        with self.assertRaises(ValueError):
            replay_assembly(program, dict(r, value=11))
        r["events"].reverse()
        with self.assertRaises(ValueError):
            replay_assembly(program, r)

    def test_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(root)
            subprocess.run(["cc", "-Wall", "-Werror", "test.c", *sorted(root.glob("*.s")),
                            "-o", "test"], cwd=root, check=True)
            subprocess.run([root / "test"], check=True, timeout=10)
