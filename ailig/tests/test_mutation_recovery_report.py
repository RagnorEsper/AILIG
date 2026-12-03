from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_report import inspect_mutation_recovery
from ailig.mutation_transcript_journal import MutationTranscriptJournal
from ailig.mutation_transcript_receipt_journal import MutationTranscriptReceiptJournal
from ailig.validator import canonical_bytes

CORPUS=Path(__file__).parents[1]/"corpus"/"positive"
RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryReportTests(unittest.TestCase):
 def artifacts(self):return tuple(json.loads((CORPUS/name).read_text(encoding="utf-8")) for name in ("complete.mutation-transcript.json","persisted.mutation-transcript-receipt.json"))
 def test_reports_missing_receipt_and_complete_without_writes(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-report-") as root:
   transcript,receipt=self.artifacts();missing=inspect_mutation_recovery(root,transcript["plan_sha256"]);self.assertEqual(("incomplete","transcript_missing"),(missing["status"],missing["reason"]))
   MutationTranscriptJournal(root).record(transcript);partial=inspect_mutation_recovery(root,transcript["plan_sha256"]);self.assertEqual(("incomplete","receipt_missing"),(partial["status"],partial["reason"]))
   MutationTranscriptReceiptJournal(root).record(receipt);complete=inspect_mutation_recovery(root,transcript["plan_sha256"]);self.assertEqual(("complete",None,1),(complete["status"],complete["reason"],complete["receipt_count"]))
 def test_corruption_is_data_not_an_exception(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-report-") as root:
   transcript,_=self.artifacts();directory=Path(root)/"mutation-transcripts";directory.mkdir();(directory/f"{transcript['plan_sha256']}.json").write_bytes(b"{");report=inspect_mutation_recovery(root,transcript["plan_sha256"]);self.assertEqual(("corrupt","transcript_invalid"),(report["status"],report["reason"]))
 def test_rust_reports_are_canonical_byte_identical(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-parity-") as root:
   transcript,receipt=self.artifacts();plan=transcript["plan_sha256"]
   def compare():
    rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","inspect-mutation-recovery",root,plan],check=True,capture_output=True);self.assertEqual(canonical_bytes(inspect_mutation_recovery(root,plan)),rust.stdout.strip())
   compare();MutationTranscriptJournal(root).record(transcript);compare();MutationTranscriptReceiptJournal(root).record(receipt);compare();(Path(root)/"mutation-transcripts"/f"{plan}.json").write_bytes(b"{");compare()
 def test_invalid_plan_identity_is_rejected_before_path_access(self):
  with tempfile.TemporaryDirectory(prefix="ailig-recovery-path-") as root:
   with self.assertRaisesRegex(ValueError,"identity"):inspect_mutation_recovery(root,"../outside")
