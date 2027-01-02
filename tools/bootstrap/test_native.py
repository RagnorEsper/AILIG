"""Run the same functional cases against native recognizers."""
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ailig import g_memory_0_4
from ailig.backends.x86_64_scalar_0_1 import _assembly, canonical_bytes
from tools.bootstrap import native
from tools.bootstrap.lower import compile_tokens
from tools.bootstrap.replay import replay


def check_direct_link(test, root):
    # Start only from the emitted assembly and its matching object. Make
    # accidental cc/cpp, Python or Rust dependencies visible even on CI.
    stage = root / "direct stage"
    stage.mkdir()
    for suffix in ("s", "o"):
        shutil.copyfile(root / f"bootstrap.{suffix}", stage / f"bootstrap.{suffix}")
    tools = root / "bin"
    tools.mkdir()
    for tool in ("as", "ld", "mkdir", "dirname", "cat", "cmp", "nm", "grep"):
        (tools / tool).symlink_to(shutil.which(tool))

    def audit(obj, out):
        return subprocess.run(["/bin/sh", "tools/bootstrap/audit_host.sh", obj, out],
                              cwd=native.ROOT, env={"PATH": str(tools)}, timeout=90,
                              capture_output=True, text=True)

    obj = stage / "bootstrap.o"
    report = root / "direct audit"
    result = audit(obj, report)
    test.assertIn(result.returncode, (0, 1), result.stderr)
    imports = {line.split()[-1] for line in (report / "imports").read_text().splitlines()}
    # New imports are regressions. Passing this baseline with remaining
    # imports must never certify independence.
    test.assertLessEqual(imports, {"layout_validate_tokens", "layout_process_cir",
                                   "layout_freestanding_source"})
    test.assertEqual(result.returncode, int(bool(imports)), result.stderr)
    print("Direct link, remaining imports:", sorted(imports), flush=True)
    extra = root / "extra.o"
    mixed = stage / "mixed.o"
    subprocess.run(["cc", "-c", "-x", "c", "-", "-o", extra], check=True,
                   input=b"int extra_host_code(void) { return 1; }")
    subprocess.run(["ld", "-r", "-o", mixed, obj, extra], check=True)
    contaminated = audit(mixed, root / "mixed audit")
    test.assertEqual(contaminated.returncode, 2)
    test.assertIn("object differs from stage assembly", contaminated.stderr)


