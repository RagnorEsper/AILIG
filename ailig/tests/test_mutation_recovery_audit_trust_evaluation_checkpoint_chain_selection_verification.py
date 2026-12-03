from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import checkpoint_mutation_recovery_audit_trust_evaluations
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain import derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt import build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_journal import MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification import verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition import build_mutation_recovery_audit_trust_evaluation_checkpoint_transition
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal import MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal
from ailig.mutation_recovery_audit_trust_evaluation_journal import evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationTests(unittest.TestCase):
 def test_found_selection_matches_only_the_supplied_chain_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-chain-selection-verification-") as root:
   proof=attestation();checkpoints=[checkpoint_mutation_recovery_audit_trust_evaluations(root)];transitions=MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal(root)
   for index,keys in enumerate(([PUBLIC],[])):
    policy=build_mutation_recovery_audit_trust_policy(f"audit.{index}",keys);path=Path(root)/f"policy-{index}.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),proof,root);checkpoints.append(checkpoint_mutation_recovery_audit_trust_evaluations(root));transitions.record(build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(checkpoints[-2],checkpoints[-1]))
   chains=[derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(root,checkpoints[0]["checkpoint_sha256"],target["checkpoint_sha256"]) for target in checkpoints[1:]];receipts=[build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain) for chain in chains];journal=MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal(root);journal.record(receipts[0]);selection=journal.select(receipts[0]["receipt_sha256"]);verification=verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection(selection,chains[0]);self.assertEqual((True,True,True),(verification["receipt_matches"],verification["verified"],verification["read_only"]));self.assertNotIn("apply",verification);selection_path=Path(root)/"selection.json";chain_path=Path(root)/"chain.json";selection_path.write_bytes(canonical_bytes(selection));chain_path.write_bytes(canonical_bytes(chains[0]));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","verify-bound-mutation-recovery-audit-trust-chain-selection",str(selection_path),str(chain_path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(verification),rust.stdout.strip())
   verification_path=Path(root)/"verification.json";verification_path.write_bytes(canonical_bytes(verification));subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification",str(verification_path)],check=True,capture_output=True)
   with self.assertRaisesRegex(ValueError,"does not match"):verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection(selection,chains[1])
   with self.assertRaisesRegex(ValueError,"is absent"):verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection(journal.select("f"*64),chains[0])
