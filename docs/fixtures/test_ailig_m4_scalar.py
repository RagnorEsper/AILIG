"""Exercise the M4 object emitter through its CLI and execute the linked code."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from ailig import g_memory_0_4, memory_execution_0_4
from ailig.tests.test_provenance_memory_0_4 import fixture as memory_fixture
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.g_profile_0_4 import compile as compile_g_profile
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.systems_integer_0_4 import evaluate
from ailig.typed_function_body_0_3 import execute_integer_binary_0_3
from ailig.validator import ValidationError, canonical_bytes


TARGET = Path(__file__).with_name("ailig_m3_target_abi_0_1.json")
SOURCE = """ailig 0.4
module m4.scalar
profile freestanding
export fn add(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let answer:u64 = u64.add.wrapping a b
    return answer
end
"""

FLOW_SOURCE = """ailig 0.4
module m4.flow
profile freestanding
export fn choose(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let smaller:bool = u64.lt a b
    branch smaller then low(a,b) else other(b,a)
  block low(left:u64,right:u64)
    jump join(left,right)
  block other(left:u64,right:u64)
    let equal:bool = u64.eq left right
    branch equal then join(left,right) else relay(left,right)
  block relay(first:u64,second:u64)
    jump join(first,second)
  block join(first:u64,second:u64)
    let result:u64 = u64.add.saturating first first
    return result
end
"""
TRAP_FLOW_SOURCE = """ailig 0.4
module m4.trapflow
profile freestanding
export fn choose(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let equal:bool = u64.eq a b
    branch equal then safe(a) else trap(a,b)
  block safe(value:u64)
    return value
  block trap(left:u64,right:u64)
    let result:u64 = u64.add.checked left right
    return result
end
"""

CALL_SOURCE = """ailig 0.4
module m4.calls
profile freestanding
fn inner(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64) -> u64
  block entry(a:u64,b:u64,c:u64,d:u64,e:u64,f:u64)
    let partial:u64 = u64.add.wrapping a f
    let total:u64 = u64.add.saturating partial c
    return total
end
export fn main(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let value:u64 = call middle b a
    let total:u64 = u64.add.wrapping value b
    return total
end
fn middle(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let first:u64 = u64.add.wrapping a a
    let value:u64 = call inner first b a b a first
    return value
end
"""


TABLE_SOURCE = """ailig 0.4
module m4.dispatch
profile freestanding
export fn choose(index:u32,value:u64) -> u64
  block entry(index:u32,value:u64)
    let answer:u64 = call.table double,identity index value
    return answer
end
fn double(value:u64) -> u64
  block entry(value:u64)
    let answer:u64 = u64.add.wrapping value value
    return answer
end
fn identity(value:u64) -> u64
  block entry(value:u64)
    return value
end
"""


class ScalarEmissionTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.assembler = Path(shutil.which("as")).resolve()
        self.pin = sha256(self.assembler.read_bytes()).hexdigest()
        self.cir = self.root / "input.json"
        self.cir.write_bytes(canonical_bytes(compile_g_profile(SOURCE)[2]))

    def run_emitter(self, output, pin=None, *, terminal_traps=False, entry_symbol=None, split=()):
        return subprocess.run(
            [
                sys.executable, "-m", "ailig.backends.x86_64_scalar_0_1", str(self.cir),
                "--target-abi", str(TARGET), "--assembler", str(self.assembler),
                "--assembler-sha256", self.pin if pin is None else pin,
                "--output", str(output),
                *(["--terminal-traps"] if terminal_traps else []),
                *(["--entry-symbol=" + entry_symbol] if entry_symbol is not None else []),
                *split,
            ],
            capture_output=True, timeout=45,
        )

    def test_nested_record_native_matches_interpreter(self):
        import random

        for mode in ('nested', 'wrapped', 'empty', 'project', 'calls', 'chain'):
            source = Path(f'ailig/examples/m9_record_{mode}.ailig').read_text(encoding='utf-8')
            _, bodies, linked = compile_g_profile(source)
            arg_type = bodies['main']['blocks'][0]['parameters'][0]['type_sha256']
            self.cir.write_bytes(canonical_bytes(linked))
            obj = self.root / 'nested.o'
            emitted = self.run_emitter(obj, terminal_traps=True)
            self.assertEqual(emitted.returncode, 0, emitted.stderr)
            if mode in ('calls', 'chain'):
                listing = subprocess.check_output(['objdump', '-d', obj], text=True)
                self.assertEqual(listing.count('call '), 2 if mode == 'calls' else 3)
            rng = random.Random(904)
            code = ['.text', '.globl _start', '_start:', 'subq $48, %rsp']
            data = ['.section .rodata', '.balign 8']
            for index in range(32):
                a, b, c = (rng.getrandbits(bits) for bits in (8, 64, 16))
                arg = dict(type_sha256=arg_type, value=dict(body=dict(a=a, b=b), c=c))
                value = execute_structured_linked_module_0_3(linked, 'main', [arg])['result']['value']
                if mode == 'nested':
                    words = [value['head'], value['pair']['code'], value['pair']['data']]
                elif mode == 'project':
                    words = [value['a'], value['b']]
                elif value['case'] == 'some':
                    words = [1, value['value']['a'], value['value']['b']]
                else:
                    self.assertEqual(value, {'case': 'none'})
                    words = [0, 0, 0]
                data.extend([f'input{index}:', f'.quad {a}, {b}, {c}'])
                code.extend(f'movq $-1, {n * 8}(%rsp)' for n in range(5))
                code.extend(['lea 8(%rsp), %rdi', f'lea input{index}(%rip), %rsi', 'call ailig_entry'])
                for n, word in enumerate([-1, *words, -1]):
                    code.extend([f'movabsq ${word}, %r10', f'cmpq %r10, {8*n}(%rsp)', 'jne fail'])
            code.extend(['xor %edi, %edi', 'jmp exit', 'fail:', 'mov $1, %edi', 'exit:',
                         'mov $60, %eax', 'syscall'])
            data.append('.section .note.GNU-stack,"",@progbits')
            asm, wrapper, exe = (self.root / name for name in ('case.s', 'case.o', 'case'))
            asm.write_text('\n'.join(code + data) + '\n', encoding='ascii')
            subprocess.run([self.assembler, '-o', wrapper, asm], check=True)
            subprocess.run(['ld', '-o', exe, wrapper, obj], check=True)
            self.assertEqual(subprocess.run([exe], cwd=self.root, timeout=5).returncode, 0, mode)

    def test_record_argument_boundaries(self):
        self.check_record_boundaries('option')

    def test_nested_record_argument_boundaries(self):
        self.check_record_boundaries('nested')

    def test_record_call_chain_boundaries(self):
        self.check_record_boundaries('chain')

    def check_record_boundaries(self, mode):
        source = Path(f'ailig/examples/m9_record_{mode}.ailig').read_text(encoding='utf-8')
        self.cir.write_bytes(canonical_bytes(compile_g_profile(source)[2]))
        obj = self.root / 'record.o'
        self.assertNotEqual(self.run_emitter(obj).returncode, 0)
        self.assertFalse(obj.exists())
        result = self.run_emitter(obj, terminal_traps=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for label, change in (
            ('valid', ''), ('internal padding', 'movb $1, 1(%rsi)'),
            ('tail padding', 'movb $1, 23(%rsi)'), ('null input', 'xor %esi, %esi'),
            ('null output', 'xor %edi, %edi'), ('input alignment', 'inc %rsi'),
            ('output alignment', 'inc %rdi'), ('same slot', 'mov %rsi, %rdi'),
            ('partial overlap', 'lea 16(%rsi), %rdi'), ('reverse overlap', 'lea -8(%rsi), %rdi'),
        ):
            with self.subTest(label=label):
                asm = self.root / 'wrapper.s'
                asm.write_text(f""".text
.globl _start
_start:
    subq $64, %rsp
    mov %rsp, %rdi
    lea 32(%rsp), %rsi
    movq $0, (%rsi)
    movq $42, 8(%rsi)
    movq $0, 16(%rsi)
    {change}
    call ailig_entry
    mov {8 if mode == "option" else 16}(%rsp), %rdi
    mov $60, %eax
    syscall
.section .note.GNU-stack,"",@progbits
""", encoding='ascii')
                wrapper, exe = self.root / 'wrapper.o', self.root / 'check'
                subprocess.run([self.assembler, '-o', wrapper, asm], check=True)
                subprocess.run(['ld', '-o', exe, wrapper, obj], check=True)
                status = subprocess.run([exe], cwd=self.root, timeout=5).returncode
                self.assertEqual(status, -signal.SIGILL if change else 42)

    def test_record_call_expansion_limit(self):
        def chain(depth):
            kind = 'record<x:u64>'
            lines = ['ailig 0.4', 'module native.limit', 'profile freestanding']
            for i in range(depth):
                export = 'export ' if i == depth - 1 else ''
                lines.extend([f'{export}fn f{i:02d}(arg:{kind}) -> {kind}',
                              f'  block entry(arg:{kind})'])
                if i:
                    lines.extend([f'    let one:{kind} = call f{i-1:02d} arg',
                                  f'    let two:{kind} = call f{i-1:02d} one'])
                lines.extend(['    return two' if i else '    return arg', 'end'])
            return '\n'.join(lines) + '\n'

        for depth, accepted in ((12, True), (13, False)):
            self.cir.write_bytes(canonical_bytes(compile_g_profile(chain(depth))[2]))
            obj = self.root / f'chain{depth}.o'
            result = self.run_emitter(obj, terminal_traps=True)
            self.assertEqual(result.returncode == 0, accepted, result.stderr)
            self.assertEqual(obj.exists(), accepted)
            if not accepted:
                self.assertIn(b'4096 invocations', result.stderr)

    def test_record_call_rejects_branching_data_dependencies(self):
        source = Path('ailig/examples/m9_record_calls.ailig').read_text(encoding='utf-8')
        call = '    let body:record<a:u8,b:u64> = call extract arg'
        source = source.replace(call, call.replace('let body:', 'let first:') + '\n' + call)
        self.cir.write_bytes(canonical_bytes(compile_g_profile(source)[2]))
        obj = self.root / 'nonlinear.o'
        result = self.run_emitter(obj, terminal_traps=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'linear sequence', result.stderr)
        self.assertFalse(obj.exists())

    def test_record_call_rejects_unsupported_computation(self):
        source = Path('ailig/examples/m9_record_option.ailig').read_text(encoding='utf-8')
        source = source.replace('    let result:', '    let x:u64 = u64.add.wrapping field field\n    let result:')
        self.cir.write_bytes(canonical_bytes(compile_g_profile(source)[2]))
        obj = self.root / 'record.o'
        result = self.run_emitter(obj, terminal_traps=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(obj.exists())

    def test_reproducible_elf_executes_wrapping_add(self):
        obj = self.root / "first.o"
        second = self.root / "second.o"
        first_run = self.run_emitter(obj)
        second_run = self.run_emitter(second)
        for result in (first_run, second_run):
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(obj.read_bytes(), second.read_bytes())
        self.assertEqual(first_run.stdout, second_run.stdout)
        receipt = json.loads(first_run.stdout)
        self.assertEqual(receipt["object_sha256"], sha256(obj.read_bytes()).hexdigest())
        self.assertEqual(receipt["cir_sha256"], sha256(self.cir.read_bytes()).hexdigest())
        self.assertEqual(receipt["assembler_sha256"], self.pin)
        elf = subprocess.check_output(["readelf", "-Whrs", obj], text=True, timeout=10)
        self.assertIn("ELF64", elf)
        self.assertIn("REL (Relocatable file)", elf)
        self.assertIn("There are no relocations", elf)
        self.assertRegex(elf, r"FUNC\s+GLOBAL\s+HIDDEN\s+\d+\s+ailig_entry")

        cases = [(1, 2), (0, 0), (2**64 - 1, 1), (2**63, 2**63), (2**64 - 1, 2**64 - 1)]
        result = self.run_linked(obj, cases)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = [evaluate("u64", "add.wrapping", a, b) for a, b in cases]
        self.assertEqual(result.stdout, struct.pack("<" + "Q" * len(cases), *expected))

    def run_linked(self, obj, cases, *, entry_symbols=None, extra_objects=()):
        harness = self.root / "harness.s"
        calls = []
        if entry_symbols is None:
            entry_symbols = ["ailig_entry"] * len(cases)
        for (left, right), entry_symbol in zip(cases, entry_symbols, strict=True):
            calls.append(f"""
    movabsq ${left:#x}, %rdi
    movabsq ${right:#x}, %rsi
    call {entry_symbol}
    movq %rax, (%rsp)
    movl $1, %eax
    movl $1, %edi
    movq %rsp, %rsi
    movl $8, %edx
    syscall
    cmpq $8, %rax
    jne .Lfailure
""")
        harness.write_text(
            ".text\n.globl _start\n_start:\n    subq $16, %rsp\n"
            + "".join(calls)
            + """
    xorl %edi, %edi
    jmp .Lexit
.Lfailure:
    movl $1, %edi
.Lexit:
    movl $60, %eax
    syscall
.section .note.GNU-stack,"",@progbits
""",
            encoding="ascii",
        )
        harness_obj = self.root / "harness.o"
        executable = self.root / "fixture"
        subprocess.run([self.assembler, "--64", "-o", harness_obj, harness], check=True, timeout=10)
        subprocess.run(["ld", "-o", executable, harness_obj, obj, *extra_objects], check=True, timeout=10)
        return subprocess.run(
            ["sh", "-c", 'ulimit -c 0; exec "$1"', "m4-fixture", str(executable)],
            capture_output=True, timeout=10,
        )

    def test_two_independent_modules_link_under_distinct_entry_symbols(self):
        first = self.root / "wrapping.o"
        second = self.root / "saturating.o"
        emitted = self.run_emitter(first, entry_symbol="ailig_wrapping")
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        self.assertEqual(json.loads(emitted.stdout)["entry_symbol"], "ailig_wrapping")

        source = SOURCE.replace("m4.scalar", "m4.saturating").replace("add.wrapping", "add.saturating")
        self.cir.write_bytes(canonical_bytes(compile_g_profile(source)[2]))
        emitted = self.run_emitter(second, entry_symbol="ailig_saturating")
        self.assertEqual(emitted.returncode, 0, emitted.stderr)

        cases = [(2**64 - 1, 1), (2**64 - 1, 1)]
        result = self.run_linked(
            first, cases,
            entry_symbols=["ailig_wrapping", "ailig_saturating"], extra_objects=[second],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, struct.pack("<QQ", 0, 2**64 - 1))

    def test_direct_call_between_objects_uses_pc32_and_matches_interpreter(self):
        _, _, linked = compile_g_profile(CALL_SOURCE)
        self.cir.write_bytes(canonical_bytes(linked))
        receipts = {}
        for partition in ("caller", "callee"):
            result = self.run_emitter(
                self.root / (partition + ".o"),
                split=("--split-function", "inner", "--partition", partition),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            receipts[partition] = json.loads(result.stdout)["split_binding"]

        binding = receipts["caller"]
        self.assertEqual({**binding, "partition": "callee"}, receipts["callee"])
        caller = self.root / "caller.o"
        callee = self.root / "callee.o"
        elf = subprocess.check_output(["readelf", "-Wrs", caller], text=True, timeout=10)
        self.assertRegex(elf, rf"R_X86_64_PC32.*{binding['symbol']} - 4")
        self.assertNotIn("R_X86_64_PLT32", elf)

        cases = [(7, 4), (2**64 - 1, 1)]
        result = self.run_linked(caller, cases, extra_objects=[callee])
        self.assertEqual(result.returncode, 0, result.stderr)
        u64_type = next(
            row["type_sha256"] for row in linked["interface"]["types"]
            if row["type"] == {"kind": "primitive", "name": "u64"}
        )
        expected = [
            execute_structured_linked_module_0_3(linked, "main", [
                {"type_sha256": u64_type, "value": n} for n in case
            ])["result"]["value"] for case in cases
        ]
        self.assertEqual(result.stdout, struct.pack("<QQ", *expected))

        missing = subprocess.run(
            ["ld", "-o", self.root / "missing", self.root / "harness.o", caller],
            capture_output=True, timeout=10,
        )
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn(binding["symbol"].encode(), missing.stderr)

    def test_split_rejects_nonleaf_and_entrypoint(self):
        self.cir.write_bytes(canonical_bytes(compile_g_profile(CALL_SOURCE)[2]))
        obj = self.root / "invalid.o"
        for function, diagnostic in (("main", b"internal function"), ("middle", b"must be a leaf")):
            with self.subTest(function=function):
                result = self.run_emitter(
                    obj, split=("--split-function", function, "--partition", "callee")
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(diagnostic, result.stderr)
                self.assertFalse(obj.exists())

    def test_scalar_literals_feed_branch_and_closed_call_table(self):
        source = """ailig 0.4
module m4.literals
profile freestanding
fn double(value:u64) -> u64
  block entry(value:u64)
    let answer:u64 = u64.add.wrapping value value
    return answer
end
fn identity(value:u64) -> u64
  block entry(value:u64)
    return value
end
export fn main(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let condition:bool = false
    branch condition then low(a) else high(b)
  block low(value:u64)
    return value
  block high(value:u64)
    let largest:u64 = 18446744073709551615
    let selector:u32 = 1
    let selected:u64 = call.table double,identity selector largest
    let result:u64 = u64.add.wrapping selected value
    return result
end
"""
        obj = self.root / "literals.o"
        for condition in ("false", "true"):
            with self.subTest(condition=condition):
                _, _, module = compile_g_profile(
                    source.replace("condition:bool = false", f"condition:bool = {condition}")
                )
                self.cir.write_bytes(canonical_bytes(module))
                emitted = self.run_emitter(obj, terminal_traps=True)
                self.assertEqual(emitted.returncode, 0, emitted.stderr)
                cases = [(42, 2), (11, 0)]
                result = self.run_linked(obj, cases)
                self.assertEqual(result.returncode, 0, result.stderr)
                u64_type = next(
                    row["type_sha256"] for row in module["interface"]["types"]
                    if row["type"] == {"kind": "primitive", "name": "u64"}
                )
                expected = [
                    execute_structured_linked_module_0_3(module, "main", [
                        {"type_sha256": u64_type, "value": value} for value in case
                    ])["result"]["value"] for case in cases
                ]
                self.assertEqual(result.stdout, struct.pack("<QQ", *expected))

    def test_invalid_entry_symbol_preserves_output(self):
        output = self.root / "existing.o"
        output.write_bytes(b"original")
        for symbol in ("", "_start", "ailig_bad-name", "ailig_é", "ailig_" + "x" * 59):
            with self.subTest(symbol=symbol):
                emitted = self.run_emitter(output, entry_symbol=symbol)
                self.assertNotEqual(emitted.returncode, 0)
                self.assertIn(b"expected an ELF entry symbol", emitted.stderr)
                self.assertEqual(output.read_bytes(), b"original")

    def test_chained_add_uses_prior_value_and_saturates(self):
        source = SOURCE.replace("    return answer", """    let capped:u64 = u64.add.saturating answer b
    return capped""")
        self.cir.write_bytes(canonical_bytes(compile_g_profile(source)[2]))
        obj = self.root / "chain.o"
        emitted = self.run_emitter(obj)
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        cases = [(1, 2), (2**64 - 1, 1), (2**64 - 4, 2), (0, 2**64 - 1)]
        result = self.run_linked(obj, cases)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = [
            evaluate("u64", "add.saturating", evaluate("u64", "add.wrapping", a, b), b)
            for a, b in cases
        ]
        self.assertEqual(result.stdout, struct.pack("<" + "Q" * len(cases), *expected))

    def test_checked_add_requires_terminal_contract_and_traps_on_overflow(self):
        source = SOURCE.replace("u64.add.wrapping", "u64.add.checked")
        self.cir.write_bytes(canonical_bytes(compile_g_profile(source)[2]))
        obj = self.root / "checked.o"
        denied = self.run_emitter(obj)
        self.assertEqual(denied.returncode, 1)
        self.assertIn(b"requires a terminal trap environment", denied.stderr)
        self.assertFalse(obj.exists())

        emitted = self.run_emitter(obj, terminal_traps=True)
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        self.assertTrue(json.loads(emitted.stdout)["terminal_traps"])
        valid = self.run_linked(obj, [(1, 2)])
        self.assertEqual(valid.returncode, 0, valid.stderr)
        self.assertEqual(valid.stdout, struct.pack("<Q", execute_integer_binary_0_3("u64.add.checked", 1, 2)))
        with self.assertRaisesRegex(ValidationError, "arithmetic overflow"):
            execute_integer_binary_0_3("u64.add.checked", 2**64 - 1, 1)
        invalid = self.run_linked(obj, [(2**64 - 1, 1)])
        self.assertEqual(invalid.returncode, -signal.SIGILL, invalid.stderr)
        self.assertFalse(invalid.stdout)

    def test_diamond_flow_matches_interpreter(self):
        _, _, linked = compile_g_profile(FLOW_SOURCE)
        self.cir.write_bytes(canonical_bytes(linked))
        obj = self.root / "flow.o"
        emitted = self.run_emitter(obj)
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        cases = [(1, 2), (4, 1), (3, 3), (2**64 - 1, 1), (1, 2**64 - 1)]
        native = self.run_linked(obj, cases)
        self.assertEqual(native.returncode, 0, native.stderr)
        u64_type = next(
            row["type_sha256"] for row in linked["interface"]["types"]
            if row["type"] == {"kind": "primitive", "name": "u64"}
        )
        expected = []
        for case in cases:
            arguments = [{"type_sha256": u64_type, "value": value} for value in case]
            receipt = execute_structured_linked_module_0_3(linked, "choose", arguments)
            expected.append(receipt["result"]["value"])
        self.assertEqual(native.stdout, struct.pack("<" + "Q" * len(cases), *expected))

    def test_checked_overflow_only_traps_on_taken_edge(self):
        self.cir.write_bytes(canonical_bytes(compile_g_profile(TRAP_FLOW_SOURCE)[2]))
        obj = self.root / "trapflow.o"
        emitted = self.run_emitter(obj, terminal_traps=True)
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        maximum = 2**64 - 1
        safe = self.run_linked(obj, [(maximum, maximum)])
        self.assertEqual(safe.returncode, 0, safe.stderr)
        self.assertEqual(safe.stdout, struct.pack("<Q", maximum))
        failed = self.run_linked(obj, [(maximum, 1)])
        self.assertEqual(failed.returncode, -signal.SIGILL, failed.stderr)
        self.assertFalse(failed.stdout)

    def test_nested_calls_match_interpreter_and_keep_symbols_local(self):
        _, _, linked = compile_g_profile(CALL_SOURCE)
        self.cir.write_bytes(canonical_bytes(linked))
        obj = self.root / "calls.o"
        emitted = self.run_emitter(obj)
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        elf = subprocess.check_output(["readelf", "-Wrs", obj], text=True, timeout=10)
        self.assertIn("There are no relocations", elf)
        self.assertNotRegex(elf, r"\\b(?:inner|middle)\\b")
        cases = [(1, 2), (7, 4), (2**64 - 1, 1), (1, 2**64 - 1)]
        result = self.run_linked(obj, cases)
        self.assertEqual(result.returncode, 0, result.stderr)
        u64_type = next(
            row["type_sha256"] for row in linked["interface"]["types"]
            if row["type"] == {"kind": "primitive", "name": "u64"}
        )
        expected = []
        for case in cases:
            args = [{"type_sha256": u64_type, "value": value} for value in case]
            receipt = execute_structured_linked_module_0_3(linked, "main", args)
            expected.append(receipt["result"]["value"])
        self.assertEqual(result.stdout, struct.pack("<" + "Q" * len(cases), *expected))

    def test_stack_passed_parameters_match_interpreter(self):
        cases = [(1, 2), (7, 4), (2**64 - 1, 1)]
        for count in (1, 2, 3):
            with self.subTest(stack_parameters=count):
                names = ("g", "h", "i")[:count]
                parameters = "".join(f",{name}:u64" for name in names)
                call_arguments = " ".join(("b", "a", "first")[:count])
                source = CALL_SOURCE.replace("f:u64)", f"f:u64{parameters})").replace(
                    "call inner first b a b a first", f"call inner first b a b a first {call_arguments}"
                )
                first = "partial"
                for name in names:
                    next_value = "sum" + name
                    source = source.replace(
                        "    let total:u64 = u64.add.saturating",
                        f"    let {next_value}:u64 = u64.add.wrapping {first} {name}\n"
                        "    let total:u64 = u64.add.saturating",
                        1,
                    )
                    first = next_value
                source = source.replace("u64.add.saturating partial c", f"u64.add.saturating {first} c")
                _, _, linked = compile_g_profile(source)
                self.cir.write_bytes(canonical_bytes(linked))
                obj = self.root / f"stack-{count}.o"
                result = self.run_emitter(obj)
                self.assertEqual(result.returncode, 0, result.stderr)
                native = self.run_linked(obj, cases)
                self.assertEqual(native.returncode, 0, native.stderr)
                typ = next(
                    row["type_sha256"] for row in linked["interface"]["types"]
                    if row["type"] == {"kind": "primitive", "name": "u64"}
                )
                expected = [
                    execute_structured_linked_module_0_3(
                        linked, "main", [{"type_sha256": typ, "value": value} for value in case]
                    )["result"]["value"]
                    for case in cases
                ]
                self.assertEqual(native.stdout, struct.pack("<" + "Q" * len(cases), *expected))

    def test_closed_indirect_call_matches_interpreter_and_traps_outside_table(self):
        _, _, linked = compile_g_profile(TABLE_SOURCE)
        self.cir.write_bytes(canonical_bytes(linked))
        obj = self.root / "table.o"
        emitted = self.run_emitter(obj)
        self.assertNotEqual(emitted.returncode, 0)
        self.assertIn(b"indirect selector requires a terminal trap environment", emitted.stderr)
        self.assertFalse(obj.exists())

        emitted = self.run_emitter(obj, terminal_traps=True)
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        cases = [(0, 21), (1, 21), (2**32, 2**64 - 1), (2**32 + 1, 42)]
        types = {
            row["type"]["name"]: row["type_sha256"]
            for row in linked["interface"]["types"] if row["type"]["kind"] == "primitive"
        }
        expected = []
        for selector, value in cases:
            args = [
                {"type_sha256": types["u32"], "value": selector & 0xffffffff},
                {"type_sha256": types["u64"], "value": value},
            ]
            receipt = execute_structured_linked_module_0_3(linked, "choose", args)
            expected.append(receipt["result"]["value"])
        result = self.run_linked(obj, cases)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, struct.pack("<" + "Q" * len(cases), *expected))

        for selector in (2, 2**32 - 1):
            with self.subTest(selector=selector):
                with self.assertRaisesRegex(ValidationError, "indirect selector outside table"):
                    execute_structured_linked_module_0_3(linked, "choose", [
                        {"type_sha256": types["u32"], "value": selector},
                        {"type_sha256": types["u64"], "value": 21},
                    ])
                result = self.run_linked(obj, [(selector, 21)])
                self.assertEqual(result.returncode, -signal.SIGILL)
                self.assertEqual(result.stdout, b"")

    def test_u64_arithmetic_and_bitwise_operations_match_evaluator(self):
        largest = 2**64 - 1
        cases = [
            (0, 0), (0, 1), (1, 0), (5, 7), (7, 5),
            (largest, 1), (largest, 2), (largest, largest),
            (2**32, 2**32), (2**32 - 1, 2**32 + 1),
            (0xAAAAAAAAAAAAAAAA, 0x5555555555555555),
        ]
        for operation in (
            "sub.wrapping", "sub.saturating", "mul.wrapping", "mul.saturating",
            "and", "or", "xor",
        ):
            with self.subTest(operation=operation):
                source = SOURCE.replace("u64.add.wrapping", f"u64.{operation}")
                _, _, linked = compile_g_profile(source)
                self.cir.write_bytes(canonical_bytes(linked))
                obj = self.root / "arithmetic.o"
                emitted = self.run_emitter(obj)
                self.assertEqual(emitted.returncode, 0, emitted.stderr)
                result = self.run_linked(obj, cases)
                self.assertEqual(result.returncode, 0, result.stderr)
                expected = [evaluate("u64", operation, left, right) for left, right in cases]
                self.assertEqual(result.stdout, struct.pack("<" + "Q" * len(cases), *expected))

    def test_remaining_u64_integer_operations_and_traps(self):
        largest = 2**64 - 1
        cases_by_operation = {
            "sub.checked": ([(0, 0), (largest, 1)], (0, 1)),
            "mul.checked": ([(largest, 1), (0, largest)], (2**32, 2**32)),
            "div.checked": ([(largest, 1), (largest, 2), (1, 2)], (1, 0)),
            "rem": ([(largest, 2), (6, 3), (1, 2)], (1, 0)),
            "shl": ([(0, largest), (1, largest), (63, 1)], (64, 1)),
            "shr": ([(0, largest), (1, largest), (63, largest)], (2**32 - 1, 1)),
            "not": ([(0, 0), (largest, 1)], None),
        }
        for operation, (cases, invalid) in cases_by_operation.items():
            with self.subTest(operation=operation):
                source = SOURCE.replace("u64.add.wrapping", f"u64.{operation}")
                if operation in {"shl", "shr"}:
                    source = source.replace("a:u64", "a:u32").replace(f"u64.{operation} a b", f"u64.{operation} b a")
                if operation == "not":
                    source = source.replace("u64.not a b", "u64.not a")
                _, _, linked = compile_g_profile(source)
                self.cir.write_bytes(canonical_bytes(linked))
                obj = self.root / "remaining.o"
                if invalid is not None:
                    rejected = self.run_emitter(obj)
                    self.assertNotEqual(rejected.returncode, 0)
                    self.assertIn(b"requires a terminal trap environment", rejected.stderr)
                emitted = self.run_emitter(obj, terminal_traps=invalid is not None)
                self.assertEqual(emitted.returncode, 0, emitted.stderr)
                types = {
                    row["type"]["name"]: row["type_sha256"]
                    for row in linked["interface"]["types"] if row["type"]["kind"] == "primitive"
                }
                first_type = "u32" if operation in {"shl", "shr"} else "u64"

                def interpret(case):
                    args = [
                        {"type_sha256": types[first_type], "value": case[0]},
                        {"type_sha256": types["u64"], "value": case[1]},
                    ]
                    return execute_structured_linked_module_0_3(linked, "add", args)["result"]["value"]

                result = self.run_linked(obj, cases)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, struct.pack("<" + "Q" * len(cases), *map(interpret, cases)))
                if invalid is not None:
                    with self.assertRaises(ValidationError):
                        interpret(invalid)
                    result = self.run_linked(obj, [invalid])
                    self.assertEqual(result.returncode, -signal.SIGILL)
                    self.assertEqual(result.stdout, b"")

    def test_u64_order_comparisons_match_evaluator(self):
        source = FLOW_SOURCE
        cases = [(0, 0), (1, 0), (0, 1), (2**64 - 1, 0), (0, 2**64 - 1)]
        for operation in ("eq", "lt", "le", "gt", "ge"):
            with self.subTest(operation=operation):
                program = source.replace("u64.lt a b", f"u64.{operation} a b")
                _, _, linked = compile_g_profile(program)
                self.cir.write_bytes(canonical_bytes(linked))
                obj = self.root / "cmp.o"
                emitted = self.run_emitter(obj)
                self.assertEqual(emitted.returncode, 0, emitted.stderr)
                result = self.run_linked(obj, cases)
                self.assertEqual(result.returncode, 0, result.stderr)
                expected = [
                    min(2 * (a if execute_integer_binary_0_3(f"u64.{operation}", a, b) else b), 2**64 - 1)
                    for a, b in cases
                ]
                self.assertEqual(result.stdout, struct.pack("<" + "Q" * len(cases), *expected))

    def test_typed_call_links_separately_compiled_provider(self):
        provider_source = SOURCE.replace("m4.scalar", "m4.provider")
        caller_source = provider_source.replace("m4.provider", "m4.consumer").replace(
            "export fn add", "fn add"
        ) + """export fn main(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let answer:u64 = call add a b
    return answer
end
"""
        provider_raw = canonical_bytes(compile_g_profile(provider_source)[2])
        self.cir.write_bytes(provider_raw)
        provider_cir = self.root / "provider.json"
        provider_cir.write_bytes(provider_raw)
        callee = self.root / "provider.o"
        emitted = self.run_emitter(callee, split=("--export-provider",))
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        export = json.loads(emitted.stdout)["split_binding"]

        caller_module = compile_g_profile(caller_source)[2]
        self.cir.write_bytes(canonical_bytes(caller_module))
        caller = self.root / "consumer.o"
        flags = ("--split-function", "add", "--partition", "caller", "--provider-cir", str(provider_cir))
        emitted = self.run_emitter(caller, split=flags)
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        receipt = json.loads(emitted.stdout)
        self.assertNotEqual(receipt["cir_sha256"], export["provider_cir_sha256"])
        self.assertEqual({**export, "partition": "caller"}, receipt["split_binding"])
        cases = [(2, 40), (2**64 - 1, 2)]
        result = self.run_linked(caller, cases, extra_objects=[callee])
        self.assertEqual(result.returncode, 0, result.stderr)
        u64 = next(row["type_sha256"] for row in caller_module["interface"]["types"]
                   if row["type"] == {"kind": "primitive", "name": "u64"})
        expected = [
            execute_structured_linked_module_0_3(caller_module, "main", [
                {"type_sha256": u64, "value": value} for value in case
            ])["result"]["value"] for case in cases
        ]
        self.assertEqual(result.stdout, struct.pack("<QQ", *expected))

        original = caller.read_bytes()
        variants = [
            (provider_source.replace("u64.add.wrapping", "u64.add.saturating"), b"provider body differs"),
            (provider_source.replace("a:u64", "a:u32").replace("u64.add.wrapping a b", "u64.add.wrapping b b"),
             b"provider signature differs"),
        ]
        for source, diagnostic in variants:
            with self.subTest(diagnostic=diagnostic):
                provider_cir.write_bytes(canonical_bytes(compile_g_profile(source)[2]))
                rejected = self.run_emitter(caller, split=flags)
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn(diagnostic, rejected.stderr)
                self.assertEqual(caller.read_bytes(), original)

    def test_structured_binding_and_scalar_signature_policy(self):
        from ailig.tests.test_composition_0_4 import SOURCE as binding
        from ailig.tests.test_profile_control_0_4 import changed_signatures

        obj = self.root / "binding.o"
        for local in ("other", "param"):
            self.cir.write_text(binding.replace("param", local), encoding="utf-8")
            self.run_emitter(obj, split=("--source",)).check_returncode()
            native = self.run_linked(obj, [(3, 10), (2**63, 1)])
            self.assertEqual(native.stdout, struct.pack("<QQ", 16, 1))
        prior = obj.read_bytes()
        module = compile_g_profile(binding)[2]
        for patch in ({"abi": "c"}, {"effects": ["external"]}):
            modified = changed_signatures({"module": module, "plan_sha256": ""}, patch,
                                          [{"kind": "primitive", "name": "u64"}] * 2)
            self.cir.write_bytes(canonical_bytes(modified["module"]))
            result = self.run_emitter(obj)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"scalar emission requires the ailig ABI", result.stderr)
            self.assertEqual(obj.read_bytes(), prior)

    def test_structured_stack_branch_join_and_rejections(self):
        from ailig.tests.test_composition_0_4 import FLOW

        obj = self.root / "flow.o"
        self.cir.write_text(FLOW)
        self.run_emitter(obj, split=("--source",)).check_returncode()
        cases = [(41, 42), (40, 42), (41, 2**63), (0, 0)]
        native = self.run_linked(obj, cases)
        self.assertEqual(native.returncode, 0)
        self.assertEqual(native.stdout, struct.pack("<QQQQ", 84, 2**64 - 2, 0, 0))
        prior = obj.read_bytes()
        prefix, miss = FLOW.split("block miss")
        free = next(line for line in FLOW.splitlines() if line.startswith("let released:"))
        alloc = next(line for line in FLOW.splitlines() if line.startswith("let cell:"))
        replacement = alloc.replace("let cell:", "let other:").replace("param:a", "param:b")
        different = miss.replace("jump ", free + "\n" + replacement + "\njump ").replace(
            'arguments":[{"source":"param:cell"', 'arguments":[{"source":"other:value"')
        aliased = FLOW.replace('{"name":"b","type":"u64"},{"name":"cell","type":"ref"}]',
                               '{"name":"b","type":"u64"},{"name":"cell","type":"ref"},{"name":"copy","type":"ref"}]')
        aliased = aliased.replace('{"source":"cell:value","type":"ref"}]',
                                  '{"source":"cell:value","type":"ref"},{"source":"cell:value","type":"ref"}]')
        dropped = FLOW.replace("let observed:", alloc.replace("let cell:", "let other:") + "\nlet observed:")
        for source, reason in (
            (prefix + "block miss" + miss.replace("jump ", free + "\njump "), b"requires a live reference"),
            (prefix + "block miss" + different, b"provenance differs at join"),
            (aliased, b"cannot alias unique references"),
            (dropped, b"drops a live allocation"),
            (FLOW.replace("u64.add.wrapping", "u64.add.checked"), b"terminal trap environment"),
        ):
            with self.subTest(reason=reason):
                self.cir.write_text(source)
                result = self.run_emitter(obj, split=("--source",))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)
                self.assertEqual(obj.read_bytes(), prior)

    def test_structured_stack_scalar_rules_traps_and_invalid_arrays(self):
        from ailig.tests.test_composition_0_4 import CAS

        obj = self.root / "arithmetic.o"
        for opcode, operand, expected in (
            ("add.wrapping", 42, 84), ("mul.saturating", 2**64 - 1, 2**64 - 1),
            ("div.checked", 2, 21), ("rem", 4, 2), ("shl", 1, 84), ("xor", 255, 213),
            ("add.checked", 2**64 - 1, None), ("shr", 64, None), ("div.checked", 0, None),
        ):
            with self.subTest(opcode=opcode, operand=operand):
                ty = "u32" if opcode in ("shr", "shl") else "u64"
                op = {"effects": [], "inputs": [{"name": "left", "source": "answer:value", "type": "u64"},
                                                {"literal": operand, "name": "right", "type": ty}]}
                line = f"let total:u64 = u64.{opcode} " + canonical_bytes(op).decode()
                text = CAS.replace("let released:", line + "\nlet released:").replace(
                    'return {"value":{"source":"answer:', 'return {"value":{"source":"total:')
                if ty == "u32":
                    text = text.replace("type u64 =", 'type u32 = {"kind":"primitive","name":"u32"}\ntype u64 =')
                self.cir.write_text(text)
                emitted = self.run_emitter(obj, split=("--source",), terminal_traps=True)
                self.assertEqual(emitted.returncode, 0, emitted.stderr)
                native = self.run_linked(obj, [(41, 42)])
                if expected is None:
                    self.assertEqual(native.returncode, -signal.SIGILL)
                else:
                    self.assertEqual(native.stdout, struct.pack("<Q", expected))
        prior = obj.read_bytes()
        for raw in ("{}", '""'):
            extra = 'let extra:unit = atomic.fence {"effects":["synchronization"],"inputs":' + raw + ',"order":"seq_cst"}'
            self.cir.write_text(CAS.replace("let cell:", extra + "\nlet cell:"))
            result = self.run_emitter(obj, split=("--source",))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"array", result.stderr)
            self.assertEqual(obj.read_bytes(), prior)

    def test_native_stack_round_trip_matches_memory_interpreter(self):
        path = TARGET.parents[2] / "ailig/examples/m4_stack_u64.ailig"
        source = path.read_bytes()
        module = g_memory_0_4.compile(source.decode("utf-8"))
        self.cir.write_bytes(source)
        obj = self.root / "stack.o"
        result = self.run_emitter(obj, split=("--source",))
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = json.loads(result.stdout)
        self.assertEqual(evidence["source_sha256"], sha256(source).hexdigest())
        g_memory_0_4.validate_source_map(evidence["source_map"], source.decode("utf-8"))
        self.assertEqual(evidence["cir_sha256"], sha256(canonical_bytes(module)).hexdigest())

        u64 = next(row["type_sha256"] for row in module["interface"]["types"]
                   if row["type"] == {"kind": "primitive", "name": "u64"})
        model = memory_fixture("freestanding", 64).model
        limits = build_structured_linked_execution_limits_0_3(16, 100, 100, 4096, 8192)
        cases = [(1, 42), (42, 0), (0, 2**64 - 1)]
        expected = []
        for case in cases:
            program = memory_execution_0_4.build_program(
                module, model, [], "main",
                [{"type_sha256": u64, "value": value} for value in case], limits,
            )
            receipt = memory_execution_0_4.execute(program)
            self.assertEqual(receipt["memory_state"]["total_bytes"], 0)
            expected.append(receipt["result"]["value"])
        result = self.run_linked(obj, cases)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, struct.pack("<QQQ", *expected))

        lines = source.decode("utf-8").splitlines()
        read_index = next(i for i, line in enumerate(lines) if line.startswith("let answer:"))
        release_index = next(i for i, line in enumerate(lines) if line.startswith("let released:"))
        lines[read_index], lines[release_index] = lines[release_index], lines[read_index]
        self.cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
        prior = obj.read_bytes()
        rejected = self.run_emitter(obj, split=("--source",))
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn(b"stack reference is not a live local allocation", rejected.stderr)
        self.assertEqual(obj.read_bytes(), prior)

    def test_structured_memory_fence_lowers_between_stack_accesses(self):
        source = (TARGET.parents[2] / "ailig/examples/m4_stack_u64.ailig").read_text()
        source = source.replace('fn main = {"effects":["memory"]',
                                'fn main = {"effects":["memory","synchronization"]')
        fence = 'let barrier:unit = atomic.fence {"effects":["synchronization"],"inputs":[],"order":"acquire"}'
        source = source.replace("let answer:", fence + "\nlet answer:")
        module = g_memory_0_4.compile(source)
        self.cir.write_text(source, encoding="utf-8")
        obj = self.root / "fence.o"
        result = self.run_emitter(obj, split=("--source",))
        self.assertEqual(result.returncode, 0, result.stderr)
        disassembly = subprocess.check_output(["objdump", "-d", obj], text=True, timeout=10)
        self.assertEqual(disassembly.count("mfence"), 1)
        before, after = disassembly.split("mfence")
        self.assertIn("(%rsp)", before)
        self.assertIn("(%rsp)", after)
        result = self.run_linked(obj, [(1, 42), (42, 0), (0, 2**64 - 1)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, struct.pack("<QQQ", 42, 0, 2**64 - 1))

        import jsonschema
        schema_path = TARGET.parents[2] / "ailig/schemas/structured-memory-function-body-0.4.schema.json"
        jsonschema.validate(module["bodies"][0], json.loads(schema_path.read_text()))
        for invalid in (
            source.replace('"acquire"', '"relaxed"'),
            source.replace('["memory","synchronization"]', '["memory"]', 1),
            source.replace("profile freestanding", "profile hosted"),
        ):
            with self.assertRaises(ValidationError):
                g_memory_0_4.compile(invalid)

    def test_structured_atomic_fetch_add_emits_locked_stack_update(self):
        source = (TARGET.parents[2] / "ailig/examples/m4_stack_u64.ailig").read_text()
        source = source.replace('fn main = {"effects":["memory"]',
                                'fn main = {"effects":["memory","synchronization"]')
        source = "\n".join(
            'let old:u64 = atomic.fetch-add {"effects":["memory","synchronization"],'
            '"inputs":[{"name":"reference","source":"cell:value","type":"ref"},'
            '{"name":"value","source":"param:b","type":"u64"}],"order":"acq_rel"}'
            if line.startswith("let written:") else line for line in source.splitlines()
        ) + "\n"

        obj = self.root / "atomic-stack.o"
        cases = [(0xAA, 0x0F), (2**64 - 1, 2), (0, 1)]
        results = {
            "add": ((185, 1, 1), "xadd"),
            "sub": ((155, 2**64 - 3, 2**64 - 1), "xadd"),
            "and": ((0x0A, 2, 0), "cmpxchg"),
            "or": ((0xAF, 2**64 - 1, 1), "cmpxchg"),
            "xor": ((0xA5, 2**64 - 3, 1), "cmpxchg"),
        }
        for operation, (updated, instruction) in results.items():
            program = source.replace("atomic.fetch-add", f"atomic.fetch-{operation}")
            for returned, expected in (("answer", updated), ("old", tuple(left for left, _ in cases))):
                with self.subTest(operation=operation, returned=returned):
                    self.cir.write_text(
                        program.replace('"source":"answer:value"', f'"source":"{returned}:value"'),
                        encoding="utf-8",
                    )
                    emitted = self.run_emitter(obj, split=("--source",))
                    self.assertEqual(emitted.returncode, 0, emitted.stderr)
                    disassembly = subprocess.check_output(["objdump", "-d", obj], text=True, timeout=10)
                    self.assertRegex(disassembly, rf"lock\s+{instruction}.*\(%rsp\)")
                    native = self.run_linked(obj, cases)
                    self.assertEqual(native.returncode, 0, native.stderr)
                    self.assertEqual(native.stdout, struct.pack("<QQQ", *expected))

        with self.assertRaises(ValidationError):
            g_memory_0_4.compile(source.replace('"acq_rel"', '"consume"'))
        lines = source.splitlines()
        fetch = next(i for i, line in enumerate(lines) if line.startswith("let old:"))
        release = next(i for i, line in enumerate(lines) if line.startswith("let released:"))
        lines.insert(fetch, lines.pop(release))
        self.cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
        original = obj.read_bytes()
        rejected = self.run_emitter(obj, split=("--source",))
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn(b"stack reference is not a live local allocation", rejected.stderr)
        self.assertEqual(obj.read_bytes(), original)

    def test_structured_atomic_load_store_and_exchange_native(self):
        source = (TARGET.parents[2] / "ailig/examples/m4_stack_u64.ailig").read_text()
        source = source.replace('fn main = {"effects":["memory"]',
                                'fn main = {"effects":["memory","synchronization"]')
        effects = '"effects":["memory","synchronization"]'
        cell = '{"name":"reference","source":"cell:value","type":"ref"}'
        store = (
            f'let written:unit = atomic.store {{{effects},"inputs":[{cell},'
            '{"literal":41,"name":"value","type":"u64"}],"order":"seq_cst"}'
        )
        swap = (
            f'let prior:u64 = atomic.exchange {{{effects},"inputs":[{cell},'
            '{"name":"value","source":"param:b","type":"u64"}],"order":"acq_rel"}'
        )
        load = f'let answer:u64 = atomic.load {{{effects},"inputs":[{cell}],"order":"seq_cst"}}'
        source = "\n".join(
            store + "\n" + swap if line.startswith("let written:") else
            load if line.startswith("let answer:") else line for line in source.splitlines()
        ) + "\n"
        obj = self.root / "atomic-local.o"
        for returned, expected in (("answer", 42), ("prior", 41)):
            self.cir.write_text(source.replace('"source":"answer:value"', f'"source":"{returned}:value"'))
            emitted = self.run_emitter(obj, split=("--source",))
            self.assertEqual(emitted.returncode, 0, emitted.stderr)
            disassembly = subprocess.check_output(["objdump", "-d", obj], text=True, timeout=10)
            self.assertEqual(disassembly.count("xchg"), 2)
            self.assertIn("mfence", disassembly)
            native = self.run_linked(obj, [(0, 42)])
            self.assertEqual(native.returncode, 0, native.stderr)
            self.assertEqual(native.stdout, struct.pack("<Q", expected))

        for invalid in (
            source.replace('"seq_cst"', '"acquire"', 1),
            source.replace(load, load.replace('"seq_cst"', '"release"')),
            source.replace('"access":"unique"', '"access":"shared"'),
        ):
            with self.assertRaises(ValidationError):
                g_memory_0_4.compile(invalid)

    def test_structured_compare_exchange_updates_only_on_match(self):
        source = (TARGET.parents[2] / "ailig/examples/m4_stack_u64.ailig").read_text()
        source = source.replace('fn main = {"effects":["memory"]',
                                'fn main = {"effects":["memory","synchronization"]')
        cas = (
            'let old:u64 = atomic.compare-exchange {"effects":["memory","synchronization"],'
            '"failure_order":"acquire","inputs":[{"literal":41,"name":"expected","type":"u64"},'
            '{"name":"reference","source":"cell:value","type":"ref"},'
            '{"name":"value","source":"param:b","type":"u64"}],"order":"acq_rel"}'
        )
        source = "\n".join(
            cas if line.startswith("let written:") else line for line in source.splitlines()
        ) + "\n"
        obj = self.root / "compare-exchange.o"
        for value, expected in (("answer", (42, 40)), ("old", (41, 40))):
            with self.subTest(value=value):
                self.cir.write_text(source.replace('"source":"answer:value"', f'"source":"{value}:value"'))
                emitted = self.run_emitter(obj, split=("--source",))
                self.assertEqual(emitted.returncode, 0, emitted.stderr)
                disassembly = subprocess.check_output(["objdump", "-d", obj], text=True, timeout=10)
                self.assertRegex(disassembly, r"lock\s+cmpxchg.*\(%rsp\)")
                native = self.run_linked(obj, [(41, 42), (40, 42)])
                self.assertEqual(native.returncode, 0, native.stderr)
                self.assertEqual(native.stdout, struct.pack("<QQ", *expected))
        for invalid in (
            source.replace('"failure_order":"acquire",', ''),
            source.replace('"failure_order":"acquire"', '"failure_order":"release"'),
            source.replace('"order":"acq_rel"', '"order":"relaxed"'),
        ):
            with self.assertRaises(ValidationError):
                g_memory_0_4.compile(invalid)

    def test_structured_atomic_borrow_through_nested_native_calls(self):
        from ailig.tests.test_memory_execution_0_4 import Builder, REF, U64, UNIT

        effects = ("memory", "synchronization")

        def program(invalid=None, arguments=(41, 42)):
            b = Builder("freestanding")

            def call(name, callee, cell):
                ports = [b.port("arg0000", U64, "param:b"), b.port("arg0001", REF, cell)]
                if invalid == "alias":
                    ports.append(b.port("arg0002", REF, cell))
                return b.op(
                    name, "call.memory", U64, ports, effects,
                    callee=callee, ownership="move" if invalid == "move" else "borrow",
                )

            params = [("b", U64), ("cell", REF)]
            if invalid == "alias":
                params.append(("other", REF))
            cas = b.op(
                "old", "atomic.compare-exchange", U64,
                [b.port("expected", U64, literal=41),
                 b.port("reference", REF, "param:cell"), b.port("value", U64, "param:b")],
                effects, order="acq_rel", failure_order="acquire",
            )
            leaf = [cas]
            if invalid == "free-borrow":
                leaf.append(b.op("released", "mem.free", UNIT,
                                 [b.port("value", REF, "param:cell")], ["memory"]))
            b.function("leaf", params, U64, leaf, "old:value", effects, export=False)
            b.function("relay", params, U64, [call("old", "leaf", "param:cell")],
                       "old:value", effects, export=False)
            cell = b.op("cell", "mem.alloc", REF, [b.port("value", U64, "param:a")],
                        ["memory"], region="local", capability=None, storage="stack",
                        representation="native")
            release = b.op("released", "mem.free", UNIT,
                           [b.port("value", REF, "cell:value")], ["memory"])
            update = b.op(
                "update", "atomic.fetch-add", U64,
                [b.port("reference", REF, "cell:value"), b.port("value", U64, "param:b")],
                effects, order="relaxed",
            )
            answer = b.op("answer", "atomic.load", U64, [b.port("reference", REF, "cell:value")],
                          effects, order="acquire")
            ops = [cell, call("previous", "relay", "cell:value"), update, answer, release]
            if invalid == "dead":
                ops.insert(1, ops.pop())
            b.function("main", [("a", U64), ("b", U64)], U64, ops, "answer:value", effects)
            return b.program(arguments=[{"type_sha256": b.identity(U64), "value": value}
                                        for value in arguments])

        module = program()["module"]
        self.cir.write_text(g_memory_0_4.format_module(module), encoding="utf-8")
        obj = self.root / "borrowed-atomic.o"
        emitted = self.run_emitter(obj, split=("--source",))
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        original = obj.read_bytes()
        self.assertEqual(self.run_emitter(obj, split=("--source",)).returncode, 0)
        self.assertEqual(obj.read_bytes(), original)
        disassembly = subprocess.check_output(["objdump", "-d", obj], text=True, timeout=10)
        self.assertEqual(disassembly.count("call"), 2)
        self.assertRegex(disassembly, r"lock\s+cmpxchg.*\(%rdi\)")
        cases = [(41, 42), (40, 42), (41, 2**64 - 1)]
        native = self.run_linked(obj, cases)
        self.assertEqual(native.returncode, 0, native.stderr)
        expected = [memory_execution_0_4.execute(program(arguments=args))["result"]["value"]
                    for args in cases]
        self.assertEqual(expected, [84, 82, 2**64 - 2])
        self.assertEqual(native.stdout, struct.pack("<QQQ", *expected))

        for invalid, diagnostic in (
            ("move", b"native stack calls require borrowed arguments"),
            ("free-borrow", b"native stack functions cannot free a borrowed reference"),
            ("dead", b"native stack call requires a live u64 reference"),
            ("alias", b"native stack calls cannot alias unique references"),
        ):
            with self.subTest(invalid=invalid):
                self.cir.write_text(g_memory_0_4.format_module(program(invalid)["module"]),
                                    encoding="utf-8")
                rejected = self.run_emitter(obj, split=("--source",))
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn(diagnostic, rejected.stderr)
                self.assertEqual(obj.read_bytes(), original)

    def test_structured_borrowed_return_across_native_calls(self):
        source = (Path(__file__).resolve().parents[2] / "ailig/examples/m5_return_borrow.ailig").read_text()
        obj = self.root / "returned.o"
        cases = [(41, 1), (19, 0), (2**64 - 1, 2), (1, 2**64 - 1)]
        call = next(line for line in source.splitlines() if line.startswith("let view:") and "relay" in line)
        again = call.replace("let view:", "let chained:").replace("one:value", "view:value")
        chained = source.replace('let old:', again + '\nlet old:').replace(
            '"reference","source":"view:value"', '"reference","source":"chained:value"')
        selected = (Path(__file__).resolve().parents[2] / "ailig/examples/m5_select_borrow.ailig").read_text()
        separate = source.replace('"false_arguments":[{"source":"param:b"', '"false_arguments":[{"source":"param:a"')
        separate = separate.replace('"literal":0', '"literal":1')
        for text, expected in (
            (selected, (42, 19, 2**64 - 1, 1)),
            (selected.replace('"reference","source":"one:value"', '"reference","source":"two:value"'),
             (1, 0, 4, 2**64 - 2)),
            (selected.replace('"reference","source":"one:value"', '"reference","source":"view:value"'),
             (42, 0, 4, 2**64 - 2)),
            (separate, (42, 19, 2**64 - 1, 1)),
            (source, (42, 19, 1, 0)),
            (chained, (42, 19, 1, 0)),
            (source.replace('arguments":[{"source":"param:b"', 'arguments":[{"source":"param:a"'),
             (41, 19, 2**64 - 1, 1)),
        ):
            self.cir.write_text(text)
            emitted = self.run_emitter(obj, split=("--source",))
            self.assertEqual(emitted.returncode, 0, emitted.stderr)
            run = self.run_linked(obj, cases)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout, struct.pack("<4Q", *expected))
        original = obj.read_bytes()
        lines = source.splitlines()
        free = next(line for line in lines if line.startswith("let freeone:"))
        aliased = call.replace("let view:", "let another:").replace("two:value", "view:value")
        local = next(line for line in lines if line.startswith("let two:"))
        relay = source.replace('return {"value":{"source":"view:value"', local + '\nreturn {"value":{"source":"two:value"')
        free_two = next(line for line in lines if line.startswith("let freetwo:"))
        expired = selected.replace(free_two + "\n", "").replace(call, call + "\n" + free_two)
        mixed = selected.replace('let view:ref = call.memory {"callee":"select"',
                              local + '\nlet view:ref = call.memory {"callee":"select"')
        mixed = mixed.replace('"arg0000","source":"param:b"', '"arg0000","source":"two:value"')
        for invalid, diagnostic in (
            (mixed, b"frame-local or expired"),
            (expired, b"not a live local"),
            (selected.replace(call, call + "\n" + again), b"cannot alias unique"),
            (source.replace(free, free.replace("one:value", "view:value")), b"cannot free a borrowed"),
            (source.replace(free + "\n", "").replace(call, call + "\n" + free), b"not a live local"),
            (source.replace(call, call + "\n" + aliased), b"cannot alias unique"),
            (relay, b"frame-local or expired"),
        ):
            with self.subTest(diagnostic=diagnostic):
                self.cir.write_text(invalid)
                rejected = self.run_emitter(obj, split=("--source",))
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn(diagnostic, rejected.stderr)
                self.assertEqual(obj.read_bytes(), original)

    def test_unsupported_opcode_preserves_existing_output(self):
        self.cir.write_bytes(canonical_bytes(
            compile_g_profile(SOURCE.replace("u64.add.wrapping", "u64.to-u64.wrapping").replace("u64.to-u64.wrapping a b", "u64.to-u64.wrapping a"))[2]
        ))
        output = self.root / "existing.o"
        output.write_bytes(b"prior output")
        result = self.run_emitter(output)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"unsupported scalar operation: u64.to-u64.wrapping", result.stderr)
        self.assertEqual(output.read_bytes(), b"prior output")
        self.assertFalse(result.stdout)

    def test_wrong_assembler_pin_publishes_no_output(self):
        output = self.root / "output.o"
        result = self.run_emitter(output, "0" * 64)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"assembler digest mismatch", result.stderr)
        self.assertFalse(output.exists())
        self.assertFalse(result.stdout)


class FreestandingTests(unittest.TestCase):
    def setUp(self):
        from ailig import freestanding_0_1
        self.backend = freestanding_0_1
        self.source = TARGET.parents[2]/"ailig/examples/m5_atomic_flow.ailig"
        self.pins = [sha256(Path("/usr/bin",name).read_bytes()).hexdigest()
                     for name in ("as","ld")]

    def test_output_cannot_replace_an_input(self):
        from ailig.backends.x86_64_scalar_0_1 import emit
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "input.ailig"
            src.write_bytes(self.source.read_bytes())
            abi = Path(tmp) / "abi.json"
            abi.write_bytes(TARGET.read_bytes())
            for protected in (src, abi):
                prior = protected.read_bytes()
                with self.subTest(path=protected), self.assertRaisesRegex(ValueError, "distinct output"):
                    emit(src, abi, Path("/usr/bin/as"), self.pins[0], protected, source=True)
                self.assertEqual(protected.read_bytes(), prior)

    def test_atomic_objects_require_boolean_trap_mode(self):
        from ailig.backends.x86_64_scalar_0_1 import emit
        src = self.source.with_name("m5_atomic_u64.ailig")
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "atomic.o"
            args = (src, TARGET, Path("/usr/bin/as"), self.pins[0], out)
            emit(*args, source=True)
            original = out.read_bytes()
            self.assertEqual(original[:4], b"\x7fELF")
            for bad in ("false", 1):
                with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "boolean"):
                    emit(*args, source=True, terminal_traps=bad)
                self.assertEqual(out.read_bytes(), original)

    def test_startup_excludes_cell_and_table_signatures(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "lab.elf"
            self.backend.build(self.source, TARGET, out, *self.pins)
            before = out.read_bytes()
            table = Path(tmp) / "table.ailig"
            text = self.source.with_name("indirect_call.ailig").read_text(encoding="utf-8")
            table.write_text(text.replace("ailig 0.3", "ailig 0.4").replace(
                "profile pure", "profile freestanding"), encoding="utf-8")
            for bad in (self.source.with_name("m5_atomic_u64.ailig"), table):
                with self.subTest(path=bad), self.assertRaisesRegex(ValueError, "laboratory startup"):
                    self.backend.build(bad, TARGET, out, *self.pins)
                self.assertEqual(out.read_bytes(), before)

    def test_boot_from_poisoned_ram(self):
        result = self.backend.smoke(self.source,TARGET)
        self.assertEqual((result["mailbox"],result["trap"]),(84,3))
        self.assertEqual([s["flags"] for s in result["segments"]],[5,6])

    def test_reject_malformed_images_and_preserve_output(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"image"
            self.backend.build(self.source,TARGET,out,*self.pins)
            data = out.read_bytes()
            for offset in [0,16,18,24,32,40,56,64,68,72,80,96,104,112,120,124,152,160,8192]:
                with self.subTest(offset=offset), self.assertRaises(ValueError):
                    bad = bytearray(data)
                    bad[offset] ^= 2
                    self.backend.inspect_image(bytes(bad))
            for bad in [b"", data[:-1], data+b"garbage"]:
                with self.assertRaises(ValueError):
                    self.backend.inspect_image(bad)
            with self.assertRaises(ValueError):
                self.backend.build(self.source,TARGET,out,self.pins[0],"0"*64)
            self.assertEqual(data,out.read_bytes())
            with self.assertRaises(ValueError):
                self.backend.smoke(out,TARGET)
            result = subprocess.run([sys.executable,"-m","ailig.freestanding_0_1",
                                     "inspect",self.source],capture_output=True)
            self.assertEqual(result.returncode,1)
            self.assertEqual(json.loads(result.stderr)["stage"],"inspect")


if __name__ == "__main__":
    unittest.main()