class NativeTests(unittest.TestCase):
    @unittest.skipUnless(platform.system() == "Linux", "uses GNU object tools")
    def test_native_plan_bindings(self):
        import re
        from tools.bootstrap.selector_registry import rule_word
        # Compare the compiled reachability report as well as the generator.
        # A symbol count is compiler dependent. A C rule callback is a regression.
        report = subprocess.check_output(
            ["sh", "tools/bootstrap/audit_host_closure.sh", "--detail"],
            cwd=native.ROOT, text=True, timeout=90)
        roots = re.findall(r"^(layout_\w+) [0-9]+$", report, re.M)
        if roots:
            counts = re.findall(r"^.*: ([0-9]+) C step callbacks$", report, re.M)
            self.assertEqual(len(counts), len(roots) + 1)
            self.assertEqual(set(counts), {"0"})
        else:
            self.assertEqual(report.count("absent in C"), 3)
        self.assertNotRegex(report, r"(?m)^\s*\d+ sha_no_resize$")
        self.assertEqual(rule_word("jsonplan", 9, 111), 1135)
        self.assertEqual(rule_word("sourceeffects", 9, 111), 111)
        self.assertEqual(rule_word("shadigestplan", 9, 900), 2004)
        self.assertEqual(rule_word("cirscalareffectverified", 9, 900), 2122)
        self.assertEqual(rule_word("fieldplan", 21, 0x210000 | 199), 0x210000 | 1223)
        self.assertEqual(rule_word("fieldplan", 1, 199), 199)
        with self.assertRaises(ValueError):
            rule_word("fieldplan", 9, 65535)

    @unittest.skipUnless(platform.system() == "Linux", "uses GNU cp and sha256sum")
    def test_bootstrap_source_snapshot(self):
        from tools.bootstrap.compare_readers import component_sources
        from tools.bootstrap.prepare_m9 import DIGEST, EXPORTS
        self.assertEqual({path.stem for path in component_sources()}, set(native.COMPONENTS))
        self.assertEqual({name: set(entries) for name, entries in EXPORTS.items()},
                         {name: set(entries) for name, entries in native.COMPONENTS.items()})
        subprocess.run([sys.executable, "tools/bootstrap/generate_index_plans.py", "--check"],
                       cwd=native.ROOT, check=True, timeout=60)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            first=root/"first"
            second=root/"second"
            script="tools/bootstrap/snapshot_sources.sh"
            subprocess.run(["sh",script,first],cwd=native.ROOT,check=True)
            subprocess.run(["sh",script,second],cwd=first,check=True)
            direct = root / "direct"
            subprocess.run(["sh", script, direct, "--no-c"], cwd=first, check=True)
            paths = {p.name for p in (direct / "tools/bootstrap").iterdir()}
            self.assertEqual(paths, {"linux_runtime.inc", "graph_dispatch.S", "audit_host.sh",
                                     "compile_storage.sh", "snapshot_sources.sh", "rebuild.sh"})
            # A self-consistent input directory cannot replace the pinned manifest.
            wrong = root / "wrong"
            wrong.mkdir()
            hashes = (first / "bootstrap/m9-inputs.sha256").read_text().splitlines()
            (wrong / "package.sha256").write_text(DIGEST + "\n")
            (wrong / "SHA256SUMS").write_text(next(h for h in hashes if h.endswith("  package.sha256"))+"\n")
            subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=wrong, check=True)
            reject = subprocess.run(["sh", "tools/bootstrap/from_m9.sh", wrong, root / "reject"],
                                    cwd=first, capture_output=True, timeout=15)
            self.assertEqual(reject.returncode, 2)
            self.assertIn(b"m9-inputs.sha256", reject.stdout + reject.stderr)
            self.assertFalse((root / "reject/tmp").exists())
            # Stage-only diagnostics must enforce the same pinned manifest.
            for option in ("--stage1-only", "--unknown"):
                bad = root / option
                run = subprocess.run(["sh", "tools/bootstrap/from_m9.sh", wrong, bad, option],
                                     cwd=first, capture_output=True, timeout=15)
                self.assertEqual(run.returncode, 2)
                if option == "--stage1-only":
                    self.assertIn(b"m9-inputs.sha256", run.stderr)
                self.assertFalse((bad / "tmp").exists())
            component=Path("bootstrap/layoutplans.ailig")
            expected=(second/component).read_bytes()
            self.assertEqual(expected,(native.ROOT/component).read_bytes())
            (first/component).write_bytes(b"changed after snapshot")
            self.assertEqual(expected,(second/component).read_bytes())
            subprocess.run(["sha256sum","-c","source-inputs.sha256"],cwd=second,
                           stdout=subprocess.DEVNULL,check=True)

    @unittest.skipUnless(platform.system() == "Linux", "uses GNU ld allocation wrappers")
    def test_output_allocations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native.build(root)
            from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
            scalar_source = """ailig 0.3
module bootstrap.module
profile pure
fn helper(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64,g:u64,h:u64) -> u64
  block entry(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64,g:u64,h:u64)
    return h
end
export fn main(a:u64,b:u64,c:u64) -> u64
  block entry(a:u64,b:u64,c:u64)
    let value:u64 = call helper a a a a a a a c
    let flag:bool = u64.lt a b
    branch flag then first(value) else other(a)
  block first(v:u64)
    return v
  block other(v:u64)
    return v
end
"""
            scalar_cir = root / "scalar.json"
            scalar_cir.write_bytes(canonical_bytes(compile_g_structured_0_3(scalar_source)[2]))
            configs = [("portable", [])]
            if platform.machine() == "x86_64":
                entry = root / "entry.o"
                subprocess.run(["cc", "-Dmain=reader_main", "-c", "tools/bootstrap/linux_host.S",
                                "-o", entry], check=True, cwd=native.ROOT)
                configs.append(("native", ["-DAILIG_NATIVE_TEMP", entry,
                                           "-Wl,--wrap=ailig_temp_resize"]))
            for backend, flags in configs:
                subprocess.run(["cc", *flags, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                                "tools/bootstrap/test_output.c", "tools/bootstrap/scopes.c",
                                root / "bootstrap.o", "-Wl,-z,noexecstack,--wrap=malloc,--wrap=calloc",
                                "-Wl,--wrap=realloc,--wrap=free", "-o", root / "ownership"],
                               cwd=native.ROOT, check=True)
                # Exercise the same fault points once per linked backend.
                with self.subTest(backend=backend, fixture="shared"):
                    subprocess.run([root / "ownership", "--shared"], check=True, timeout=300)
                if backend == "native":
                    with self.subTest(backend=backend, fixture="validation-only"):
                        subprocess.run([root / "ownership", "--validate",
                                        native.ROOT / "bootstrap/storage/cell_mark.ailig"],
                                       check=True, timeout=180)
                with self.subTest(backend=backend, fixture="scalar-call-edge"):
                    subprocess.run([root / "ownership", "--cir", scalar_cir], check=True, timeout=180)
                for fixture in ("bootstrap/storage/slot_write.ailig", "bootstrap/storage/slot_read.ailig",
                                "bootstrap/storage/cell_copy.ailig", "bootstrap/storage/cell_replace.ailig", "bootstrap/storage/cell_start.ailig", "bootstrap/storage/cell_mark.ailig", "bootstrap/storage/word_read.ailig", "bootstrap/storage/word_read8.ailig", "bootstrap/storage/span_read.ailig", "bootstrap/storage/span_write.ailig",
                                "ailig/examples/m4_stack_u64.ailig", "ailig/examples/m9_record_copy.ailig"):
                    with self.subTest(backend=backend, fixture=fixture):
                        subprocess.run([root / "ownership", native.ROOT / fixture],
                                       check=True, timeout=180)

    @unittest.skipUnless(platform.system() == "Linux" and platform.machine() == "x86_64",
                         "Linux AMD64 output mappings")
    def test_output_arena(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native.build(root)
            entry = root / "entry.o"
            subprocess.run(["cc", "-Dmain=reader_main", "-c", "tools/bootstrap/linux_host.S",
                            "-o", entry], check=True, cwd=native.ROOT)
            imports = subprocess.check_output(["nm", "-u", entry], text=True)
            self.assertNotIn("layout_output_release", imports)
            self.assertNotIn(" free", imports)
            subprocess.run(["cc", "-DAILIG_NATIVE_TEMP", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-Wl,-z,noexecstack", "tools/bootstrap/test_arena.c",
                            "tools/bootstrap/scopes.c", entry, root / "bootstrap.o",
                            "-o", root / "arena"], check=True, cwd=native.ROOT)
            subprocess.run([root / "arena", native.ROOT / "bootstrap/storage/slot_write.ailig"],
                           check=True, timeout=20)

    @unittest.skipUnless(platform.system() == "Linux" and platform.machine() == "x86_64",
                         "Linux AMD64 runtime contracts")
    def test_runtime_contracts(self):
        from tools.bootstrap.audit_runtime import check
        from tools.bootstrap.storage import link
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native.build(root, keep_assembly=True)
            check_direct_link(self, root)
            link(root,root/"reader")
            check(root/"reader",root/"bootstrap.o")


class ReplayTests(unittest.TestCase):
    def test_rebuild(self):
        # Only the initial pass of each build may use the reference parser and emitter.
        from ailig import g_structured_parser_0_3 as reference
        with patch.object(reference, "compile_g_structured_0_3",
                          wraps=reference.compile_g_structured_0_3) as parser:
            with patch.object(native, "assembly", wraps=native.assembly) as emitter:
                report = replay()
        self.assertEqual(emitter.call_count, 2 * len(native.COMPONENTS))
        self.assertEqual(set(report["assembly"]), set(native.COMPONENTS) | {"slot_read", "slot_write", "cell_read", "cell_write", "cell8_read", "cell8_write", "cell32_read", "cell32_write", "cell_add", "cell_copy", "cell_replace", "cell_start", "cell_mark", "word_read", "word_read8", "span_read", "span_write"})
        self.assertEqual(parser.call_count, 2 * len(native.COMPONENTS))
        self.assertEqual(len(report["runs"]), 2)
        self.assertEqual(len({h for run in report["runs"] for h in run}), 1)


class CleanChainTests(unittest.TestCase):
    def test_rebuild_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native.build(root)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-Wl,-z,noexecstack", "tools/bootstrap/test_json.c",
                            root / "bootstrap.o", "-o", root / "test-json"],
                           cwd=native.ROOT, check=True)
            subprocess.run([root / "test-json", native.ROOT / "bootstrap/storage/slot_write.ailig"],
                           check=True, timeout=15)
            seed = root / "stage1"
            native.storage.link(root, seed)
            check_slot_capacity(self, seed)
            from tools.bootstrap.probe_inputs import prepare
            fixtures = root / "probes"
            prepare(fixtures)
            out = root / "clean builds"
            command = ["sh", "tools/bootstrap/rebuild.sh", seed, out]
            # A Python timeout kills just the shell. GNU timeout also signals
            # the two chains and their compilation groups on deadline.
            subprocess.run(["timeout", "--kill-after=30s", "4h", *command],
                           cwd=native.ROOT, check=True)
            subprocess.run(["sh", "tools/bootstrap/test_tokens.sh",
                            out / "run1/stage2/bootstrap.o", seed, root / "raw"],
                           cwd=native.ROOT, check=True, timeout=30)
            check_reader_buffers(self, seed, root / "buffers-stage1")
            from tools.bootstrap.audit_composition import check
            self.assertEqual(check(seed, supported_only=True), 0)
            from tools.bootstrap.audit_dynamic_capacity import check as check_dynamic_capacity
            check_dynamic_capacity(seed)
            expected = (out / "run1/stage2/reader").read_bytes()
            reader = out / "run1/stage2/reader"
            subprocess.run([sys.executable, "-m", "tools.bootstrap.test_memory_binary", reader],
                           cwd=native.ROOT, check=True, timeout=60)
            self.assertEqual(subprocess.check_output(["nm", "-u", reader]), b"")
            symbols = subprocess.check_output(["nm", reader], text=True).splitlines()
            names = {line.split()[-1] for line in symbols}
            self.assertIn("_start", names)
            self.assertFalse(names & {"__libc_start_main", "qsort", "snprintf", "vsnprintf",
                                      "__isoc99_sscanf", "free", "realloc", "abort"})
            self.assertTrue(expected.startswith(b"\x7fELF"))
            for run in ("run1", "run2"):
                for stage in ("stage2", "stage3"):
                    directory = out / run / stage
                    self.assertEqual((directory / "reader").read_bytes(), expected)
                    check_reader_buffers(self, directory / "reader", directory / "buffers")
                    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=directory,
                                   check=True, stdout=subprocess.DEVNULL)
                    for script in ("probe", "test_memory", "test_records", "test_buffers", "test_diagnostics", "test_amd64"):
                        subprocess.run(["sh", f"tools/bootstrap/{script}.sh", directory / "reader",
                                        fixtures, directory / script], cwd=native.ROOT,
                                       check=True, timeout=30)
            # An existing directory must never be reused as a clean run.
            self.assertNotEqual(subprocess.run(command, cwd=native.ROOT,
                                               capture_output=True).returncode, 0)


