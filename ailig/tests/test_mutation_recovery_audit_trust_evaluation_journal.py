from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_evaluation_journal import MutationRecoveryAuditTrustEvaluationJournal,MutationRecoveryAuditTrustEvaluationJournalError,evaluate_and_record_mutation_recovery_audit_trust
from ailig.mutation_recovery_audit_trust_session import MutationRecoveryAuditTrustSession
from ailig.tests.test_mutation_recovery_audit_trust_session import PUBLIC,attestation
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustEvaluationJournalTests(unittest.TestCase):
 def test_bound_evaluations_are_append_only_idempotent_and_rust_recoverable(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-evaluation-journal-") as root:
   proof=attestation();proof_path=Path(root)/"attestation.json";proof_path.write_bytes(canonical_bytes(proof));evaluations=[];paths=[];policies=[]
   for index,keys in enumerate(([PUBLIC],[])):
    policy=build_mutation_recovery_audit_trust_policy(f"audit.{index}",keys);path=Path(root)/f"policy-{index}.json";path.write_bytes(canonical_bytes(policy));evaluation,created=evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),proof,root);self.assertTrue(created);self.assertNotIn("apply",evaluation);evaluations.append(evaluation);paths.append(path);policies.append(policy)
   replay,created=evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(paths[0],policies[0]["policy_sha256"]),proof,root);self.assertFalse(created);self.assertEqual(evaluations[0],replay)
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-bound-mutation-recovery-audit-trust",str(paths[0]),policies[0]["policy_sha256"],str(proof_path),root],check=True,capture_output=True);self.assertFalse(json.loads(rust.stdout)["created"])
   journal=MutationRecoveryAuditTrustEvaluationJournal(root);expected=sorted(evaluations,key=lambda item:item["binding_sha256"]);self.assertEqual(expected,journal.recover());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-bound-mutation-recovery-audit-trust",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),recovered.stdout.strip());trusted=journal.inventory(status="trusted");self.assertEqual((1,"trusted",[evaluations[0]]),(trusted["count"],trusted["status"],trusted["entries"]));untrusted_policy=journal.inventory(policies[1]["policy_sha256"],"untrusted");self.assertEqual((1,policies[1]["policy_sha256"],[evaluations[1]]),(untrusted_policy["count"],untrusted_policy["policy_sha256"],untrusted_policy["entries"]));rust_inventory=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inventory-bound-mutation-recovery-audit-trust",root,policies[1]["policy_sha256"],"untrusted"],check=True,capture_output=True);self.assertEqual(canonical_bytes(untrusted_policy),rust_inventory.stdout.strip())
 def test_partial_evaluation_blocks_recovery_and_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-evaluation-journal-") as root:
   policy=build_mutation_recovery_audit_trust_policy("audit.local",[PUBLIC]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));journal=MutationRecoveryAuditTrustEvaluationJournal(root);evaluation,_=evaluate_and_record_mutation_recovery_audit_trust(MutationRecoveryAuditTrustSession.load(path,policy["policy_sha256"]),attestation(),root);target=journal.evaluations/f"{evaluation['binding_sha256']}.json";target.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationJournalError,"corrupt"):journal.inventory("0"*64,"trusted")
   with self.assertRaisesRegex(MutationRecoveryAuditTrustEvaluationJournalError,"unavailable"):journal.record(evaluation)
