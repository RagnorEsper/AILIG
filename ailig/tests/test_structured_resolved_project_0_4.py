from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.structured_dependency_solver_0_4 import build_structured_package_release_0_4
from ailig.structured_package_store_0_3 import StructuredPackageStore03
from ailig.structured_resolved_project_0_4 import build_resolved_structured_project_0_4,run_resolved_structured_project_tests_0_4,validate_resolved_structured_project_build_0_4
from ailig.tests.test_structured_multi_project_0_3 import StructuredMultiProject03Tests
ROOT_DIR=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT_DIR/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")
class StructuredResolvedProject04Tests(unittest.TestCase):
 def fixture(self,directory):
  manifest,_,resolved=StructuredMultiProject03Tests().fixture();store=StructuredPackageStore03(Path(directory)/"store")
  for artifact in resolved.values():store.publish(artifact)
  releases=[build_structured_package_release_0_4(name,"1.0.0",artifact["artifact_sha256"],[]) for name,artifact in sorted(resolved.items())];requirements=[{"name":name,"constraint":"=1.0.0"} for name in sorted(resolved)]
  return manifest,resolved,releases,requirements,store
 def test_one_transaction_resolves_store_links_and_builds(self):
  from ailig.tests.test_g_structured_linker_0_3 import ROOT_MULTIPLE
  with tempfile.TemporaryDirectory() as directory:
   manifest,_,releases,requirements,store=self.fixture(directory);build=build_resolved_structured_project_0_4(manifest,ROOT_MULTIPLE,requirements,releases,store);validate_resolved_structured_project_build_0_4(build,manifest,ROOT_MULTIPLE,requirements,releases,store);self.assertEqual(["demo.inc","demo.math"],[v["name"] for v in build["lock"]["packages"]]);self.assertEqual("ailig.locked-structured-project-build/0.3",build["build"]["schema"])
 def test_python_rust_build_and_report_parity(self):
  from ailig.tests.test_g_structured_linker_0_3 import ROOT_MULTIPLE
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);manifest,_,releases,requirements,store=self.fixture(directory);expected=build_resolved_structured_project_0_4(manifest,ROOT_MULTIPLE,requirements,releases,store);report=run_resolved_structured_project_tests_0_4(expected,manifest)
   paths={"manifest":root/"manifest.json","source":root/"main.ailig","build":root/"build.json"};paths["manifest"].write_text(json.dumps(manifest),encoding="utf-8");paths["source"].write_bytes(ROOT_MULTIPLE.encode());paths["build"].write_text(json.dumps(expected),encoding="utf-8")
   built=subprocess.run([str(AILIG_BINARY),"build-resolved-structured-project-0.4",str(paths["manifest"]),str(paths["source"]),json.dumps(requirements),json.dumps(releases),str(root/"store")],capture_output=True,text=True,encoding="utf-8");tested=subprocess.run([str(AILIG_BINARY),"test-resolved-structured-project-0.4",str(paths["build"]),str(paths["manifest"])],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,built.returncode,built.stderr);self.assertEqual(expected,json.loads(built.stdout));self.assertEqual(0,tested.returncode,tested.stderr);self.assertEqual(report,json.loads(tested.stdout))
 def test_missing_store_object_fails_before_linking(self):
  from ailig.tests.test_g_structured_linker_0_3 import ROOT_MULTIPLE
  with tempfile.TemporaryDirectory() as directory:
   manifest,_,releases,requirements,_=self.fixture(directory);empty=StructuredPackageStore03(Path(directory)/"empty")
   with self.assertRaisesRegex(ValueError,"cannot load object"):build_resolved_structured_project_0_4(manifest,ROOT_MULTIPLE,requirements,releases,empty)
if __name__=="__main__":unittest.main()