class RecognizerTests(unittest.TestCase):
    def test_native_cases(self):
        from tools.bootstrap import test_body, test_flow, test_graph, test_module, test_scan, test_signature
        with tempfile.TemporaryDirectory() as directory:
            lib, _ = native.build(Path(directory))
            module = native.recognizer(lib)
            graph = module.graph
            pairs = [(test_scan.ScanTests, graph.reader.scanner),
                     (test_signature.SignatureTests, graph.reader),
                     (test_flow.FlowTests, graph.flow), (test_body.BodyTests, graph.body),
                     (test_graph.GraphTests, graph), (test_module.ModuleTests, module)]
            for case, component in pairs:
                for method in unittest.defaultTestLoader.getTestCaseNames(case):
                    with self.subTest(case=case.__name__, method=method):
                        test = case(method)
                        # Inject the native callbacks instead of compiling the two oracles.
                        vars(test).update(vars(component))
                        if case is test_body.BodyTests:
                            test.validate_module = module.validate
                        test.setUp()
                        getattr(test, method)()

    def test_lowering(self):
        source = b"""ailig 0.3
# scalar diagnostic fixture
module check
profile pure
export fn f(value:u64) -> u64
  block entry(value:u64)
    let param:u64 = 3
    let n:u64 = u64.add.wrapping value param
    return n
end
"""
        from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
        with tempfile.TemporaryDirectory() as directory:
            module = native.recognizer(native.build(Path(directory))[0])
            self.assertEqual(compile_tokens(module, source), compile_g_structured_0_3(source.decode())[2])
            with self.assertRaises(ValueError):
                compile_tokens(module, source.replace(b"return n", b"return unknown"))
            with self.assertRaises(ValueError):
                compile_tokens(module, source.replace(b"u64", b"u8"))


