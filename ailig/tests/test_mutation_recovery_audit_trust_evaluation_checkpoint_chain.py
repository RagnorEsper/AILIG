from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import checkpoint_mutation_recovery_audit_trust_evaluations
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain import MutationRecoveryAuditTrustEvaluationCheckpointChainError,derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition import build_mutation_recovery_audit_trust_evaluation_checkpoint_transition
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal import MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal
from ailig.mutation_recovery_audit_trust_evaluation_journal import evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointChainTests(unittest.TestCase):
 def test_explicit_genesis_to_target_chain_has_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-chain-") as root:
   proof=attestation();checkpoints=[checkpoint_mutation_recovery_audit_trust_evaluations(root)];journal=MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal(root)
   for index,keys in enumerate(([PUBLIC],[])):
    policy=build_mutation_recovery_audit_trust_policy(f"audit.{index}",keys);path=Path(root)/f"policy-{index}.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),proof,root);checkpoints.append(checkpoint_mutation_recovery_audit_trust_evaluations(root));journal.record(build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(checkpoints[-2],checkpoints[-1]))
   genesis=checkpoints[0]["checkpoint_sha256"];target=checkpoints[2]["checkpoint_sha256"];chain=derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(root,genesis,target);self.assertEqual((2,[item["checkpoint_sha256"] for item in checkpoints]),(chain["length"],chain["checkpoint_path"]));self.assertEqual((True,True),(chain["reachable"],chain["read_only"]));self.assertNotIn("apply",chain);rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","derive-bound-mutation-recovery-audit-trust-chain",root,genesis,target],check=True,capture_output=True);self.assertEqual(canonical_bytes(chain),rust.stdout.strip())
 def test_unreachable_or_reverse_target_is_rejected(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-chain-") as root:
   genesis="0"*64;target="1"*64
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointChainError,"unreachable"):derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(root,genesis,target)
