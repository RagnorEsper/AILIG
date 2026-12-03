from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy
from ailig.mutation_recovery_audit_trust_session import open_and_record_mutation_recovery_audit_trust_session
from ailig.mutation_recovery_audit_trust_session_journal import MutationRecoveryAuditTrustSessionJournal,MutationRecoveryAuditTrustSessionJournalError
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustSessionJournalTests(unittest.TestCase):
 def test_distinct_policies_converge_without_timestamps_and_rust_replays(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-session-journal-") as root:
   policies=[build_mutation_recovery_audit_trust_policy("audit.one",[]),build_mutation_recovery_audit_trust_policy("audit.two",[])];paths=[];receipts=[]
   for index,policy in enumerate(policies):
    path=Path(root)/f"policy-{index}.json";path.write_bytes(canonical_bytes(policy));paths.append(path);_,receipt,created=open_and_record_mutation_recovery_audit_trust_session(path,policy["policy_sha256"],root);self.assertTrue(created);receipts.append(receipt)
   _,replayed,created=open_and_record_mutation_recovery_audit_trust_session(paths[0],policies[0]["policy_sha256"],root);self.assertFalse(created);self.assertEqual(receipts[0],replayed);rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","record-mutation-recovery-audit-trust-session",str(paths[0]),policies[0]["policy_sha256"],root],check=True,capture_output=True);self.assertFalse(json.loads(rust.stdout)["created"]);journal=MutationRecoveryAuditTrustSessionJournal(root);expected=sorted(receipts,key=lambda receipt:receipt["receipt_sha256"]);self.assertEqual(expected,journal.recover());recovered=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","recover-mutation-recovery-audit-trust-sessions",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),recovered.stdout.strip());inventory=journal.inventory();self.assertEqual((2,None),(inventory["count"],inventory["policy_sha256"]));filtered=journal.inventory(policies[0]["policy_sha256"]);self.assertEqual((1,[receipts[0]]),(filtered["count"],filtered["entries"]));rust_inventory=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inventory-mutation-recovery-audit-trust-sessions",root,policies[0]["policy_sha256"]],check=True,capture_output=True);self.assertEqual(canonical_bytes(filtered),rust_inventory.stdout.strip())
 def test_partial_receipt_blocks_recovery_and_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-trust-session-journal-") as root:
   policy=build_mutation_recovery_audit_trust_policy("audit.local",[]);path=Path(root)/"policy.json";path.write_bytes(canonical_bytes(policy));_,receipt,_=open_and_record_mutation_recovery_audit_trust_session(path,policy["policy_sha256"],root);journal=MutationRecoveryAuditTrustSessionJournal(root);target=journal.receipts/f"{receipt['receipt_sha256']}.json";target.write_bytes(b"{")
   with self.assertRaisesRegex(MutationRecoveryAuditTrustSessionJournalError,"corrupt"):journal.recover()
   with self.assertRaisesRegex(MutationRecoveryAuditTrustSessionJournalError,"unavailable"):journal.record(receipt)