# Shared backend and native reader probes. The pinned M9 is audited separately.
FIXTURES = Path(__file__).with_name("fixtures")


def source(name):
    return (FIXTURES / (name + ".ailig")).read_text(encoding="utf-8")


def compile_source(text, symbol="ailig_entry", traps=True, startup=False):
    raw = canonical_bytes(g_memory_0_4.compile(text))
    return _assembly(raw, terminal_traps=traps, entry_symbol=symbol,
                     split_function=None, partition=None, provider_raw=None,
                     export_provider=False, laboratory_startup=startup)[0]


HARNESS = r"""
#define _GNU_SOURCE
#include <stdint.h>
#include <sys/mman.h>
#include <unistd.h>
#include <sys/resource.h>
extern uint64_t ailig_cell(uint64_t *,uint64_t);
extern uint64_t ailig_index(uint64_t *,uint64_t);
extern uint64_t ailig_local(uint64_t,uint64_t);
extern uint64_t ailig_short(uint64_t,uint64_t);
extern uint64_t ailig_put(uint64_t *,uint64_t,uint64_t);
extern uint64_t ailig_write(uint64_t *,uint64_t);
extern uint8_t ailig_cell8_read(const uint8_t *,uint8_t);
extern uint8_t ailig_cell8_write(uint8_t *,uint8_t);
extern uint32_t ailig_cell32_read(const uint32_t *,uint32_t);
extern uint32_t ailig_cell32_write(uint32_t *,uint32_t);
extern uint64_t ailig_cell_add(uint64_t *,uint64_t);
extern uint64_t ailig_cell_replace(uint64_t *,uint64_t);
extern uint64_t ailig_cell_mark(uint64_t *,uint64_t *,uint64_t);
extern uint64_t ailig_cell_start(uint64_t *,uint64_t *,uint64_t);
extern uint64_t ailig_cell_copy(uint64_t *,const uint64_t *);
extern uint64_t ailig_word_read(const uint8_t *,uint64_t);
extern uint64_t ailig_word_read8(const uint8_t *,uint64_t);
extern uint64_t ailig_span_read(const uint8_t *,uint64_t,uint64_t);
extern uint64_t ailig_span_write(uint8_t *,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_span_len(const uint8_t *,uint64_t,uint64_t);
extern uint64_t ailig_span_size(const uint8_t *,uint64_t,uint64_t);
extern uint64_t ailig_byte_index(const uint8_t *,uint64_t);
int main(int argc, char **argv) {
    struct rlimit core = {0,0};
    if (setrlimit(RLIMIT_CORE,&core)) return 99;
    uint64_t values[32];
    for (unsigned i=0; i<32; ++i) values[i]=UINT64_MAX-i;
    if (argc == 2) {
        switch (argv[1][0]) {
            case 'a': ailig_index(values,32); break;
            case 'b': ailig_index(values,UINT64_MAX); break;
            case 'c': ailig_local(0,32); break;
            case 'd': ailig_local(0,UINT64_MAX); break;
            case 'e': ailig_cell(0,7); break;
            case 'f': ailig_index((uint64_t *)((char *)values+1),0); break;
            case 'g': ailig_index((uint64_t *)(UINTPTR_MAX-7),0); break;
            case 'h': ailig_short(0,3); break;
            case 'j': ailig_put(values,32,7); break;
            case 'k': ailig_put(values,UINT64_MAX,7); break;
            case 'l': ailig_put(0,0,7); break;
            case 'i': ailig_write(values,32); break;
            case 'm': ailig_cell8_read(0,0); break;
            case 'n': ailig_cell32_read((uint32_t *)((char *)values+1),0); break;
            case 'o': ailig_cell32_write(0,1); break;
            case 'p': ailig_cell8_write(0,1); break;
            case 'q': ailig_cell_add(0,1); break;
            case 'r': ailig_cell_add((uint64_t *)((char *)values+1),1); break;
            case 's': ailig_cell_copy(values,values); break;
            case 't': ailig_cell_copy(values,0); break;
            case 'u': ailig_cell_copy(values,(uint64_t *)((char *)values+1)); break;
            case 'v': ailig_cell_copy((uint64_t *)(UINTPTR_MAX-3),values); break;
            case 'w': ailig_cell_replace(0,1); break;
            case 'x': ailig_cell_start(values,values,1); break;
            case 'y': ailig_cell_mark(values,values,1); break;
            case 'z': ailig_word_read(0,0); break;
            case 'A': ailig_word_read8((uint8_t *)(UINTPTR_MAX-6),0); break;
            case 'B': ailig_byte_index((uint8_t *)values,8); break;
            case 'C': ailig_byte_index((uint8_t *)values,UINT64_MAX); break;
            case 'D': ailig_span_read(0,0,0); break;
            case 'E': ailig_span_read(0,1,0); break;
            case 'F': ailig_span_read((uint8_t *)(UINTPTR_MAX-1),3,0); break;
            case 'G': ailig_span_read((uint8_t *)values,8,8); break;
            case 'H': ailig_span_write((uint8_t *)values,1,UINT64_MAX,99); break;
            case 'I': ailig_span_write(0,0,0,1); break;
            case 'J': ailig_span_write((uint8_t *)(UINTPTR_MAX-1),4,0,1); break;
            case 'K': ailig_span_size(0,1,0); break;
            case 'L': ailig_span_size((uint8_t *)(UINTPTR_MAX-1),3,0); break;
        }
        return 90;
    }
    for (unsigned i=0; i<32; ++i) {
        if (ailig_index(values,i)!=UINT64_MAX-i || ailig_local(99,i)!=i) return 1;
    }
    if (ailig_cell(&values[0],42)!=42 || values[0]!=42) return 2;
    if (ailig_write(values,31)!=31 || values[31]!=31 || values[30]!=UINT64_MAX-30) return 3;
    if (ailig_put(values,31,UINT64_MAX)!=UINT64_MAX || values[31]!=UINT64_MAX ||
        values[30]!=UINT64_MAX-30 || ailig_put(values,0,77)!=77 || values[0]!=77) return 5;
    if (ailig_short(0,0)!=UINT64_MAX || ailig_short(0,2)!=17) return 4;
    if (ailig_cell_add(values,UINT64_MAX)!=76 || values[0]!=76 || values[1]!=UINT64_MAX-1) return 7;
    if (ailig_cell_copy(values,values+1)!=UINT64_MAX-1 || values[0]!=values[1]) return 8;
    if (ailig_cell_replace(values,values[0])!=UINT64_MAX-1 ||
        ailig_cell_replace(values,13)!=UINT64_MAX-1 || values[0]!=13 || values[1]!=UINT64_MAX-1) return 9;
    if (ailig_cell_start(values,values+1,42)!=42 || values[0]!=42 || values[1]!=42 || values[2]!=UINT64_MAX-2) return 10;
    if (ailig_cell_mark(values,values+1,42)!=42 || values[0]!=42 || values[1]!=42 ||
        ailig_cell_mark(values,values+1,43)!=43 || values[0]!=43 || values[1]!=43 || values[2]!=UINT64_MAX-2) return 11;
    uint8_t bytes[]={19,0,43};
    uint32_t words[]={0x12345678,0,0x87654321};
    for (unsigned i=0;i<256;i++) {
        uint32_t word=UINT32_MAX-i*0x1010101u;
        if (ailig_cell8_write(bytes+1,(uint8_t)i)!=i || ailig_cell8_read(bytes+1,0)!=i ||
            bytes[0]!=19 || bytes[2]!=43 ||
            ailig_cell32_write(words+1,word)!=word || ailig_cell32_read(words+1,0)!=word ||
            words[0]!=0x12345678 || words[2]!=0x87654321) return 6;
    }
    /* Exercise every byte value, unaligned input, and exact page-end extent. */
    uint8_t pattern[18]={0};
    for (unsigned i=0;i<256;i++) {
        uint64_t expected=0;
        for (unsigned j=0;j<8;j++) {
            pattern[j+1]=(uint8_t)(i+j*31);
            expected|=(uint64_t)pattern[j+1]<<(8*j);
        }
        if (ailig_word_read(pattern+1,0)!=(uint32_t)expected ||
            ailig_word_read8(pattern+1,0)!=expected) return 12;
        for (unsigned j=0;j<8;j++)
            if (ailig_byte_index(pattern+1,j)!=pattern[j+1]) return 13;
    }
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 14;
    uint8_t *mem=mmap(0,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 15;
    for (unsigned j=0;j<8;j++) mem[page-8+j]=(uint8_t)(j+1);
    if (ailig_word_read(mem+page-4,0)!=UINT32_C(0x08070605) ||
        ailig_word_read8(mem+page-8,0)!=UINT64_C(0x0807060504030201)) return 16;
    if (ailig_span_size(0,0,0)!=0 || ailig_span_size(mem,0,99)!=0) return 21;
    for (unsigned n=1;n<=8;n++) {
        uint8_t *tail=mem+page-n;
        if (ailig_span_read(tail,n,n-1)!=8 ||
            ailig_span_len(tail,n,n-1)!=8+n || ailig_span_size(tail,n,99)!=n) return 18;
        if (ailig_span_write(tail,n,n-1,0x1ff)!=255 || tail[n-1]!=255) return 19;
        if (n>1 && tail[n-2]!=7) return 20;
        tail[n-1]=8;
    }
    if (munmap(mem,(size_t)page*2)) return 17;
    return 0;
}
"""


