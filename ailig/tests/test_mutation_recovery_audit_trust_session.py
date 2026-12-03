from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession,MutationRecoveryAuditTrustSessionError
from ailig.mutation_recovery_simulation_attestation import build_mutation_recovery_simulation_attestation
from ailig.mutation_recovery_simulation_audit import audit_mutation_recovery_simulation_receipts
from ailig.tests.test_mutation_recovery_simulation_attestation import sign
from ailig.validator import canonical_bytes,canonical_hash,validate_mutation_recovery_audit_trust_session_evaluation,ValidationError

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml";PUBLIC="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
def attestation():
 audit=audit_mutation_recovery_simulation_receipts("0"*64,[]);signed={"schema":"ailig.mutation-recovery-simulation-attestation/0.1","audit":audit,"algorithm":"ed25519","public_key":PUBLIC,"read_only":True};_,signature=sign(canonical_bytes(signed));return build_mutation_recovery_simulation_attestation(audit,PUBLIC,signature.hex())
class MutationRecoveryAuditTrustSessionTests(unittest.TestCase):
 def test_loaded_policy_is_hash_pinned_and_immutable_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-session-") as root:
   policy=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));proof=attestation();session=MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]);expected=session.evaluate(proof);receipt=session.receipt();bound=session.evaluate_bound(proof);self.assertNotIn("path",receipt);self.assertEqual((65536,False,True),(receipt["max_policy_bytes"],receipt["symlink_allowed"],receipt["immutable_snapshot"]));self.assertEqual(receipt,bound["session_receipt"]);self.assertEqual(expected,bound["evaluation"]);self.assertTrue(bound["read_only"]);self.assertNotIn("apply",bound);path.write_bytes(canonical_bytes(build_mutation_recovery_audit_trust_policy("audit.local",[])));self.assertEqual("trusted",session.evaluate(proof)["status"])
   with self.assertRaisesRegex(MutationRecoveryAuditTrustSessionError,"identity mismatch"):MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"])
   path.write_bytes(canonical_bytes(policy));proof_path=Path(root)/"attestation.json";proof_path.write_bytes(canonical_bytes(proof));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","load-evaluate-mutation-recovery-audit-trust",str(path),policy["policy_sha256"],str(proof_path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),rust.stdout.strip());rust_bound=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","load-evaluate-bound-mutation-recovery-audit-trust",str(path),policy["policy_sha256"],str(proof_path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(bound),rust_bound.stdout.strip());opened=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","open-mutation-recovery-audit-trust-session",str(path),policy["policy_sha256"]],check=True,capture_output=True);self.assertEqual(canonical_bytes(receipt),opened.stdout.strip())
 def test_bound_evaluation_rejects_a_receipt_from_another_policy(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-session-") as root:
   trusted=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);other=build_mutation_recovery_audit_trust_policy("other.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(trusted));bound=MutationRecoveryAuditTrustSession.load(path,trusted["policy_sha256"]).evaluate_bound(attestation());other_path=Path(root)/"other.json";other_path.write_bytes(canonical_bytes(other));bound["session_receipt"]=MutationRecoveryAuditTrustSession.load(other_path,other["policy_sha256"]).receipt();unsigned={key:value for key,value in bound.items() if key!="binding_sha256"};bound["binding_sha256"]=canonical_hash(unsigned)
   with self.assertRaisesRegex(ValidationError,"policy binding mismatch"):validate_mutation_recovery_audit_trust_session_evaluation(bound)
 def test_symlink_and_oversized_policy_are_rejected(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-session-") as root:
   policy=build_mutation_recovery_audit_trust_policy("audit.local",[]);target=Path(root)/"policy.json";target.write_bytes(canonical_bytes(policy));link=Path(root)/"link.json"
   try:link.symlink_to(target)
   except OSError:self.skipTest("symlink creation unavailable")
   with self.assertRaisesRegex(MutationRecoveryAuditTrustSessionError,"non-symlink"):MutationRecoveryAuditTrustSession.load(link,policy["policy_sha256"])
   target.write_bytes(b" "*65537)
   with self.assertRaisesRegex(MutationRecoveryAuditTrustSessionError,"too large"):MutationRecoveryAuditTrustSession.load(target,policy["policy_sha256"])
