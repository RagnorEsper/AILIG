from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint import checkpoint_mutation_recovery_audit_trust_evaluations
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain import derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt import build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_journal import MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal,MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition import build_mutation_recovery_audit_trust_evaluation_checkpoint_transition
from ailig.mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal import MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal
from ailig.mutation_recovery_audit_trust_evaluation_journal import evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalTests(unittest.TestCase):
 def test_distinct_chain_receipts_coexist_and_replay_is_idempotent(self):
  with tempfile.TemporaryDirectory(prefix="ailig-chain-receipt-journal-") as root:
   proof=attestation();checkpoints=[checkpoint_mutation_recovery_audit_trust_evaluations(root)];transitions=MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal(root)
   for index,keys in enumerate(([PUBLIC],[])):
    policy=build_mutation_recovery_audit_trust_policy(f"audit.{index}",keys);path=Path(root)/f"policy-{index}.json";path.write_bytes(canonical_bytes(policy));evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),proof,root);checkpoints.append(checkpoint_mutation_recovery_audit_trust_evaluations(root));transitions.record(build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(checkpoints[-2],checkpoints[-1]))
   chains=[derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(root,checkpoints[0]["checkpoint_sha256"],target["checkpoint_sha256"]) for target in checkpoints[1:]];receipts=[build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain) for chain in chains];journal=MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal(root)
   for receipt in receipts:self.assertTrue(journal.record(receipt)[1])
   self.assertFalse(journal.record(receipts[0])[1]);chain_path=Path(root)/"chain.json";chain_path.write_bytes(canonical_bytes(chains[1]));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-bound-mutation-recovery-audit-trust-chain-receipt",str(chain_path),root],check=True,capture_output=True);self.assertFalse(json.loads(rust.stdout)["created"]);expected=sorted(receipts,key=lambda item:item["receipt_sha256"]);self.assertEqual(expected,journal.recover());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-bound-mutation-recovery-audit-trust-chain-receipts",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),recovered.stdout.strip());genesis=checkpoints[0]["checkpoint_sha256"];inventory=journal.inventory(genesis);self.assertEqual((2,genesis,None),(inventory["count"],inventory["genesis_checkpoint_sha256"],inventory["target_checkpoint_sha256"]));filtered=journal.inventory(genesis,checkpoints[2]["checkpoint_sha256"]);self.assertEqual((1,[receipts[1]]),(filtered["count"],filtered["entries"]));rust_inventory=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inventory-bound-mutation-recovery-audit-trust-chain-receipts",root,genesis,checkpoints[2]["checkpoint_sha256"]],check=True,capture_output=True);self.assertEqual(canonical_bytes(filtered),rust_inventory.stdout.strip());selected=journal.select(receipts[0]["receipt_sha256"]);self.assertEqual((True,receipts[0]),(selected["found"],selected["receipt"]));missing=journal.select("f"*64);self.assertEqual((False,None),(missing["found"],missing["receipt"]));rust_selection=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","select-bound-mutation-recovery-audit-trust-chain-receipt",root,receipts[0]["receipt_sha256"]],check=True,capture_output=True);self.assertEqual(canonical_bytes(selected),rust_selection.stdout.strip())
 def test_partial_receipt_blocks_recovery_and_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-chain-receipt-journal-") as root:
   journal=MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal(root);receipt={"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt/0.1"}
   target=journal.receipts/("0"*64+".json");target.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError,"corrupt"):journal.inventory("f"*64)
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournalError,"corrupt"):journal.select("f"*64)