def shortened(n, values):
    return source("local_buffer").replace('"length":32', f'"length":{n}').replace(
        "[" + ",".join(map(str, range(32))) + "]", "[" + ",".join(map(str, values)) + "]")


def buffer_programs():
    write = source("indexed_buffer").replace(
        "fn main =", 'type unit = {"kind":"primitive","name":"unit"}\nfn main =').replace(
        "let answer:", 'let stored:unit = ref.store {"effects":["memory"],"inputs":'
        '[{"name":"reference","source":"cell:value","type":"ref"},'
        '{"name":"value","source":"param:index","type":"u64"}]}\nlet answer:')
    byte_index = (native.ROOT / "bootstrap/storage/word_read8.ailig").read_text()
    byte_index = byte_index[:byte_index.index("let i0:")] + (
        'let p:ref = ref.index {"effects":[],"inputs":[{"name":"index","source":"param:unused","type":"u64"},'
        '{"name":"reference","source":"param:buffer","type":"buf"}]}\n'
        'let b:u8 = ref.load {"effects":["memory"],"inputs":[{"name":"reference","source":"p:value","type":"ref"}]}\n'
        'let w:u64 = u8.to-u64.wrapping {"effects":[],"inputs":[{"name":"value","source":"b:value","type":"u8"}]}\n'
        'return {"value":{"source":"w:value","type":"u64"}}\nendblock\nend\n')
    span_len = (native.ROOT / "bootstrap/storage/span_read.ailig").read_text().replace(
        "bootstrap.spanread","bootstrap.spanlen").replace(
        'return {"value":{"source":"result:value","type":"u64"}}',
        'let length:u64 = slice.length {"effects":[],"inputs":[{"name":"slice","source":"param:buffer","type":"span"}]}\n'
        'let sum:u64 = u64.add.wrapping {"effects":[],"inputs":[{"name":"left","source":"result:value","type":"u64"},'
        '{"name":"right","source":"length:value","type":"u64"}]}\n'
        'return {"value":{"source":"sum:value","type":"u64"}}')
    span_size = span_len[:span_len.index("let cell:")]+(
        'let length:u64 = slice.length {"effects":[],"inputs":[{"name":"slice","source":"param:buffer","type":"span"}]}\n'
        'return {"value":{"source":"length:value","type":"u64"}}\nendblock\nend\n')
    return {"span_size": span_size.replace("bootstrap.spanlen","bootstrap.spansize"), "span_len": span_len, "byte_index": byte_index.replace("bootstrap.wordread8","bootstrap.byteindex"),
            "cell": source("borrowed_cell"), "index": source("indexed_buffer"),
                "local": source("local_buffer"), "short": shortened(3,[2**64-1,0,17]),
                "put": (native.ROOT / "bootstrap/storage/slot_write.ailig").read_text().replace(
                    '"length":258', '"length":32'), "write": write,
                **{name:(native.ROOT / "bootstrap/storage" / (name+".ailig")).read_text()
                   for name in ("cell8_read","cell8_write","cell32_read","cell32_write","cell_add","cell_copy","cell_replace", "cell_start", "cell_mark", "word_read", "word_read8", "span_read", "span_write")}}


