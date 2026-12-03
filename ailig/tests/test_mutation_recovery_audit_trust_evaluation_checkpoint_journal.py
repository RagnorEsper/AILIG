from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import persist_mutation_recovery_audit_trust_evaluation_checkpoint
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_journal import MutationRecoveryAuditTrustEvaluationCheckpointJournal,MutationRecoveryAuditTrustEvaluationCheckpointJournalError
from ailig.mutation_recovery_audit_trust_evaluation_journal import evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointJournalTests(unittest.TestCase):
 def test_distinct_observed_sets_are_retained_and_replay_is_idempotent(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-checkpoint-journal-") as root:
   proof=attestation();checkpoints=[]
   for index,keys in enumerate(([PUBLIC],[])):
    policy=build_mutation_recovery_audit_trust_policy(f"audit.{index}",keys);path=Path(root)/f"policy-{index}.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),proof,root);checkpoint,created=persist_mutation_recovery_audit_trust_evaluation_checkpoint(root);self.assertTrue(created);checkpoints.append(checkpoint)
   replay,created=persist_mutation_recovery_audit_trust_evaluation_checkpoint(root);self.assertFalse(created);self.assertEqual(checkpoints[1],replay);rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","persist-bound-mutation-recovery-audit-trust-checkpoint",root],check=True,capture_output=True);self.assertFalse(json.loads(rust.stdout)["created"]);expected=sorted(checkpoints,key=lambda item:item["checkpoint_sha256"]);journal=MutationRecoveryAuditTrustEvaluationCheckpointJournal(root);self.assertEqual(expected,journal.recover());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-bound-mutation-recovery-audit-trust-checkpoints",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),recovered.stdout.strip());self.assertEqual([1,2],sorted(item["inventory"]["count"] for item in expected))
 def test_partial_checkpoint_blocks_recovery_and_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-checkpoint-journal-") as root:
   checkpoint,_=persist_mutation_recovery_audit_trust_evaluation_checkpoint(root);journal=MutationRecoveryAuditTrustEvaluationCheckpointJournal(root);target=journal.checkpoints/f"{checkpoint['checkpoint_sha256']}.json";target.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointJournalError,"unavailable"):journal.record(checkpoint)
