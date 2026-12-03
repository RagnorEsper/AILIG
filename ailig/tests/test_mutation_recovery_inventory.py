from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_inventory import inspect_mutation_recovery_inventory
from ailig.mutation_transcript_journal import MutationTranscriptJournal
from ailig.mutation_transcript_receipt_journal import MutationTranscriptReceiptJournal
from ailig.validator import canonical_bytes

CORPUS=Path(__file__).parents[1]/"corpus"/"positive"
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryInventoryTests(unittest.TestCase):
 def test_inventory_is_sorted_counted_and_read_only(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-inventory-") as root:
   transcript=json.loads((CORPUS/"complete.mutation-transcript.json").read_text(encoding="utf-8"));receipt=json.loads((CORPUS/"persisted.mutation-transcript-receipt.json").read_text(encoding="utf-8"));MutationTranscriptJournal(root).record(transcript);MutationTranscriptReceiptJournal(root).record(receipt)
   states=Path(root)/"mutation-states";states.mkdir();(states/("1"*64)).mkdir();corrupt=Path(root)/"mutation-transcripts"/("f"*64+".json");corrupt.write_bytes(b"{");(states/"invalid-name").mkdir()
   inventory=inspect_mutation_recovery_inventory(root);self.assertEqual(["complete","corrupt","incomplete"],sorted((entry["status"] for entry in inventory["entries"])));self.assertEqual({"complete":1,"incomplete":1,"corrupt":1},inventory["counts"]);self.assertEqual(1,inventory["invalid_entries"]);self.assertTrue(inventory["read_only"])
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inspect-mutation-recovery-inventory",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(inventory),rust.stdout.strip())
 def test_orphan_and_corrupt_receipts_are_visible_without_trusting_them(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-orphan-") as root:
   receipt=json.loads((CORPUS/"persisted.mutation-transcript-receipt.json").read_text(encoding="utf-8"));directory=Path(root)/"mutation-transcript-receipts";directory.mkdir();(directory/f"{receipt['receipt_sha256']}.json").write_bytes(canonical_bytes(receipt));(directory/("0"*64+".json")).write_bytes(b"{")
   inventory=inspect_mutation_recovery_inventory(root);self.assertEqual((1,"corrupt","receipt_invalid"),(len(inventory["entries"]),inventory["entries"][0]["status"],inventory["entries"][0]["reason"]));self.assertEqual(1,inventory["invalid_entries"])
   rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inspect-mutation-recovery-inventory",root],check=True,capture_output=True);self.assertEqual(canonical_bytes(inventory),rust.stdout.strip())
