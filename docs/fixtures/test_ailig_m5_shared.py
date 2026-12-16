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

    def test_dynamic_c11_reference(self):
        fixtures = Path(__file__).resolve().parent
        examples = fixtures.parents[1] / "ailig/examples"
        module = g_memory_0_4.compile((examples / "m5_shared_dynamic.ailig").read_text())
        bindings = json.loads((examples / "m5_shared_dynamic.json").read_bytes())
        for args in ((1, 1), (1, 2), (2**64 - 1, 1)):
            for task, argument in zip(bindings["tasks"], args):
                task["argument"] = argument
            report = shared_cir_0_4.execute(module, bindings)["execution"]
            allowed = {tuple(o["results"] + o["cells"]) for o in report["outcomes"]}
            with tempfile.TemporaryDirectory() as directory:
                exe = Path(directory) / "reference"
                subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread",
                                "-DDYNAMIC_REFERENCE", f"-DTASK0_VALUE={args[0]}ULL",
                                f"-DTASK1_VALUE={args[1]}ULL", fixtures / "ailig_m5_shared.c",
                                "-o", exe], check=True, timeout=30)
                rows = subprocess.check_output([exe], text=True, timeout=20).splitlines()
                self.assertEqual(len(rows), 2000)
                self.assertLessEqual({tuple(map(int, row.split())) for row in rows}, allowed)

    def test_native_dynamic(self):
        self.check_dynamic("m5_shared_dynamic.ailig", [
            ("eq", (1, 1), (0, 0)), ("eq", (1, 2), (0, 0)), ("eq", (2, 2), (1, 1)),
            ("lt", (2**64 - 1, 1), (0, 0)), ("lt", (2, 2), (2**64 - 1, 2**64 - 1))])

    def test_native_nested(self):
        self.check_dynamic("m5_shared_nested.ailig", [
            ("eq", (1, 1), (0, 0)), ("eq", (4, 1), (0, 1)), ("eq", (1, 4), (1, 0)),
            ("eq", (2, 3), (1, 1)), ("eq", (2**64 - 1, 1), (2, 1)),
            ("lt", (1, 2), (0, 0))])

    def test_native_successive_calls(self):
        self.check_dynamic("m5_shared_dynamic.ailig", [
            ("eq", (1, 2), (0, 0)), ("eq", (1, 3), (0, 1))], repeat=True)

    def check_dynamic(self, example, cases, repeat=False):
        from ailig.validator import canonical_bytes

        fixtures = Path(__file__).resolve().parent
        examples = fixtures.parents[1] / "ailig/examples"
        source = (examples / example).read_text()
        if repeat:
            call = next(line for line in source.splitlines() if line.startswith("let result:"))
            source = source.replace(call, call.replace("result:", "prior:") + "\n" + call)
        bindings = json.loads((examples / "m5_shared_dynamic.json").read_bytes())
        assembler = Path(shutil.which("as")).resolve()
        pin = hashlib.sha256(assembler.read_bytes()).hexdigest()
        for opcode, args, initial in cases:
            for cell, value in zip(bindings["cells"], initial):
                cell["initial"] = value
            module = g_memory_0_4.compile(source.replace("u64.eq", "u64." + opcode))
            for task, argument in zip(bindings["tasks"], args):
                task["argument"] = argument
            report = shared_cir_0_4.execute(module, bindings)["execution"]
            allowed = {tuple(o["results"] + o["cells"]) for o in report["outcomes"]}
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                objects = [root / f"task{i}.o" for i in range(2)]
                for i, output in enumerate(objects):
                    path = root / "task.json"
                    path.write_bytes(canonical_bytes(dict(schema="ailig.shared-dynamic-native/0.1",
                                                          module=module, bindings=bindings, task=i)))
                    receipt = emit(path, fixtures / "ailig_m3_target_abi_0_1.json", assembler, pin,
                                   output, entry_symbol=f"ailig_task{i}", terminal_traps=True)
                    self.assertEqual(receipt["cir_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
                exe = root / "native"
                subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread",
                                "-DDYNAMIC_NATIVE", f"-DCELL_INITIAL={initial[0]}ULL",
                                f"-DSECOND_INITIAL={initial[1]}ULL", f"-DTASK0_VALUE={args[0]}ULL",
                                f"-DTASK1_VALUE={args[1]}ULL", fixtures / "ailig_m5_shared.c",
                                *objects, "-o", exe], check=True, timeout=30)
                rows = subprocess.check_output([exe], text=True, timeout=20).splitlines()
                self.assertEqual(len(rows), 2000)
                self.assertLessEqual({tuple(map(int, row.split())) for row in rows}, allowed)

    def test_dynamic_native_rejects_invalid_bindings(self):
        from ailig.backends.x86_64_scalar_0_1 import _dynamic_assembly

        examples = Path(__file__).resolve().parents[2] / "ailig/examples"
        bindings = json.loads((examples / "m5_shared_dynamic.json").read_bytes())
        module = g_memory_0_4.compile((examples / "m5_shared_dynamic.ailig").read_text())
        static = g_memory_0_4.compile((examples / "m5_shared_branch.ailig").read_text())
        envelope = dict(schema="ailig.shared-dynamic-native/0.1", module=module, bindings=bindings, task=0)
        for change in (dict(task=True), dict(task=2), dict(module=static), dict(extra=0),
                       dict(bindings=dict(bindings, schema="ailig.shared-bindings/0.1"))):
            with self.assertRaises(ValueError):
                _dynamic_assembly(dict(envelope, **change), "ailig_entry", True)

    def test_native_paired_observations(self):
        self.check_dynamic("m5_shared_paired.ailig", [
            ("eq", (1, 1), (0, 0)), ("eq", (4, 5), (1, 1)),
            ("eq", (2, 3), (0, 1)), ("eq", (4, 2), (1, 0)),
            ("lt", (1, 2), (2**64 - 1, 0)), ("lt", (2, 1), (0, 2**64 - 1))])


