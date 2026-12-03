from __future__ import annotations
import subprocess,tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ailig.idempotency import derive_idempotency_key
from ailig.idempotency_journal import IdempotencyJournal
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).resolve().parents[1]/"validator-rs"/"Cargo.toml"
class IdempotencyJournalTests(unittest.TestCase):
 def test_concurrent_reservation_has_one_creator_and_stable_replay(self):
  with tempfile.TemporaryDirectory(prefix="ailig-idem-journal-") as root:
   key=derive_idempotency_key("4"*64,"namespace.bind","games.pokemon",{"generation":"5"*64}); journal=IdempotencyJournal(root)
   with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(lambda now:journal.reserve(key,now=now),range(100,108)))
   self.assertEqual(1,sum(created for _,created in results)); receipts={canonical_bytes(receipt) for receipt,_ in results};self.assertEqual(1,len(receipts))
   self.assertEqual([results[0][0]["reservation_sha256"]],journal.pending())
   pending_rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","idempotency-pending",root],check=True,capture_output=True)
   self.assertEqual(canonical_bytes(journal.pending()),pending_rust.stdout.strip())
   key_path=Path(root)/"key.json";key_path.write_bytes(canonical_bytes(key))
   completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","idempotency-reserve",root,str(key_path),"999"],check=True,capture_output=True)
   self.assertEqual(canonical_bytes({"created":False,"receipt":results[0][0]}),completed.stdout.strip())
   with ThreadPoolExecutor(max_workers=8) as pool: completions=list(pool.map(lambda now:journal.complete_simulated(results[0][0],now=now),range(200,208)))
   self.assertEqual(1,sum(created for _,created in completions));terminal=completions[0][0];self.assertFalse(terminal["changed"]);self.assertEqual([],journal.pending())
   reservation_input=Path(root)/"reservation.json";reservation_input.write_bytes(canonical_bytes(results[0][0]));replay=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","idempotency-complete-simulated",root,str(reservation_input),"999"],check=True,capture_output=True)
   self.assertEqual(canonical_bytes({"created":False,"result":terminal}),replay.stdout.strip())
   reservation_path=Path(root)/"idempotency-reservations"/f"{key['key_sha256']}.json";reservation_path.write_bytes(b"{}")
   corrupted=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","idempotency-reserve",root,str(key_path),"1000"],capture_output=True)
   self.assertNotEqual(0,corrupted.returncode)
