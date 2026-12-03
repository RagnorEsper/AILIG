from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.structured_dependency_solver_0_4 import build_structured_package_release_0_4,flatten_structured_package_lock_0_4,solve_structured_package_lock_0_4,validate_structured_package_lock_0_4
ROOT="1"*64
ROOT_DIR=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT_DIR/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")
def release(name,version,artifact,dependencies=[]):return build_structured_package_release_0_4(name,version,artifact*64,dependencies)
class StructuredDependencySolver04Tests(unittest.TestCase):
 def registry(self):return [release("app.lib","1.0.0","a",[{"name":"core.math","constraint":"^1.0.0"}]),release("app.lib","1.1.0","b",[{"name":"core.math","constraint":"^1.1.0"}]),release("core.math","1.0.0","c"),release("core.math","1.2.0","d"),release("core.math","2.0.0","e")]
 def test_selects_highest_compatible_transitive_closure_deterministically(self):
  requirements=[{"name":"app.lib","constraint":"^1.0.0"}];first=solve_structured_package_lock_0_4(ROOT,requirements,self.registry());second=solve_structured_package_lock_0_4(ROOT,requirements,list(reversed(self.registry())));self.assertEqual(first,second);self.assertEqual([("app.lib","1.1.0"),("core.math","1.2.0")],[(item["name"],item["version"]) for item in first["packages"]]);validate_structured_package_lock_0_4(first,self.registry());self.assertEqual("ailig.structured-package-lock/0.3",flatten_structured_package_lock_0_4(first,self.registry())["schema"])
 def test_conflict_and_cycle_are_explicit(self):
  conflict=self.registry()+[release("other.lib","1.0.0","f",[{"name":"core.math","constraint":"=2.0.0"}])]
  with self.assertRaisesRegex(ValueError,"conflict"):solve_structured_package_lock_0_4(ROOT,[{"name":"app.lib","constraint":"^1.0.0"},{"name":"other.lib","constraint":"=1.0.0"}],conflict)
  cycle=[release("cycle.a","1.0.0","a",[{"name":"cycle.b","constraint":"=1.0.0"}]),release("cycle.b","1.0.0","b",[{"name":"cycle.a","constraint":"=1.0.0"}])]
  with self.assertRaisesRegex(ValueError,"cycle.a -> cycle.b -> cycle.a"):solve_structured_package_lock_0_4(ROOT,[{"name":"cycle.a","constraint":"=1.0.0"}],cycle)
 def test_caret_zero_major_boundaries(self):
  registry=[release("zero.lib","0.2.0","a"),release("zero.lib","0.2.9","b"),release("zero.lib","0.3.0","c")];lock=solve_structured_package_lock_0_4(ROOT,[{"name":"zero.lib","constraint":"^0.2.0"}],registry);self.assertEqual("0.2.9",lock["packages"][0]["version"])
 def test_backtracks_when_highest_release_conflicts_transitively(self):
  registry=[release("app.lib","1.0.0","a",[{"name":"core.lib","constraint":"=1.0.0"}]),release("app.lib","1.1.0","b",[{"name":"core.lib","constraint":"=2.0.0"}]),release("core.lib","1.0.0","c"),release("core.lib","2.0.0","d"),release("peer.lib","1.0.0","e",[{"name":"core.lib","constraint":"=1.0.0"}])];lock=solve_structured_package_lock_0_4(ROOT,[{"name":"app.lib","constraint":"^1.0.0"},{"name":"peer.lib","constraint":"=1.0.0"}],registry);self.assertEqual("1.0.0",next(item["version"] for item in lock["packages"] if item["name"]=="app.lib"))
 def test_python_and_rust_solver_and_flattening_are_identical(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  requirements=[{"name":"app.lib","constraint":"^1.0.0"}];registry=self.registry();expected=solve_structured_package_lock_0_4(ROOT,requirements,registry)
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);lock_path=root/"lock.json";lock_path.write_text(json.dumps(expected),encoding="utf-8");solved=subprocess.run([str(AILIG_BINARY),"solve-structured-package-lock-0.4",ROOT,json.dumps(requirements),json.dumps(registry)],capture_output=True,text=True,encoding="utf-8");flattened=subprocess.run([str(AILIG_BINARY),"flatten-structured-package-lock-0.4",str(lock_path),json.dumps(registry)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,solved.returncode,solved.stderr);self.assertEqual(expected,json.loads(solved.stdout));self.assertEqual(0,flattened.returncode,flattened.stderr);self.assertEqual(flatten_structured_package_lock_0_4(expected,registry),json.loads(flattened.stdout))
if __name__=="__main__":unittest.main()
