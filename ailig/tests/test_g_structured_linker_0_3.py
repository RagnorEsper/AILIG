from __future__ import annotations
import hashlib,json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.g_structured_linker_0_3 import link_g_structured_packages_0_3
from ailig.g_structured_link_outcome_0_3 import link_g_structured_packages_outcome_0_3,validate_g_structured_package_link_outcome_0_3
from ailig.structured_project_0_3 import build_structured_project_manifest_0_3,build_structured_project_0_3
from ailig.structured_runtime_artifact_0_3 import build_structured_runtime_artifact_0_3
from ailig.structured_package_store_0_3 import StructuredPackageStore03,build_structured_package_lock_0_3,resolve_structured_package_lock_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
ROOT_DIR=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT_DIR/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")

DEPENDENCY='''ailig 0.3
module math.package
profile pure
export fn double(value:u64) -> u64
  block entry(value:u64)
    let doubled:u64 = u64.add.checked value value
    return doubled
end
'''
ROOT='''ailig 0.3
module app.root
profile pure
import demo.math.double(value:u64) -> u64
export fn main(value:u64) -> u64
  block entry(value:u64)
    let answer:u64 = call demo.math.double value
    return answer
end
'''
DEPENDENCY_PRIVATE='''ailig 0.3
module math.private
profile pure
export fn compute(value:u64) -> u64
  block entry(value:u64)
    let answer:u64 = call double value
    return answer
end
fn double(value:u64) -> u64
  block entry(value:u64)
    let doubled:u64 = u64.add.checked value value
    return doubled
end
'''
ROOT_PRIVATE=ROOT.replace("demo.math.double", "demo.math.compute")
INCREMENT='''ailig 0.3
module increment.package
profile pure
export fn increment(value:u64) -> u64
  block entry(value:u64)
    let one:u64 = 1
    let result:u64 = u64.add.checked one value
    return result
end
'''
ROOT_MULTIPLE='''ailig 0.3
module app.multiple
profile pure
import demo.inc.increment(value:u64) -> u64
import demo.math.double(value:u64) -> u64
export fn main(value:u64) -> u64
  block entry(value:u64)
    let doubled:u64 = call demo.math.double value
    let answer:u64 = call demo.inc.increment doubled
    return answer
end
'''
class StructuredLinker03Tests(unittest.TestCase):
 def fixture(self):
  limits=build_structured_linked_execution_limits_0_3(8,100,100,64,256);manifest=build_structured_project_manifest_0_3("demo-math","src/math.ailig",hashlib.sha256(DEPENDENCY.encode()).hexdigest(),"double",limits,[]);artifact=build_structured_runtime_artifact_0_3(build_structured_project_0_3(manifest,DEPENDENCY));return limits,manifest,artifact
 def test_locked_import_links_real_body_and_executes(self):
  limits,manifest,artifact=self.fixture()
  with tempfile.TemporaryDirectory() as directory:
   store=StructuredPackageStore03(directory);identity=store.publish(artifact);lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":identity}]);linked=link_g_structured_packages_0_3(ROOT,lock,resolve_structured_package_lock_0_3(lock,store));module=linked["linked"];u64=next(item["type_sha256"] for item in module["interface"]["types"] if item["type"]=={"kind":"primitive","name":"u64"});receipt=execute_structured_linked_module_0_3(module,"main",[{"type_sha256":u64,"value":21}],limits);self.assertEqual(42,receipt["result"]["value"]);self.assertIn("call.pure",[item.get("op") for item in receipt["trace"]]);self.assertIn("demo.math.double",[item.get("function") for item in receipt["trace"]]);self.assertNotIn("linked-default",str(module))
 def test_signature_or_lock_substitution_fails(self):
  _,manifest,artifact=self.fixture();lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":artifact["artifact_sha256"]}])
  with self.assertRaisesRegex(ValueError,"signature mismatch"):link_g_structured_packages_0_3(ROOT.replace("value:u64) -> u64","value:bool) -> u64",1),lock,{"demo.math":artifact})
  with self.assertRaisesRegex(ValueError,"identity differs"):link_g_structured_packages_0_3(ROOT,lock,{"demo.math":dict(artifact,artifact_sha256="0"*64)})
 def test_python_and_rust_link_artifacts_are_identical(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  _,manifest,artifact=self.fixture()
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);store=StructuredPackageStore03(root/"store");identity=store.publish(artifact);lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":identity}]);source_path=root/"main.ailig";lock_path=root/"lock.json";source_path.write_bytes(ROOT.encode());lock_path.write_text(json.dumps(lock),encoding="utf-8");resolved=resolve_structured_package_lock_0_3(lock,store);expected=link_g_structured_packages_0_3(ROOT,lock,resolved);process=subprocess.run([str(AILIG_BINARY),"link-structured-packages-0.3",str(source_path),str(lock_path),str(root/"store")],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(expected,json.loads(process.stdout));outcome=subprocess.run([str(AILIG_BINARY),"link-structured-packages-outcome-0.3",str(source_path),str(lock_path),str(root/"store")],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,outcome.returncode,outcome.stderr);self.assertEqual(link_g_structured_packages_outcome_0_3(ROOT,lock,resolved),json.loads(outcome.stdout))
 def test_private_call_closure_is_qualified_and_executed(self):
  limits=build_structured_linked_execution_limits_0_3(8,100,100,64,256);manifest=build_structured_project_manifest_0_3("private-math","src/math.ailig",hashlib.sha256(DEPENDENCY_PRIVATE.encode()).hexdigest(),"compute",limits,[]);artifact=build_structured_runtime_artifact_0_3(build_structured_project_0_3(manifest,DEPENDENCY_PRIVATE));lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":artifact["artifact_sha256"]}]);linked=link_g_structured_packages_0_3(ROOT_PRIVATE,lock,{"demo.math":artifact})["linked"];u64=next(item["type_sha256"] for item in linked["interface"]["types"] if item["type"]=={"kind":"primitive","name":"u64"});receipt=execute_structured_linked_module_0_3(linked,"main",[{"type_sha256":u64,"value":21}],limits);self.assertEqual(42,receipt["result"]["value"]);self.assertIn("demo.math.double",[item.get("function") for item in receipt["trace"]])
 def test_two_locked_dependencies_compose_deterministically(self):
  limits,math_manifest,math=self.fixture();inc_manifest=build_structured_project_manifest_0_3("increment","src/inc.ailig",hashlib.sha256(INCREMENT.encode()).hexdigest(),"increment",limits,[]);inc=build_structured_runtime_artifact_0_3(build_structured_project_0_3(inc_manifest,INCREMENT));dependencies=[{"name":"demo.inc","artifact_sha256":inc["artifact_sha256"]},{"name":"demo.math","artifact_sha256":math["artifact_sha256"]}];lock=build_structured_package_lock_0_3(math_manifest["manifest_sha256"],dependencies);link=link_g_structured_packages_0_3(ROOT_MULTIPLE,lock,{"demo.inc":inc,"demo.math":math});module=link["linked"];u64=next(item["type_sha256"] for item in module["interface"]["types"] if item["type"]=={"kind":"primitive","name":"u64"});receipt=execute_structured_linked_module_0_3(module,"main",[{"type_sha256":u64,"value":21}],limits);self.assertEqual(43,receipt["result"]["value"]);self.assertEqual({"demo.inc.increment","demo.math.double"},{item.get("function") for item in receipt["trace"] if item.get("function","").startswith("demo.")})
 def test_total_link_outcome_classifies_success_and_failures(self):
  _,manifest,artifact=self.fixture();lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":artifact["artifact_sha256"]}]);resolved={"demo.math":artifact};success=link_g_structured_packages_outcome_0_3(ROOT,lock,resolved);self.assertEqual("succeeded",success["status"]);validate_g_structured_package_link_outcome_0_3(success,ROOT,lock,resolved)
  self.assertEqual("signature_mismatch",link_g_structured_packages_outcome_0_3(ROOT.replace("value:u64) -> u64","value:bool) -> u64",1),lock,resolved)["failure"]["code"]);self.assertEqual("identity_mismatch",link_g_structured_packages_outcome_0_3(ROOT,lock,{"demo.math":dict(artifact,artifact_sha256="0"*64)})["failure"]["code"]);self.assertEqual("invalid_inventory",link_g_structured_packages_outcome_0_3(ROOT,lock,{})["failure"]["code"])

if __name__=="__main__":unittest.main()
