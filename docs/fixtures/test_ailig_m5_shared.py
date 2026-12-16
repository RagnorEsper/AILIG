"""Compare the compiled x86-64 tasks with the bounded SC and TSO outcome set."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from ailig import g_memory_0_4, shared_cir_0_4
from ailig.backends.x86_64_scalar_0_1 import emit
from ailig.shared_memory_0_4 import explore_shared, lower_shared


class NativeSharedTests(unittest.TestCase):
    def test_native_outcomes(self):
        fixtures = Path(__file__).resolve().parent
        sources = [fixtures.parents[1] / f"ailig/examples/m5_shared_{i}.ailig" for i in range(2)]
        program = json.loads((sources[0].parent / "m5_shared_tasks.json").read_bytes())
        self.assertEqual(lower_shared(program), [s.read_text() for s in sources])
        self.check_program(program)

    def test_native_shared_cir(self):
        examples = Path(__file__).resolve().parents[2] / "ailig/examples"
        module = g_memory_0_4.compile((examples / "m5_shared_cir.ailig").read_text())
        bindings = json.loads((examples / "m5_shared_bindings.json").read_bytes())
        self.check_program(shared_cir_0_4.specialize(module, bindings))

    def test_native_tso(self):
        path = Path(__file__).resolve().parents[2] / "ailig/examples/m5_shared_tso.json"
        program = json.loads(path.read_bytes())
        self.check_program(program)
        for task in program["tasks"]:
            task["operations"][0]["order"] = "relaxed"
            task["operations"][1]["order"] = "relaxed"
        self.check_program(program)
        for task in program["tasks"]:
            task["operations"].insert(1, dict(id="barrier", op="atomic.fence", order="seq_cst"))
        self.check_program(program)

    def check_program(self, program):
        fixtures = Path(__file__).resolve().parent
        report = explore_shared(program)["exploration"]
        allowed = {tuple(o["results"]) for o in report["outcomes"]}
        assembler = Path(shutil.which("as")).resolve()
        pin = hashlib.sha256(assembler.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            objects = [work / f"task{i}.o" for i in range(2)]
            for i, source in enumerate(lower_shared(program)):
                path = work / f"task{i}.ailig"
                path.write_text(source)
                receipt = emit(path, fixtures / "ailig_m3_target_abi_0_1.json", assembler, pin,
                               objects[i], source=True, entry_symbol=f"ailig_task{i}")
                self.assertEqual(receipt["cir_sha256"], report["tasks_sha256"][i])
            exe = work / "shared"
            subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread",
                            *[f"-DTASK{i}_VALUE={task['argument']}ULL" for i, task in enumerate(program["tasks"])],
                            fixtures / "ailig_m5_shared.c", *objects, "-o", exe], check=True, timeout=30)
            rows = subprocess.check_output([exe], text=True, timeout=20).splitlines()
            self.assertEqual(len(rows), 2000)
            self.assertLessEqual({tuple(map(int, row.split())) for row in rows}, allowed)

    def test_native_shared_branch(self):
        examples = Path(__file__).resolve().parents[2] / "ailig/examples"
        source = (examples / "m5_shared_branch.ailig").read_text()
        bindings = json.loads((examples / "m5_shared_bindings.json").read_bytes())
        module = g_memory_0_4.compile(source)
        for args in ((1, 1), (2, 2), (1, 2), (2**64 - 1, 1)):
            for task, argument in zip(bindings["tasks"], args):
                task["argument"] = argument
            self.check_program(shared_cir_0_4.specialize(module, bindings))
