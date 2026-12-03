from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import checkpoint_mutation_recovery_audit_trust_evaluations
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition import build_mutation_recovery_audit_trust_evaluation_checkpoint_transition
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal import MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal,MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError
from ailig.mutation_recovery_audit_trust_evaluation_journal import evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalTests(unittest.TestCase):
 def test_chain_replays_and_a_fork_from_the_same_predecessor_is_rejected(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-transition-journal-") as root:
   proof=attestation();empty=checkpoint_mutation_recovery_audit_trust_evaluations(root);checkpoints=[]
   for index,keys in enumerate(([PUBLIC],[])):
    policy=build_mutation_recovery_audit_trust_policy(f"audit.{index}",keys);path=Path(root)/f"policy-{index}.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),proof,root);checkpoints.append(checkpoint_mutation_recovery_audit_trust_evaluations(root))
   first=build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(empty,checkpoints[0]);second=build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(checkpoints[0],checkpoints[1]);fork=build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(empty,checkpoints[1]);journal=MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal(root);_,created=journal.record(first);self.assertTrue(created);_,created=journal.record(second);self.assertTrue(created);_,created=journal.record(first);self.assertFalse(created)
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError,"fork detected"):journal.record(fork)
   expected=sorted([first,second],key=lambda item:item["transition_sha256"]);self.assertEqual(expected,journal.recover());previous_path=Path(root)/"previous.json";current_path=Path(root)/"current.json";previous_path.write_bytes(canonical_bytes(empty));current_path.write_bytes(canonical_bytes(checkpoints[0]));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-bound-mutation-recovery-audit-trust-transition",str(previous_path),str(current_path),root],check=True,capture_output=True);self.assertFalse(json.loads(rust.stdout)["created"]);recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-bound-mutation-recovery-audit-trust-transitions",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),recovered.stdout.strip())
 def test_missing_predecessor_claim_blocks_recovery(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-transition-journal-") as root:
   empty=checkpoint_mutation_recovery_audit_trust_evaluations(root);policy=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),attestation(),root);current=checkpoint_mutation_recovery_audit_trust_evaluations(root);transition=build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(empty,current);journal=MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal(root);journal.record(transition);claim=journal.predecessors/f"{empty['checkpoint_sha256']}.json";claim.unlink()
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournalError,"diverge"):journal.recover()
