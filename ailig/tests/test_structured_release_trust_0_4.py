from __future__ import annotations
import hashlib,json,os,subprocess,unittest
from pathlib import Path
from ailig.ed25519 import BASE,L,_multiply
from ailig.structured_dependency_solver_0_4 import build_structured_package_release_0_4
from ailig.structured_release_trust_0_4 import build_structured_release_attestation_0_4,build_structured_release_trust_policy_0_4,build_structured_release_trust_transition_0_4,build_trusted_structured_release_registry_0_4,evaluate_structured_release_trust_0_4,structured_release_trust_transition_statement_0_4
from ailig.validator import canonical_bytes
ROOT_DIR=Path(__file__).resolve().parents[1];AILIG_BINARY=ROOT_DIR/"validator-rs"/"target"/"debug"/("ailig.exe" if os.name=="nt" else "ailig")
def encode(point):
 x,y=point;return (y|((x&1)<<255)).to_bytes(32,"little")
def sign(seed,message):
 digest=hashlib.sha512(seed).digest();scalar=int.from_bytes(digest[:32],"little");scalar&=(1<<254)-8;scalar|=1<<254;public=encode(_multiply(BASE,scalar));nonce=int.from_bytes(hashlib.sha512(digest[32:]+message).digest(),"little")%L;encoded_r=encode(_multiply(BASE,nonce));challenge=int.from_bytes(hashlib.sha512(encoded_r+public+message).digest(),"little")%L;signature=encoded_r+((nonce+challenge*scalar)%L).to_bytes(32,"little");return public.hex(),signature.hex()
class StructuredReleaseTrust04Tests(unittest.TestCase):
 def fixture(self):
  release=build_structured_package_release_0_4("demo.math","1.0.0","a"*64,[]);message=canonical_bytes(release);pairs=sorted([sign(b"1"*32,message),sign(b"2"*32,message)]);policy=build_structured_release_trust_policy_0_4("official",[v[0] for v in pairs],2);attestation=build_structured_release_attestation_0_4(release,[{"public_key":key,"signature":signature} for key,signature in pairs]);return policy,attestation
 def test_threshold_accepts_only_valid_trusted_signatures(self):
  policy,attestation=self.fixture();evaluation=evaluate_structured_release_trust_0_4(attestation,policy);self.assertTrue(evaluation["accepted"]);self.assertEqual(2,len(evaluation["valid_trusted_keys"]));damaged=json.loads(json.dumps(attestation));damaged["signatures"][0]["signature"]="0"*128;damaged=build_structured_release_attestation_0_4(damaged["release"],damaged["signatures"]);rejected=evaluate_structured_release_trust_0_4(damaged,policy);self.assertFalse(rejected["accepted"]);self.assertEqual(1,len(rejected["valid_trusted_keys"]))
 def test_python_rust_evaluation_parity(self):
  if not AILIG_BINARY.exists():self.skipTest("AILIG binary is not built")
  policy,attestation=self.fixture();expected=evaluate_structured_release_trust_0_4(attestation,policy);process=subprocess.run([str(AILIG_BINARY),"evaluate-structured-release-trust-0.4",json.dumps(attestation),json.dumps(policy)],capture_output=True,text=True,encoding="utf-8");registry=subprocess.run([str(AILIG_BINARY),"build-trusted-structured-release-registry-0.4",json.dumps([attestation]),json.dumps(policy)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(expected,json.loads(process.stdout));self.assertEqual(0,registry.returncode,registry.stderr);self.assertEqual(build_trusted_structured_release_registry_0_4([attestation],policy),json.loads(registry.stdout))
 def test_policy_rejects_duplicate_keys_and_impossible_threshold(self):
  key,_=sign(b"3"*32,b"x")
  with self.assertRaisesRegex(ValueError,"unique"):build_structured_release_trust_policy_0_4("bad",[key,key],1)
  with self.assertRaisesRegex(ValueError,"threshold"):build_structured_release_trust_policy_0_4("bad",[key],2)
 def test_registry_exposes_only_threshold_accepted_releases(self):
  policy,attestation=self.fixture();registry=build_trusted_structured_release_registry_0_4([attestation],policy);self.assertEqual([attestation["release"]],registry["releases"]);damaged=json.loads(json.dumps(attestation));damaged["signatures"][0]["signature"]="0"*128;damaged=build_structured_release_attestation_0_4(damaged["release"],damaged["signatures"])
  with self.assertRaisesRegex(ValueError,"untrusted"):build_trusted_structured_release_registry_0_4([damaged],policy)
 def test_key_rotation_and_revocation_require_old_quorum_with_rust_parity(self):
  keys=[sign(bytes([index])*32,b"key")[0] for index in (4,5,6)];previous=build_structured_release_trust_policy_0_4("official",sorted(keys[:2]),2);next_policy=build_structured_release_trust_policy_0_4("official",sorted(keys[1:]),1);revoked=[keys[0]];statement=structured_release_trust_transition_statement_0_4(previous,next_policy,revoked);signatures=sorted([{"public_key":sign(bytes([index])*32,b"key")[0],"signature":sign(bytes([index])*32,canonical_bytes(statement))[1]} for index in (4,5)],key=lambda item:item["public_key"]);transition=build_structured_release_trust_transition_0_4(previous,next_policy,revoked,signatures);self.assertTrue(transition["authorized"])
  with self.assertRaisesRegex(ValueError,"quorum"):build_structured_release_trust_transition_0_4(previous,next_policy,revoked,signatures[:1])
  with self.assertRaisesRegex(ValueError,"remains trusted"):structured_release_trust_transition_statement_0_4(previous,build_structured_release_trust_policy_0_4("official",sorted(keys),1),revoked)
  if AILIG_BINARY.exists():
   process=subprocess.run([str(AILIG_BINARY),"build-structured-release-trust-transition-0.4",json.dumps(previous),json.dumps(next_policy),json.dumps(revoked),json.dumps(signatures)],capture_output=True,text=True,encoding="utf-8");self.assertEqual(0,process.returncode,process.stderr);self.assertEqual(transition,json.loads(process.stdout))
if __name__=="__main__":unittest.main()
