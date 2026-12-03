from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_decision import decide_mutation_recovery
from ailig.mutation_recovery_scan import persist_mutation_recovery_scan_session
from ailig.mutation_recovery_scan_journal import MutationRecoveryScanJournal
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryDecisionTests(unittest.TestCase):
 def compare_rust(self,root,selection,expected):
  path=Path(root)/"selection.json";path.write_bytes(canonical_bytes(selection));result=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","decide-mutation-recovery",str(path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(expected),result.stdout.strip())
 def test_exact_stable_selection_is_ready_with_rust_parity(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-decision-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);selection=MutationRecoveryScanJournal(root).select(record["context_sha256"],record["storage_epoch_sha256"]);decision=decide_mutation_recovery(selection)
   self.assertEqual(("ready","stable_inventory"),(decision["status"],decision["reason"]));self.assertEqual(record["session"]["inventory"],decision["inventory"]);self.compare_rust(root,selection,decision)
 def test_missing_epoch_is_explicitly_blocked(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-decision-") as root:
   record=persist_mutation_recovery_scan_session(root,max_attempts=1);selection=MutationRecoveryScanJournal(root).select(record["context_sha256"],"0"*64);decision=decide_mutation_recovery(selection)
   self.assertEqual(("blocked","no_matching_record",None),(decision["status"],decision["reason"],decision["inventory"]));self.compare_rust(root,selection,decision)
