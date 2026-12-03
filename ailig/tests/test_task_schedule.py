from __future__ import annotations
import subprocess,unittest
from pathlib import Path
from ailig.task_schedule import build_task_schedule
from ailig.validator import ValidationError,canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class TaskScheduleTests(unittest.TestCase):
 def test_schedule_is_portable_non_effectful_and_has_rust_parity(self):
  schedule=build_task_schedule(observed_epoch_sha256="e"*64,eligible_after_ms=1000,deadline_ms=61000,priority_class="normal",criticality="cognitive",cancellation_policy="terminate-after-grace",cancellation_grace_ms=5000)
  self.assertEqual((False,False,True),(schedule["authorize"],schedule["enqueue"],schedule["read_only"]))
  self.assertNotIn("timestamp",schedule);self.assertNotIn("pid",schedule)
  rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-task-schedule","e"*64,"1000","61000","normal","cognitive","terminate-after-grace","5000"],check=True,capture_output=True)
  self.assertEqual(canonical_bytes(schedule),rust.stdout.strip())
 def test_deadline_and_cancellation_fail_closed(self):
  with self.assertRaisesRegex(ValidationError,"must follow eligibility"):build_task_schedule(observed_epoch_sha256="e"*64,eligible_after_ms=1000,deadline_ms=1000,priority_class="normal",criticality="cognitive",cancellation_policy="cooperative",cancellation_grace_ms=0)
  with self.assertRaisesRegex(ValidationError,"cannot declare termination grace"):build_task_schedule(observed_epoch_sha256="e"*64,eligible_after_ms=0,deadline_ms=1000,priority_class="normal",criticality="cognitive",cancellation_policy="cooperative",cancellation_grace_ms=1)
