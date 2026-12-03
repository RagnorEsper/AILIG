from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import checkpoint_mutation_recovery_audit_trust_evaluations
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition import build_mutation_recovery_audit_trust_evaluation_checkpoint_transition
from ailig.mutation_recovery_audit_trust_evaluation_journal import evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import ValidationError,canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointTransitionTests(unittest.TestCase):
 def test_strict_growth_names_exact_additions_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-transition-") as root:
   previous=checkpoint_mutation_recovery_audit_trust_evaluations(root);policy=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));evaluation,_=evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),attestation(),root);current=checkpoint_mutation_recovery_audit_trust_evaluations(root);transition=build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(previous,current);self.assertEqual([evaluation["binding_sha256"]],transition["added_binding_sha256"]);self.assertEqual((True,True,True),(transition["append_only"],transition["changed"],transition["read_only"]));self.assertNotIn("apply",transition);previous_path=Path(root)/"previous.json";current_path=Path(root)/"current.json";previous_path.write_bytes(canonical_bytes(previous));current_path.write_bytes(canonical_bytes(current));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","transition-bound-mutation-recovery-audit-trust-checkpoints",str(previous_path),str(current_path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(transition),rust.stdout.strip())
 def test_equal_or_shrinking_checkpoints_are_rejected(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-transition-") as root:
   empty=checkpoint_mutation_recovery_audit_trust_evaluations(root);policy=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),attestation(),root);full=checkpoint_mutation_recovery_audit_trust_evaluations(root)
   with self.assertRaisesRegex(ValidationError,"strict append-only growth"):build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(full,full)
   with self.assertRaisesRegex(ValidationError,"strict append-only growth"):build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(full,empty)
