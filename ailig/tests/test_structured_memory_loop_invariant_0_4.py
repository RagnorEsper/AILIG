from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from copy import deepcopy
from pathlib import Path
from ailig.structured_memory_loop_invariant_0_4 import build_structured_memory_loop_invariant_plan_0_4,prove_structured_memory_loop_invariant_0_4
from ailig.structured_memory_schedule_0_4 import build_structured_memory_schedule_0_4
from ailig.tests.test_structured_memory_join_0_4 import fixture as join_fixture
from ailig.validator import ValidationError
ROOT=Path(__file__).resolve().parents[1];RUST_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
def fixture(*,initialized=True,asymmetric=False):
 source=join_fixture();placements=[deepcopy(item) for item in source["placements"] if item["operation"]["op"]=="memory.write"]
 if asymmetric:placements.append({"operation":{"id":"release-left","op":"memory.release-loan","loan":"request-view"},"function":"main","block":"left-path","event":"before-terminator","anchor":"jump","occurrence":0,"order":1})
 placements.sort(key=lambda item:(item["function"],item["block"],item["event"],item["anchor"],item["occurrence"],item["order"]));schedule=build_structured_memory_schedule_0_4(source["module"],source["memory"],placements);initial={"regions":[{"name":"request","state":"alive","initialized":initialized}],"loans":[{"name":"request-view","state":"active"}]};return build_structured_memory_loop_invariant_plan_0_4(schedule,initial)
class StructuredMemoryLoopInvariant04Tests(unittest.TestCase):
 def rust(self,value):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/"invariant.json";path.write_text(json.dumps(value),encoding="utf-8");return subprocess.run([str(RUST_BINARY),"prove-structured-memory-loop-invariant-0.4",str(path)],capture_output=True,text=True,encoding="utf-8")
 def test_all_iteration_paths_preserve_persistent_authority(self):
  value=fixture();proof=prove_structured_memory_loop_invariant_0_4(value);self.assertEqual(1,len(proof["joins"]));self.assertEqual(proof["initial_state"],proof["exit_states"][0]);self.assertEqual(2,len(proof["exit_states"]));
  if RUST_BINARY.exists():
   process=self.rust(value);self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(proof,json.loads(process.stdout))
 def test_path_specific_release_breaks_join_invariant(self):
  value=fixture(asymmetric=True)
  with self.assertRaisesRegex(ValidationError,"states differ at control-flow join"):prove_structured_memory_loop_invariant_0_4(value)
  if RUST_BINARY.exists():
   process=self.rust(value);self.assertNotEqual(0,process.returncode);self.assertIn("states differ at control-flow join",process.stderr)
 def test_initialization_change_breaks_iteration_invariant(self):
  value=fixture(initialized=False)
  with self.assertRaisesRegex(ValidationError,"does not preserve temporal invariant"):prove_structured_memory_loop_invariant_0_4(value)
  if RUST_BINARY.exists():
   process=self.rust(value);self.assertNotEqual(0,process.returncode);self.assertIn("does not preserve temporal invariant",process.stderr)
if __name__=="__main__":unittest.main()
