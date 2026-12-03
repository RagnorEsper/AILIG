from __future__ import annotations
import copy,hashlib,json,os,subprocess,tempfile,unittest
from ailig.validator import canonical_hash
from pathlib import Path
from ailig.structured_project_0_3 import build_structured_project_0_3,build_structured_project_manifest_0_3,run_structured_project_tests_0_3,validate_structured_project_build_0_3
from ailig.tests.test_g_structured_parser_0_3 import SOURCE
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
ROOT=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")

class StructuredProject03Tests(unittest.TestCase):
 def fixture(self):
  interface,_,_=compile_g_structured_0_3(SOURCE);ids={v["type"].get("name"):v["type_sha256"] for v in interface["types"] if v["type"].get("kind")=="primitive"};args=lambda flag,value:[{"type_sha256":ids["bool"],"value":flag},{"type_sha256":ids["u64"],"value":value}];tests=[{"name":"bypass","arguments":args(False,2**64-1),"expected":{"status":"succeeded","value":2**64-1}},{"name":"double","arguments":args(True,21),"expected":{"status":"succeeded","value":42}},{"name":"overflow","arguments":args(True,2**64-1),"expected":{"status":"failed","failure_code":"arithmetic_overflow"}}];manifest=build_structured_project_manifest_0_3("structured-demo","src/main.ailig",hashlib.sha256(SOURCE.encode()).hexdigest(),"choose",build_structured_linked_execution_limits_0_3(8,100,100,64,256),tests);return manifest
 def test_hermetic_build_and_declarative_tests(self):
  manifest=self.fixture();build=build_structured_project_0_3(manifest,SOURCE);validate_structured_project_build_0_3(build,manifest,SOURCE);report=run_structured_project_tests_0_3(build,manifest);self.assertTrue(report["passed"]);self.assertEqual(["bypass","double","overflow"],[v["name"] for v in report["results"]])
 def test_source_substitution_is_rejected(self):
  with self.assertRaisesRegex(ValueError,"identity mismatch"):build_structured_project_0_3(self.fixture(),SOURCE+"\n")
 def test_python_and_rust_project_builds_and_reports_are_identical(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  manifest=self.fixture();build=build_structured_project_0_3(manifest,SOURCE);report=run_structured_project_tests_0_3(build,manifest)
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);manifest_path=root/"project.json";source_path=root/"main.ailig";build_path=root/"build.json";manifest_path.write_text(json.dumps(manifest),encoding="utf-8");source_path.write_bytes(SOURCE.encode());build_path.write_text(json.dumps(build),encoding="utf-8")
   rust_build=subprocess.run([str(AILIG_BINARY),"build-structured-project-0.3",str(manifest_path),str(source_path)],capture_output=True,text=True,encoding="utf-8");rust_report=subprocess.run([str(AILIG_BINARY),"test-structured-project-0.3",str(build_path),str(manifest_path)],capture_output=True,text=True,encoding="utf-8")
   self.assertEqual(0,rust_build.returncode,rust_build.stderr);self.assertEqual(build,json.loads(rust_build.stdout));self.assertEqual(0,rust_report.returncode,rust_report.stderr);self.assertEqual(report,json.loads(rust_report.stdout))

 def test_test_report_rejects_substituted_builds_in_both_runtimes(self):
  manifest=self.fixture();original=build_structured_project_0_3(manifest,SOURCE)
  cases=[]
  for field,value in (("build_sha256","0"*64),("read_only",False),("extra",True),("limits",build_structured_linked_execution_limits_0_3(8,0,100,64,256)),("source_sha256","0"*64),("interface",{}),("bodies",[])):
   build=copy.deepcopy(original);build[field]=value
   if field not in ("build_sha256","read_only","extra"):
    unsigned={key:value for key,value in build.items() if key!="build_sha256"};build["build_sha256"]=canonical_hash(unsigned)
   cases.append((field,build))
  for label,build in cases:
   with self.subTest(field=label):
    with self.assertRaises(ValueError):run_structured_project_tests_0_3(build,manifest)
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);mp=root/"manifest.json";bp=root/"build.json";mp.write_text(json.dumps(manifest),encoding="utf-8")
   for label,build in cases:
    with self.subTest(rust_field=label):
     bp.write_text(json.dumps(build),encoding="utf-8")
     result=subprocess.run([str(AILIG_BINARY),"test-structured-project-0.3",str(bp),str(mp)],capture_output=True,text=True,encoding="utf-8")
     self.assertNotEqual(0,result.returncode,result.stdout);self.assertNotIn('"passed":true',result.stdout)

if __name__=="__main__":unittest.main()
