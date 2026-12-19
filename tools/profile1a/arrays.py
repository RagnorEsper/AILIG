"""Experimental fixed-array ABI, with the entire batch in AILIG."""
import random
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

from tools.bench import pilot
from tools.bench.corpus import batch_case, vectors
from tools.profile1a.native import BOUNDARY, HERE, compile_kernel

DRIVER = r"""
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern uint64_t ailig_entry(const void *, uint64_t, uint64_t);
int main(int argc, char **argv) {
    uint64_t words[128] = {0};
    if (argc < 4 || argc > 131) return 2;
    for (int i = 3; i < argc; ++i) words[i-3] = strtoull(argv[i], NULL, 10);
    uint64_t n = argc - 3;
    if (!strcmp(argv[1], "short")) --n;
    if (!strcmp(argv[1], "long")) ++n;
    printf("%" PRIu64 "\n", ailig_entry(!strcmp(argv[1], "null") ? NULL :
           !strcmp(argv[1], "unaligned") ? (const void *)((char *)words + 1) : words,
           strtoull(argv[2], NULL, 10), n));
    return 0;
}
"""


def check(tmp, exe, args, expected):
    result = subprocess.run([exe, *args], cwd=tmp, capture_output=True, timeout=5)
    wanted = (-signal.SIGILL, b"") if expected is None else (0, f"{expected}\n".encode())
    if (result.returncode, result.stdout) != wanted:
        raise ValueError((exe.name, result.returncode, result.stdout, expected))


def prepare(tmp):
    archive = tmp / "source.tar"
    if pilot.output("git", "rev-parse", pilot.REFERENCE + ":ailig") != pilot.TREE:
        raise ValueError("reference drift")
    subprocess.run(["git", "archive", "--output", archive, pilot.REFERENCE, "ailig"],
                   cwd=pilot.ROOT, check=True)
    shutil.unpack_archive(archive, tmp, filter="data")
    for name in ("narrow.patch", "arrays.patch"):
        subprocess.run(["git", "apply", HERE / name], cwd=tmp, check=True)


def run(tmp):
    prepare(tmp)
    (tmp / "driver.c").write_text(r"""
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
extern uint64_t ailig_entry(uint64_t, uint64_t);
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    printf("%" PRIu64 "\n", ailig_entry(strtoull(argv[3], NULL, 10), strtoull(argv[2], NULL, 10)));
    return 0;
}
""")
    compile_kernel(tmp, "unsafe_cast", BOUNDARY, b"requires a terminal trap", traps=False)
    cast = compile_kernel(tmp, "cast", BOUNDARY)
    rng = random.Random(178)
    for bits in (32, 64):
        for _ in range(64):
            value = rng.getrandbits(bits)
            check(tmp, cast, ["cast", "42", str(value)], 42 if value < 2**32 else None)
    for task, cases in vectors().items():
        src = (pilot.HERE / (task + ".ailig")).read_text()
        src = src.replace("ailig 0.3", "ailig 0.4", 1).replace("profile pure", "profile freestanding", 1)
        if task == "expr":
            oversized = pilot.batch_source(task, src, 1).replace("array<u64,1>", "array<u64,129>")
            compile_kernel(tmp, "oversized", oversized, b"expected standalone array")
        for n in (1, 16, 128):
            text = pilot.batch_source(task, src, n)
            if n == 1:
                compile_kernel(tmp, "unsafe_array", text, b"terminal traps", traps=False)
                compile_kernel(tmp, "wrong", text, b"must encode", symbol="ailig_array_v1_2")
                compile_kernel(tmp, "reserved", src, b"reserved array", symbol="ailig_array_v1_1")
            symbol = f"ailig_array_v1_{n}"
            (tmp / "driver.c").write_text(DRIVER.replace("ailig_entry", symbol))
            exe = compile_kernel(tmp, task + str(n), text, symbol=symbol)
            for mode in ("null", "short", "long", "unaligned"):
                check(tmp, exe, [mode, "0", *(["0"] * n)], None)
            for start in range(len(cases)):
                case = batch_case(task, cases[start:] + cases[:start], n)
                raw = bytes.fromhex(case["data_hex"])
                words = [str(int.from_bytes(raw[j:j+8], "little")) for j in range(0, len(raw), 8)]
                check(tmp, exe, ["run", "0", *words], case["expected"])
            print(task, n, "ok")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory))
