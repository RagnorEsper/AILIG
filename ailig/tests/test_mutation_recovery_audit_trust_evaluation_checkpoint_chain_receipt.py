from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import checkpoint_mutation_recovery_audit_trust_evaluations
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain import derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt import MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptError,build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition import build_mutation_recovery_audit_trust_evaluation_checkpoint_transition
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal import MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal
from ailig.mutation_recovery_audit_trust_evaluation_journal import evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes,canonical_hash

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptTests(unittest.TestCase):
 def test_compact_receipt_is_bound_to_the_complete_chain_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-chain-receipt-") as root:
   previous=checkpoint_mutation_recovery_audit_trust_evaluations(root);policy=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),attestation(),root);current=checkpoint_mutation_recovery_audit_trust_evaluations(root);MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal(root).record(build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(previous,current));chain=derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(root,previous["checkpoint_sha256"],current["checkpoint_sha256"]);receipt=build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain);self.assertEqual((chain["chain_sha256"],current["checkpoint_sha256"],1),(receipt["chain_sha256"],receipt["terminal_checkpoint_sha256"],receipt["length"]));self.assertNotIn("transitions",receipt);self.assertNotIn("apply",receipt);chain_path=Path(root)/"chain.json";chain_path.write_bytes(canonical_bytes(chain));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","receipt-bound-mutation-recovery-audit-trust-chain",str(chain_path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(receipt),rust.stdout.strip());verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(receipt,chain)
   forged=dict(receipt);forged["chain_sha256"]="f"*64;unsigned={key:value for key,value in forged.items() if key!="receipt_sha256"};forged["receipt_sha256"]=canonical_hash(unsigned)
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptError,"does not match"):verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(forged,chain)
