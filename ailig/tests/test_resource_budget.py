from __future__ import annotations
import subprocess,unittest
from pathlib import Path
from ailig.resource_budget import build_resource_budget
from ailig.validator import ValidationError,canonical_bytes,validate_resource_budget
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class ResourceBudgetTests(unittest.TestCase):
 def test_portable_hard_budget_has_rust_parity(self):
  budget=build_resource_budget(max_wall_time_ms=120000,max_cpu_time_ms=180000,max_memory_bytes=536870912,max_read_bytes=1073741824,max_write_bytes=67108864,max_output_bytes=20000,max_processes=4);self.assertEqual(("hard",False,True),(budget["enforcement"],budget["authorize"],budget["read_only"]));self.assertNotIn("priority",budget);self.assertNotIn("cgroup",budget);self.assertNotIn("affinity",budget)
  rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-resource-budget","120000","180000","536870912","1073741824","67108864","20000","4"],check=True,capture_output=True);self.assertEqual(canonical_bytes(budget),rust.stdout.strip())
 def test_invalid_or_impossible_limits_fail_closed(self):
  with self.assertRaisesRegex(ValidationError,"out of range"):build_resource_budget(max_wall_time_ms=0,max_cpu_time_ms=1,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1)
  valid=build_resource_budget(max_wall_time_ms=1000,max_cpu_time_ms=1000,max_memory_bytes=1048576,max_read_bytes=0,max_write_bytes=0,max_output_bytes=0,max_processes=1);tampered={**valid,"max_processes":2}
  with self.assertRaisesRegex(ValidationError,"identity mismatch"):validate_resource_budget(tampered)
