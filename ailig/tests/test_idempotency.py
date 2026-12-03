from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.idempotency import derive_idempotency_key
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).resolve().parents[1]/"validator-rs"/"Cargo.toml"

class IdempotencyTests(unittest.TestCase):
 def test_same_logical_request_has_same_key(self):
  args=("4"*64,"namespace.bind","games.pokemon",{"generation":"5"*64})
  self.assertEqual(derive_idempotency_key(*args),derive_idempotency_key(*args))
 def test_any_identity_dimension_changes_key(self):
  base=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",{"generation":"5"*64})
  changed=derive_idempotency_key("4"*64,"namespace.bind","games.other",{"generation":"5"*64})
  self.assertNotEqual(base["key_sha256"],changed["key_sha256"])
 def test_python_and_rust_derivations_are_byte_identical(self):
  request={"generation":"5"*64}
  with tempfile.TemporaryDirectory(prefix="ailig-key-diff-") as base:
   path=Path(base)/"request.json"; path.write_bytes(canonical_bytes(request))
   completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","derive-idempotency-key","4"*64,"namespace.bind","games.pokemon",str(path)],check=True,capture_output=True)
   expected=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",request)
   self.assertEqual(canonical_bytes(expected),completed.stdout.strip())
