from __future__ import annotations
import unittest
import json
import os
import subprocess
import tempfile
import random
from pathlib import Path
from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3
from ailig.bounded_project_0_3 import build_bounded_project_manifest_0_3, build_bounded_project_0_3
from ailig.bounded_runtime_artifact_0_3 import build_bounded_runtime_artifact_0_3, execute_bounded_runtime_artifact_0_3
from ailig.g_bounded_parser_0_3 import compile_g_bounded_0_3, format_g_bounded_0_3
from ailig.g_bounded_transaction_0_3 import run_g_bounded_transaction_0_3

ROOT=Path(__file__).resolve().parents[1]
AILIG_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")

CALCULATOR = '''ailig 0.3
module calculator.demo
profile pure
export fn calculate(left:u64, right:u64) -> u64
  let two:u64 = 2
  let sum:u64 = u64.add.checked left right
  let scaled:u64 = u64.mul.checked sum two
  return scaled
end
'''

class BoundedArithmetic03Tests(unittest.TestCase):
    def test_calculator_compiles_formats_and_executes(self) -> None:
        self.assertEqual(CALCULATOR, (ROOT/"examples"/"bounded_calculator_0_3.ailig").read_text(encoding="utf-8"))
        _, bodies = compile_g_bounded_0_3(CALCULATOR)
        outcome = execute_typed_function_body_outcome_0_3(bodies["calculate"], [7, 5], max_live_capacity_bytes=64)
        self.assertEqual(24, outcome["receipt"]["result"]["value"])
        self.assertEqual(CALCULATOR, format_g_bounded_0_3(CALCULATOR))
    def test_checked_overflow_is_total(self) -> None:
        source = CALCULATOR.replace("u64.mul.checked sum two", "u64.add.checked sum two")
        _, bodies = compile_g_bounded_0_3(source)
        outcome = execute_typed_function_body_outcome_0_3(bodies["calculate"], [2**64-1, 0], max_live_capacity_bytes=64)
        self.assertEqual("arithmetic_overflow", outcome["failure"]["code"])
    def test_division_by_zero_is_total(self) -> None:
        source = CALCULATOR.replace("u64.mul.checked sum two", "u64.div.checked sum right")
        _, bodies = compile_g_bounded_0_3(source)
        outcome = execute_typed_function_body_outcome_0_3(bodies["calculate"], [4, 0], max_live_capacity_bytes=64)
        self.assertEqual("division_by_zero", outcome["failure"]["code"])
    def test_bool_literal_and_argument_are_typed(self) -> None:
        source='ailig 0.3\nmodule bool.demo\nprofile pure\nexport fn main(value:bool) -> bool\n  let yes:bool = true\n  return yes\nend\n'
        _, bodies=compile_g_bounded_0_3(source)
        outcome=execute_typed_function_body_outcome_0_3(bodies["main"],[False],max_live_capacity_bytes=8)
        self.assertTrue(outcome["receipt"]["result"]["value"])
    def test_python_and_rust_calculator_transactions_are_identical(self) -> None:
        if not AILIG_BINARY.exists(): self.skipTest("AILIG binary is not built")
        cases=[([7,5],64),([2**64-1,0],64)]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"calculator.ailig"; path.write_text(CALCULATOR,encoding="utf-8",newline="")
            for arguments,limit in cases:
                process=subprocess.run([str(AILIG_BINARY),"run-g-bounded-transaction-0.3",str(path),"calculator.ailig","calculate",json.dumps(arguments),str(limit)],capture_output=True,text=True,encoding="utf-8")
                self.assertEqual(0,process.returncode,process.stderr)
                self.assertEqual(run_g_bounded_transaction_0_3(CALCULATOR,"calculator.ailig","calculate",arguments,limit),json.loads(process.stdout))
    def test_comparison_boolean_and_select_are_typed(self) -> None:
        source='''ailig 0.3
module choose.demo
profile pure
export fn maximum(left:u64, right:u64) -> u64
  let choose-left:bool = u64.ge left right
  let result:u64 = value.select choose-left left right
  return result
end
'''
        _,bodies=compile_g_bounded_0_3(source)
        self.assertEqual(9,execute_typed_function_body_outcome_0_3(bodies["maximum"],[9,4],max_live_capacity_bytes=64)["receipt"]["result"]["value"])
        self.assertEqual(7,execute_typed_function_body_outcome_0_3(bodies["maximum"],[3,7],max_live_capacity_bytes=64)["receipt"]["result"]["value"])
        if AILIG_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/"choose.ailig";path.write_text(source,encoding="utf-8",newline="")
                process=subprocess.run([str(AILIG_BINARY),"run-g-bounded-transaction-0.3",str(path),"choose.ailig","maximum","[3,7]","64"],capture_output=True,text=True,encoding="utf-8")
                self.assertEqual(0,process.returncode,process.stderr)
                self.assertEqual(run_g_bounded_transaction_0_3(source,"choose.ailig","maximum",[3,7],64),json.loads(process.stdout))
    def test_calculator_builds_as_portable_runtime_artifact(self) -> None:
        project=build_bounded_project_manifest_0_3(name="bounded-calculator",version="1.0.0",source="src/calculator.ailig",entrypoint="calculate",max_live_capacity_bytes=64)
        artifact=build_bounded_runtime_artifact_0_3(build_bounded_project_0_3(project,CALCULATOR))
        self.assertEqual(30,execute_bounded_runtime_artifact_0_3(artifact,[10,5])["receipt"]["result"]["value"])
        self.assertNotIn('"text"',json.dumps(artifact))
    def test_seeded_checked_arithmetic_matches_integer_model(self) -> None:
        rng=random.Random(0xA11C003)
        for opcode in ("u64.add.checked","u64.sub.checked","u64.mul.checked","u64.div.checked"):
            source=f'ailig 0.3\nmodule property.demo\nprofile pure\nexport fn main(left:u64, right:u64) -> u64\n  let result:u64 = {opcode} left right\n  return result\nend\n'
            _,bodies=compile_g_bounded_0_3(source)
            for _ in range(50):
                left=rng.choice([0,1,2,2**32,2**63,2**64-1,rng.randrange(2**64)])
                right=rng.choice([0,1,2,2**32,2**63,2**64-1,rng.randrange(2**64)])
                outcome=execute_typed_function_body_outcome_0_3(bodies["main"],[left,right],max_live_capacity_bytes=64)
                if opcode=="u64.add.checked": expected=left+right
                elif opcode=="u64.sub.checked": expected=left-right
                elif opcode=="u64.mul.checked": expected=left*right
                else: expected=None if right==0 else left//right
                if expected is None: self.assertEqual("division_by_zero",outcome["failure"]["code"])
                elif not 0<=expected<=2**64-1: self.assertEqual("arithmetic_overflow",outcome["failure"]["code"])
                else: self.assertEqual(expected,outcome["receipt"]["result"]["value"])

if __name__ == "__main__": unittest.main()
