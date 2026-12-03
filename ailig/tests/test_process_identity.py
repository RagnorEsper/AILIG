from __future__ import annotations
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from ailig.process_identity import observe_task_process_identity,reconcile_task_process_identity
from ailig.validator import canonical_bytes
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class ProcessIdentityTests(unittest.TestCase):
 def test_live_identity_is_stable_and_rust_validated_then_becomes_gone(self):
  process=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"])
  try:
   identity=observe_task_process_identity(process.pid,"a"*64);self.assertEqual("running",reconcile_task_process_identity(identity))
   self.assertEqual(identity,observe_task_process_identity(process.pid,"a"*64))
   with tempfile.TemporaryDirectory(prefix="ailig-process-identity-") as root:
    path=Path(root)/"identity.json";path.write_bytes(canonical_bytes(identity))
    checked=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","task-process-identity",str(path)],check=True,capture_output=True)
    self.assertTrue(json.loads(checked.stdout)["valid"])
  finally:process.terminate();process.wait(timeout=5)
  self.assertEqual("gone",reconcile_task_process_identity(identity))
 def test_changed_start_token_is_never_accepted_as_same_process(self):
  identity=observe_task_process_identity(os_getpid(),"b"*64);identity["start_token"]=str(int(identity["start_token"])+1)
  from ailig.validator import canonical_hash
  unsigned={key:value for key,value in identity.items() if key!="identity_sha256"};identity["identity_sha256"]=canonical_hash(unsigned)
  self.assertEqual("reused-or-changed",reconcile_task_process_identity(identity))
def os_getpid():
 import os
 return os.getpid()
