from __future__ import annotations
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.structured_dependency_solver_0_4 import build_structured_package_release_0_4
from ailig.structured_package_store_0_3 import StructuredPackageStore03
from ailig.structured_release_trust_0_4 import build_structured_release_attestation_0_4,build_structured_release_trust_policy_0_4,build_trusted_structured_release_registry_0_4
from ailig.structured_resolved_project_0_4 import build_trusted_resolved_structured_project_0_4
from ailig.tests.test_structured_multi_project_0_3 import StructuredMultiProject03Tests
from ailig.tests.test_structured_release_trust_0_4 import sign
from ailig.trusted_release_registry_store_0_4 import TrustedReleaseRegistryStore04,TrustedRegistryStoreError
from ailig.validator import canonical_bytes
ROOT_DIR=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT_DIR/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")
def attested(release,seed=b"r"*32):
 key,signature=sign(seed,canonical_bytes(release));return key,build_structured_release_attestation_0_4(release,[{"public_key":key,"signature":signature}])
class TrustedReleaseRegistryStore04Tests(unittest.TestCase):
 def registries(self):
  first_release=build_structured_package_release_0_4("demo.math","1.0.0","a"*64,[]);key,first=attested(first_release);second_release=build_structured_package_release_0_4("demo.math","1.1.0","b"*64,[]);_,second=attested(second_release);policy=build_structured_release_trust_policy_0_4("official",[key],1);return policy,build_trusted_structured_release_registry_0_4([first],policy),build_trusted_structured_release_registry_0_4([first,second],policy)
 def test_atomic_generations_current_and_rollback(self):
  policy,first,second=self.registries()
  with tempfile.TemporaryDirectory() as directory:
   store=TrustedReleaseRegistryStore04(directory);self.assertEqual(first["registry_sha256"],store.publish(first,policy));store.publish(second,policy);self.assertEqual(second,store.current(policy));self.assertEqual(first,store.rollback(first["registry_sha256"],policy));self.assertEqual(first,store.current(policy))
 def test_corruption_fails_closed(self):
  policy,first,_=self.registries()
  with tempfile.TemporaryDirectory() as directory:
   store=TrustedReleaseRegistryStore04(directory);identity=store.publish(first,policy);(Path(directory)/"generations"/f"{identity}.json").write_text("{}",encoding="utf-8")
   with self.assertRaisesRegex(TrustedRegistryStoreError,"validation failed"):store.current(policy)
 def test_python_rust_share_registry_layout(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  policy,first,second=self.registries()
  with tempfile.TemporaryDirectory() as directory:
   published=subprocess.run([str(AILIG_BINARY),"trusted-release-registry-publish-0.4",directory,json.dumps(first),json.dumps(policy)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,published.returncode,published.stderr);self.assertEqual(first,TrustedReleaseRegistryStore04(directory).current(policy));TrustedReleaseRegistryStore04(directory).publish(second,policy);current=subprocess.run([str(AILIG_BINARY),"trusted-release-registry-current-0.4",directory,json.dumps(policy)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,current.returncode,current.stderr);self.assertEqual(second,json.loads(current.stdout))
 def test_trusted_registry_is_mandatory_build_input_with_rust_parity(self):
  from ailig.tests.test_g_structured_linker_0_3 import ROOT_MULTIPLE
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);manifest,_,resolved=StructuredMultiProject03Tests().fixture();store=StructuredPackageStore03(root/"packages");[store.publish(value) for value in resolved.values()];attestations=[];key=None
   for index,(name,artifact) in enumerate(sorted(resolved.items())):
    release=build_structured_package_release_0_4(name,"1.0.0",artifact["artifact_sha256"],[]);key,attestation=attested(release,b"z"*32);attestations.append(attestation)
   policy=build_structured_release_trust_policy_0_4("official",[key],1);registry=build_trusted_structured_release_registry_0_4(attestations,policy);requirements=[{"name":name,"constraint":"=1.0.0"} for name in sorted(resolved)];expected=build_trusted_resolved_structured_project_0_4(manifest,ROOT_MULTIPLE,requirements,registry,policy,store);self.assertEqual(registry["registry_sha256"],expected["registry_sha256"])
   if AILIG_BINARY.exists():
    manifest_path=root/"manifest.json";source_path=root/"main.ailig";manifest_path.write_text(json.dumps(manifest),encoding="utf-8");source_path.write_bytes(ROOT_MULTIPLE.encode());process=subprocess.run([str(AILIG_BINARY),"build-trusted-resolved-structured-project-0.4",str(manifest_path),str(source_path),json.dumps(requirements),json.dumps(registry),json.dumps(policy),str(root/"packages")],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(expected,json.loads(process.stdout))
if __name__=="__main__":unittest.main()
