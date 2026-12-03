from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.async_task import build_async_task
from ailig.resource_budget import build_resource_budget
from ailig.validator import ValidationError,canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class AsyncTaskTests(unittest.TestCase):
 def budget(self):return build_resource_budget(max_wall_time_ms=120000,max_cpu_time_ms=180000,max_memory_bytes=536870912,max_read_bytes=1073741824,max_write_bytes=67108864,max_output_bytes=20000,max_processes=4)
 def test_proposed_task_binds_budget_and_has_rust_parity(self):
  arguments={"suite":"cogos_lab.tests","verbose":True};dependencies=[{"task_sha256":"1"*64,"policy":"require-success"},{"task_sha256":"2"*64,"policy":"cancel-with-parent"}];task=build_async_task(operation="project.run-tests",arguments=arguments,resource_budget=self.budget(),idempotency_key_sha256="a"*64,dependencies=dependencies);self.assertEqual(("proposed",False,False,True),(task["state"],task["authorize"],task["apply"],task["read_only"]));self.assertNotIn("execute",task);self.assertNotIn("priority",task)
  with tempfile.TemporaryDirectory(prefix="ailig-async-task-") as root:
   paths=[Path(root)/name for name in ("arguments.json","budget.json","dependencies.json")]
   for path,value in zip(paths,(arguments,self.budget(),dependencies),strict=True):path.write_bytes(canonical_bytes(value))
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","build-async-task","project.run-tests",*[str(path) for path in paths[:2]],"a"*64,str(paths[2])],check=True,capture_output=True);self.assertEqual(canonical_bytes(task),rust.stdout.strip())
 def test_dependencies_and_arguments_fail_closed(self):
  reversed_dependencies=[{"task_sha256":"2"*64,"policy":"optional"},{"task_sha256":"1"*64,"policy":"require-success"}]
  with self.assertRaisesRegex(ValidationError,"unique and sorted"):build_async_task(operation="project.run-tests",arguments={},resource_budget=self.budget(),idempotency_key_sha256="a"*64,dependencies=reversed_dependencies)
  with self.assertRaisesRegex(ValidationError,"must be scalar"):build_async_task(operation="project.run-tests",arguments={"nested":{"unsafe":True}},resource_budget=self.budget(),idempotency_key_sha256="a"*64,dependencies=[])
