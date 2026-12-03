from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.structured_package_store_0_3 import StructuredPackageStore03,StructuredStoreError,build_structured_package_lock_0_3,resolve_structured_package_lock_0_3
from ailig.tests import test_structured_runtime_artifact_0_3 as runtime_tests
ROOT=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")

class StructuredPackageStore03Tests(unittest.TestCase):
 def artifact(self):
  case=runtime_tests.StructuredRuntimeArtifact03Tests();case.setUp();return case.artifact,case.manifest
 def test_publish_lock_and_offline_resolution(self):
  artifact,manifest=self.artifact()
  with tempfile.TemporaryDirectory() as directory:
   store=StructuredPackageStore03(directory);identity=store.publish(artifact);self.assertEqual(identity,store.publish(artifact));lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":identity}]);resolved=resolve_structured_package_lock_0_3(lock,store);self.assertEqual(artifact,resolved["demo.math"])
 def test_missing_and_corrupt_objects_fail_closed(self):
  artifact,manifest=self.artifact()
  with tempfile.TemporaryDirectory() as directory:
   store=StructuredPackageStore03(directory);identity=store.publish(artifact);lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":identity}]);(Path(directory)/"objects"/f"{identity}.json").write_text("{}",encoding="utf-8")
   with self.assertRaises(StructuredStoreError):resolve_structured_package_lock_0_3(lock,store)
   missing=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"missing","artifact_sha256":"0"*64}])
   with self.assertRaises(StructuredStoreError):resolve_structured_package_lock_0_3(missing,store)
 def test_python_and_rust_share_store_layout_and_lock_resolution(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  artifact,manifest=self.artifact()
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);artifact_path=root/"artifact.json";lock_path=root/"lock.json";artifact_path.write_text(json.dumps(artifact),encoding="utf-8");identity=StructuredPackageStore03(root/"store").publish(artifact);lock=build_structured_package_lock_0_3(manifest["manifest_sha256"],[{"name":"demo.math","artifact_sha256":identity}]);lock_path.write_text(json.dumps(lock),encoding="utf-8")
   resolved=subprocess.run([str(AILIG_BINARY),"structured-store-resolve-0.3",str(root/"store"),str(lock_path)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,resolved.returncode,resolved.stderr);self.assertEqual({"demo.math":artifact},json.loads(resolved.stdout))
   second=root/"rust-store";published=subprocess.run([str(AILIG_BINARY),"structured-store-publish-0.3",str(second),str(artifact_path)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,published.returncode,published.stderr);self.assertEqual(identity,json.loads(published.stdout)["artifact_sha256"]);self.assertEqual(artifact,StructuredPackageStore03(second).load(identity))

if __name__=="__main__":unittest.main()
