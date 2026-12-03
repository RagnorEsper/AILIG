//! Read-only canonical recovery classification for one mutation plan.
use crate::{MutationTranscriptReceiptJournal, canonical_hash, validate};
use serde_json::{Value, json};
use std::{fs, path::Path};

pub fn inspect_mutation_recovery(
    root: impl AsRef<Path>,
    plan_sha256: &str,
) -> Result<Value, String> {
    if plan_sha256.len() != 64
        || !plan_sha256
            .bytes()
            .all(|b| b.is_ascii_digit() || matches!(b, b'a'..=b'f'))
    {
        return Err("invalid mutation plan identity".into());
    }
    let base = root.as_ref();
    let path = base
        .join("mutation-transcripts")
        .join(format!("{plan_sha256}.json"));
    let mut status = "incomplete";
    let mut reason = Some("transcript_missing");
    let mut transcript_sha256 = Value::Null;
    let mut receipts = vec![];
    let receipt_directory = base.join("mutation-transcript-receipts");
    if !path.exists() && receipt_directory.exists() {
        for entry in fs::read_dir(&receipt_directory).map_err(|e| e.to_string())? {
            let receipt_path = entry.map_err(|e| e.to_string())?.path();
            let Some(item) = fs::read(&receipt_path)
                .ok()
                .and_then(|bytes| serde_json::from_slice::<Value>(&bytes).ok())
                .filter(|value| validate("mutation-transcript-receipt", value).is_ok())
            else {
                continue;
            };
            if receipt_path.file_stem().and_then(|stem| stem.to_str())
                == item["receipt_sha256"].as_str()
                && item["plan_sha256"] == plan_sha256
            {
                status = "corrupt";
                reason = Some("receipt_invalid");
                break;
            }
        }
    }
    if path.exists() {
        match fs::read(&path)
            .ok()
            .and_then(|bytes| serde_json::from_slice::<Value>(&bytes).ok())
            .filter(|value| {
                validate("mutation-transcript", value).is_ok()
                    && value["plan_sha256"] == plan_sha256
            }) {
            None => {
                status = "corrupt";
                reason = Some("transcript_invalid")
            }
            Some(transcript) => {
                transcript_sha256 = transcript["transcript_sha256"].clone();
                match MutationTranscriptReceiptJournal::new(base)?.recover(Some(plan_sha256)) {
                    Err(_) => {
                        status = "corrupt";
                        reason = Some("receipt_invalid")
                    }
                    Ok(found) => {
                        receipts = found;
                        if receipts.is_empty() {
                            reason = Some("receipt_missing")
                        } else {
                            status = "complete";
                            reason = None
                        }
                    }
                }
            }
        }
    }
    let mut report = json!({"schema":"ailig.mutation-recovery-report/0.1","plan_sha256":plan_sha256,"status":status,"reason":reason,"transcript_sha256":transcript_sha256,"receipt_count":receipts.len(),"latest_receipt_sha256":receipts.last().map_or(Value::Null,|item|item["receipt_sha256"].clone()),"read_only":true});
    report["report_sha256"] = Value::String(canonical_hash(&report)?);
    validate("mutation-recovery-report", &report)?;
    Ok(report)
}
