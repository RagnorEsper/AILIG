from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import checkpoint_mutation_recovery_audit_trust_evaluations
from ailig.mutation_recovery_audit_trust_evaluation_journal import MutationRecoveryAuditTrustEvaluationJournalError,evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointTests(unittest.TestCase):
 def test_checkpoint_proves_the_complete_unfiltered_journal_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-checkpoint-") as root:
   proof=attestation();first=build_mutation_recovery_audit_trust_policy("audit.one",[PUBLIC]);path=Path(root)/"one.json";path.write_bytes(canonical_bytes(first));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,first["policy_sha256"]),proof,root);before=checkpoint_mutation_recovery_audit_trust_evaluations(root);self.assertEqual((1,None,None,True,True),(before["inventory"]["count"],before["inventory"]["policy_sha256"],before["inventory"]["status"],before["verified"],before["read_only"]));self.assertNotIn("apply",before)
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","checkpoint-bound-mutation-recovery-audit-trust",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(before),rust.stdout.strip());second=build_mutation_recovery_audit_trust_policy("audit.two",[]);second_path=Path(root)/"two.json";second_path.write_bytes(canonical_bytes(second));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(second_path,second["policy_sha256"]),proof,root);after=checkpoint_mutation_recovery_audit_trust_evaluations(root);self.assertEqual(2,after["inventory"]["count"]);self.assertNotEqual(before["checkpoint_sha256"],after["checkpoint_sha256"])
 def test_corrupt_journal_cannot_produce_a_checkpoint(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-checkpoint-") as root:
   policy=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));evaluation,_=evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),attestation(),root);target=Path(root)/"mutation-recovery-audit-trust-evaluations"/f"{evaluation['binding_sha256']}.json";target.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationJournalError,"corrupt"):checkpoint_mutation_recovery_audit_trust_evaluations(root)