class PlatformTests(unittest.TestCase):
    def setUp(self):
        from ailig import platform_memory_0_4
        self.backend = platform_memory_0_4
        self.source = Path(__file__).resolve().parents[2]/"ailig/examples/m5_platform.json"
        self.program = json.loads(self.source.read_bytes())
        self.grants = {"mmio","port","volatile","dma","cache","trap","irq","mmu","context"}

    def test_contexts(self):
        self.assertEqual(self.source.read_bytes(), self.backend.canonical_bytes(self.program))
        result = self.backend.simulate(self.program, self.grants)
        trace = result["trace"]
        self.assertEqual(result["parked"], [0])
        self.assertEqual([e["value"] for e in trace if e["op"]=="volatile8_read"], [0,42,7])
        self.assertEqual(trace[1]["value"],123)
        self.assertEqual(trace[3]["flags"],514)
        self.assertEqual(trace[7]["hardware"],[4096,27,514,32768,35])
        self.assertEqual(trace[13]["cr2"],8192)
        self.assertEqual(trace[14]["cr3"],4096)
        self.assertTrue(trace[-1]["user"])

    def test_rejections(self):
        for grant in self.grants:
            with self.assertRaises(ValueError):
                self.backend.simulate(self.program, self.grants-{grant})
        for key, value in [("target","x86"),("effects",[]),("profile","hosted"),("asm","ret")]:
            with self.assertRaises(ValueError):
                self.backend.simulate(dict(self.program, **{key:value}), self.grants)
        for key, value in [("name","nop"),("inputs",[]),("output","u64"),("capability","port")]:
            items = self.program["intrinsics"].copy()
            items[0] = dict(items[0], **{key:value})
            with self.assertRaises(ValueError):
                self.backend.simulate(dict(self.program,intrinsics=items), self.grants)
        for idx,op,arg in [(0,"out16",65536),(0,"out16",True),(3,"switch",1),
                           (4,"pte_r_user",49),(4,"pte_rw",49),(4,"pte_none",48),
                           (6,"mask",0),(6,"out16",1),(6,"switch",1),(6,"pte_rw",49),
                           (7,"entry32",1),(8,"switch",2),(15,"resume",2),(19,"resume",1)]:
            steps = self.program["steps"].copy()
            steps[idx] = dict(op=op,arg=arg)
            with self.subTest(idx=idx, op=op), self.assertRaises(ValueError):
                self.backend.simulate(dict(self.program, steps=steps), self.grants)

    def test_elf(self):
        assembler = Path(shutil.which("as"))
        digest = hashlib.sha256(assembler.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            obj = Path(tmp)/"test.o"
            def build(pin):
                return self.backend.emit(self.program,self.grants,obj,assembler,pin)
            first = build(digest)
            self.assertEqual(first,build(digest))
            with self.assertRaises(ValueError):
                build("0"*64)
            self.assertEqual(first["elf_sha256"],hashlib.sha256(obj.read_bytes()).hexdigest())
            dis = subprocess.check_output(["objdump","-d",obj], text=True)
            for spec in self.program["intrinsics"]:
                self.assertIn("<ailig_"+spec["name"]+">:",dis)
            for opcode in ["invlpg","iretq","clflush","%cr3","%cr2","cli","sti","int3",
                           "mfence","lfence","%gs:0x0","$0x80","%r15"]:
                self.assertIn(opcode,dis)
            self.assertFalse(subprocess.check_output(["nm","-u",obj]))
            self.assertNotIn("R_X86",subprocess.check_output(["readelf","-r",obj],text=True))
            # Execute only unprivileged memory operations on ordinary local RAM.
            c = Path(tmp)/"ram.c"
            c.write_text("""
#include <stdint.h>
extern void ailig_publish(void*,uint64_t,uint32_t,uint32_t);
extern uint64_t ailig_status(void*);
extern void ailig_mmio16_write(void*,uint16_t);
extern uint16_t ailig_mmio16_read(void*);
int main(void) {
    uint64_t d[3]={0}, v=~0ULL;
    ailig_publish(d,123,4,5);
    ailig_mmio16_write(&v,0x1234);
    return d[0]!=123 || d[1]!=((5ULL<<32)|4) || ailig_status(d)!=1 ||
           v!=0xffffffffffff1234ULL || ailig_mmio16_read(&v)!=0x1234;
}
""")
            exe = Path(tmp)/"ram"
            subprocess.run(["cc",c,obj,"-o",exe],check=True)
            subprocess.run([exe],check=True)
