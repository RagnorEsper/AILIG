from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from copy import deepcopy
from ailig.structured_runtime_artifact_0_3 import build_structured_runtime_artifact_0_3,execute_structured_runtime_artifact_0_3,validate_structured_runtime_artifact_0_3
from ailig.structured_project_0_3 import build_structured_project_0_3
from ailig.tests import test_structured_project_0_3 as project_tests
ROOT=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")

class StructuredRuntimeArtifact03Tests(unittest.TestCase):
 def setUp(self):
  self.manifest=project_tests.StructuredProject03Tests().fixture();self.artifact=build_structured_runtime_artifact_0_3(build_structured_project_0_3(self.manifest,__import__('ailig.tests.test_g_structured_parser_0_3',fromlist=['SOURCE']).SOURCE))
 def test_artifact_has_no_source_or_store(self):
  text=json.dumps(self.artifact);self.assertNotIn("profile pure",text);self.assertNotIn('"store"',text);self.assertNotIn('"tests"',text)
 def test_executes_without_project_tree(self):
  arguments=self.manifest["tests"][1]["arguments"];outcome=execute_structured_runtime_artifact_0_3(json.loads(json.dumps(self.artifact)),arguments);self.assertEqual(42,outcome["receipt"]["result"]["value"])
 def test_tampering_fails_closed(self):
  for mutate in (lambda v:v["linked"].update({"linked_sha256":"0"*64}),lambda v:v["source_map"]["entries"][0].update({"line":99}),lambda v:v["limits"].update({"max_operations":1}),lambda v:v.update({"artifact_sha256":"0"*64})):
   changed=deepcopy(self.artifact);mutate(changed)
   with self.assertRaises(Exception):validate_structured_runtime_artifact_0_3(changed)
 def test_python_and_rust_artifact_and_execution_are_identical(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  source=__import__('ailig.tests.test_g_structured_parser_0_3',fromlist=['SOURCE']).SOURCE;build=build_structured_project_0_3(self.manifest,source);arguments=self.manifest["tests"][1]["arguments"]
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);build_path=root/"build.json";artifact_path=root/"program.json";build_path.write_text(json.dumps(build),encoding="utf-8");artifact_path.write_text(json.dumps(self.artifact),encoding="utf-8")
   built=subprocess.run([str(AILIG_BINARY),"build-structured-runtime-artifact-0.3",str(build_path)],capture_output=True,text=True,encoding="utf-8");executed=subprocess.run([str(AILIG_BINARY),"execute-structured-runtime-artifact-0.3",str(artifact_path),json.dumps(arguments)],capture_output=True,text=True,encoding="utf-8")
   self.assertEqual(0,built.returncode,built.stderr);self.assertEqual(self.artifact,json.loads(built.stdout));self.assertEqual(0,executed.returncode,executed.stderr);self.assertEqual(execute_structured_runtime_artifact_0_3(self.artifact,arguments),json.loads(executed.stdout))

 def test_public_exec_runs_isolated_artifact_and_rejects_tampering(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);path=root/"program.json"
   for case in self.manifest["tests"]:
    with self.subTest(case=case["name"]):
     path.write_text(json.dumps(self.artifact),encoding="utf-8")
     result=subprocess.run([str(AILIG_BINARY),"exec",str(path),json.dumps(case["arguments"])],cwd=root,capture_output=True,text=True,encoding="utf-8")
     self.assertEqual(0,result.returncode,result.stderr);summary=json.loads(result.stdout)
     self.assertEqual(case["expected"]["status"],summary["status"]);self.assertEqual(self.artifact["artifact_sha256"],summary["artifact_sha256"]);self.assertNotIn("build_sha256",summary)
     if summary["status"]=="succeeded":self.assertEqual(case["expected"]["value"],summary["value"])
     else:self.assertEqual(case["expected"]["failure_code"],summary["failure"]["code"])
   changed=deepcopy(self.artifact);changed["limits"]["max_operations"]=0;path.write_text(json.dumps(changed),encoding="utf-8")
   result=subprocess.run([str(AILIG_BINARY),"exec",str(path),json.dumps(self.manifest["tests"][1]["arguments"])],cwd=root,capture_output=True,text=True,encoding="utf-8")
   self.assertNotEqual(0,result.returncode,result.stdout)

if __name__=="__main__":unittest.main()
