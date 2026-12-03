from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_scan import scan_mutation_recovery,scan_mutation_recovery_with_retry
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"

class MutationRecoveryScanTests(unittest.TestCase):
 def test_stable_scan_exposes_inventory(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-scan-") as root:
   state=Path(root)/"mutation-states"/("1"*64);state.mkdir(parents=True);(state/"00000000000000000000.json").write_bytes(b"fingerprint-bytes")
   scan=scan_mutation_recovery(root);self.assertEqual("stable",scan["status"]);self.assertIsNotNone(scan["inventory"]);self.assertEqual(scan["before_sha256"],scan["after_sha256"])
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","scan-mutation-recovery",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(scan),rust.stdout.strip())
   session=scan_mutation_recovery_with_retry(root,max_attempts=3);rust_session=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","scan-mutation-recovery-with-retry",root,"3"],check=True,capture_output=True);self.assertEqual(canonical_bytes(session),rust_session.stdout.strip())
 def test_concurrent_change_is_explicit_and_hides_inventory(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-scan-") as root:
   def change():
    directory=Path(root)/"mutation-states";directory.mkdir();(directory/"changed-during-scan").mkdir()
   scan=scan_mutation_recovery(root,after_inventory=change);self.assertEqual("changed",scan["status"]);self.assertIsNone(scan["inventory"]);self.assertNotEqual(scan["before_sha256"],scan["after_sha256"])
 def test_bounded_retry_preserves_changed_attempt_then_stabilizes(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-retry-") as root:
   def change(number):
    if number==1:
     directory=Path(root)/"mutation-states";directory.mkdir();(directory/"first-change").mkdir()
   session=scan_mutation_recovery_with_retry(root,max_attempts=3,after_inventory=change);self.assertEqual("stable",session["result"]);self.assertEqual(["changed","stable"],[attempt["status"] for attempt in session["attempts"]]);self.assertIsNotNone(session["inventory"])
 def test_bounded_retry_exhausts_without_loop_or_inventory(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-retry-") as root:
   def change(number):
    directory=Path(root)/"mutation-states";directory.mkdir(exist_ok=True);(directory/f"change-{number}").mkdir()
   session=scan_mutation_recovery_with_retry(root,max_attempts=3,after_inventory=change);self.assertEqual("exhausted",session["result"]);self.assertEqual(3,len(session["attempts"]));self.assertIsNone(session["inventory"])