def build_harness(root, assembly):
    (root / "probe.c").write_text(HARNESS)
    (root / "probe.s").write_bytes(b"".join(assembly))
    subprocess.run(["cc","-Wall","-Wextra","-Werror","-Wl,-z,noexecstack",
                    "probe.c","probe.s","-o","probe"], cwd=root, check=True)


def check_slot_capacity(test, reader):
    source = buffer_programs()["put"]
    load = next(line for line in source.splitlines() if line.startswith("let answer:"))
    for count in (255, 256):
        extra = [load.replace("answer:", f"v{i}:") for i in range(count-3)]
        text = source.replace(load, "\n".join(extra + [load]))
        raw = canonical_bytes(g_memory_0_4.compile(text))
        expected = (0, compile_source(text)) if count == 255 else (1, b"")
        for mode, data in (("--asm", text.encode()), ("--asm-cir", raw)):
            run = subprocess.run([reader, mode], input=data, capture_output=True, timeout=10)
            test.assertEqual((run.returncode, run.stdout), expected, (mode, count))


def check_reader_buffers(test, reader, directory):
    assembly = []
    for name, text in buffer_programs().items():
        raw = canonical_bytes(g_memory_0_4.compile(text))
        expected = compile_source(text)
        for mode, data, output in (("--validate", text.encode(), b"ok\n"),
                                   ("--cir", text.encode(), raw),
                                   ("--check-cir", raw, b"ok\n"),
                                   ("--asm", text.encode(), expected),
                                   ("--asm-cir", raw, expected)):
            run = subprocess.run([reader, mode], input=data, capture_output=True, timeout=5)
            test.assertEqual((run.returncode, run.stdout, run.stderr), (0, output, b""), (name,mode))
            if mode == "--asm-cir":
                assembly.append(run.stdout.replace(b"ailig_entry", ("ailig_"+name).encode()))
        corrupted = raw.replace(b'"read_only":true', b'"read_only":false', 1)
        test.assertNotEqual(raw, corrupted)
        for mode in ("--check-cir", "--asm-cir"):
            run = subprocess.run([reader, mode], input=corrupted, capture_output=True, timeout=5)
            test.assertEqual(run.returncode, 1)
            if mode == "--asm-cir":
                test.assertFalse(run.stdout)
    lines = source("local_buffer").splitlines()
    i = next(i for i,line in enumerate(lines) if line.startswith("let released"))
    lines[i-1], lines[i] = lines[i], lines[i-1]
    invalid = ["\n".join(lines)+"\n", "\n".join(lines[:i-1]+lines[i:])+"\n",
               shortened(512,range(512)), source("indexed_buffer").replace("param:index","param:buffer"),
               source("local_buffer").replace("[0,1,2,", "[18446744073709551616,1,2,")]
    free = 'let released:unit = mem.free {"effects":["memory"],"inputs":[{"name":"value","source":"param:cell","type":"ref"}]}'
    invalid.append(source("borrowed_cell").replace("return {",free+"\nreturn {"))
    invalid.append(source("local_buffer").replace("buffer:value","cell:value",1))
    invalid.append(source("indexed_buffer").replace('"length":32','"length":0'))
    put = buffer_programs()["put"]
    invalid.extend([put.replace("param:value", "param:buffer"),
                    put.replace('"name":"value","type":"u64"', '"name":"index","type":"u64"'),
                    put.replace('"buf","u64","u64"', '"buf","u64"')])
    narrow = buffer_programs()["cell8_write"]
    invalid.extend([narrow.replace('"target":{"kind":"primitive","name":"u8"}',
                                   '"target":{"kind":"primitive","name":"u32"}'),
                    narrow.replace('"source":"param:value","type":"u8"',
                                   '"source":"param:value","type":"u64"')])
    byte = buffer_programs()["byte_index"]
    # A write is valid hosted CIR but outside the native read-only byte subset.
    writable = byte.replace('type u8 = {"kind":"primitive","name":"u8"}',
        'type u8 = {"kind":"primitive","name":"u8"}\ntype unit = {"kind":"primitive","name":"unit"}').replace(
        'let w:u64', 'let written:unit = ref.store {"effects":["memory"],"inputs":'
        '[{"name":"reference","source":"p:value","type":"ref"},'
        '{"name":"value","source":"b:value","type":"u8"}]}\nlet w:u64')
    raw = canonical_bytes(g_memory_0_4.compile(writable))
    with test.assertRaises(ValueError):
        compile_source(writable)
    for mode,data in (("--validate",writable.encode()),("--cir",writable.encode()),
                      ("--check-cir",raw),("--asm",writable.encode()),("--asm-cir",raw)):
        run = subprocess.run([reader,mode],input=data,capture_output=True,timeout=5)
        test.assertEqual(run.returncode,1,mode)
        if mode.startswith("--asm"):
            test.assertFalse(run.stdout,mode)
    invalid.extend([byte.replace('"length":8','"length":0'),
                    byte.replace('"source":"param:unused","type":"u64"',
                                 '"source":"param:buffer","type":"buf"')])
    span = buffer_programs()["span_write"]
    second = next(line for line in span.splitlines() if line.startswith("let cell:")).replace("cell:ref","other:ref")
    multi = span.replace("let byte:",second+"\nlet byte:")
    raw_multi = canonical_bytes(g_memory_0_4.compile(multi))
    with test.assertRaises(ValueError):
        compile_source(multi)
    for mode,data in (("--validate",multi.encode()),("--cir",multi.encode()),
                      ("--check-cir",raw_multi),("--asm",multi.encode()),("--asm-cir",raw_multi)):
        run = subprocess.run([reader,mode],input=data,capture_output=True,timeout=5)
        test.assertEqual(run.returncode,1,mode)
        if mode.startswith("--asm"):
            test.assertFalse(run.stdout,mode)
    for text in invalid:
        run = subprocess.run([reader, "--asm"], input=text.encode(), capture_output=True, timeout=5)
        test.assertEqual((run.returncode,run.stdout), (1,b""))
    directory.mkdir()
    build_harness(directory, assembly)
    subprocess.run([directory/"probe"], check=True, timeout=5)
    for mode in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKL":
        run = subprocess.run([directory/"probe",mode], timeout=5)
        test.assertEqual(run.returncode, -signal.SIGILL, (reader,mode))


@unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                     "requires Linux x86-64 and GNU cc")
class BufferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        cls.binary = root / "probe"
        build_harness(root, [compile_source(text, "ailig_"+name)
                             for name, text in buffer_programs().items()])

    def test_values(self):
        subprocess.run([self.binary], check=True, timeout=5)

    def test_traps(self):
        for mode in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKL":
            with self.subTest(mode=mode):
                result = subprocess.run([self.binary,mode], timeout=5)
                self.assertEqual(result.returncode,-signal.SIGILL)

    def test_contract(self):
        for name in ("indexed_buffer","borrowed_cell","local_buffer"):
            with self.assertRaisesRegex(ValueError, "terminal traps"):
                compile_source(source(name),traps=False)
        with self.assertRaisesRegex(ValueError, "laboratory startup"):
            compile_source(source("borrowed_cell"),startup=True)
        with self.assertRaisesRegex(ValueError, "4096"):
            compile_source(shortened(512,range(512)))

    def test_lifetime(self):
        lines = source("local_buffer").splitlines()
        i = next(i for i,line in enumerate(lines) if line.startswith("let released"))
        lines[i-1], lines[i] = lines[i], lines[i-1]
        with self.assertRaisesRegex(ValueError, "expired"):
            compile_source("\n".join(lines)+"\n")
        with self.assertRaisesRegex(ValueError, "unreleased"):
            compile_source("\n".join(lines[:i-1]+lines[i:])+"\n")

    def test_public_emitter_matches_source_and_cir(self):
        from hashlib import sha256
        import shutil
        from ailig.backends.x86_64_scalar_0_1 import emit

        target = FIXTURES.parents[2] / "docs/fixtures/ailig_m3_target_abi_0_1.json"
        assembler = Path(shutil.which("as")).resolve()
        pin = sha256(assembler.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("borrowed_cell", "indexed_buffer", "local_buffer", "borrowed_heap"):
                with self.subTest(name=name):
                    src = FIXTURES / ("gaps/borrowed_heap.ailig" if name=="borrowed_heap" else name+".ailig")
                    cir = root / "module.json"
                    cir.write_bytes(canonical_bytes(g_memory_0_4.compile(src.read_text())))
                    a, b = root / "source.o", root / "cir.o"
                    one=emit(src, target, assembler, pin, a, source=True, terminal_traps=True)
                    two=emit(cir, target, assembler, pin, b, terminal_traps=True)
                    if name=="borrowed_heap":
                        self.assertEqual(one["entry_symbol"],"ailig_entry_heap_v1")
                        self.assertEqual(two["entry_symbol"],"ailig_entry_heap_v1")
                        self.assertIn(b"ailig_entry_heap_v1",subprocess.check_output(["nm","-g",a]))
                    self.assertEqual(a.read_bytes(), b.read_bytes())
                    self.assertEqual(a.read_bytes()[:4], b"\x7fELF")
