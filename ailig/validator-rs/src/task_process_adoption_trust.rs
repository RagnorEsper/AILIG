use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_process_adoption_attestation(
    evidence: &Value,
    public: &str,
    signature: &str,
) -> Result<Value, String> {
    validate("task-process-adoption-evidence", evidence)?;
    let mut value = json!({"schema":"ailig.task-process-adoption-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":public,"signature":signature,"read_only":true});
    value["attestation_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-process-adoption-attestation", &value)?;
    Ok(value)
}
pub fn evaluate_task_process_adoption_attestation(
    policy: &Value,
    request: &Value,
    attestation: &Value,
) -> Result<Value, String> {
    validate("task-backend-trust-policy", policy)?;
    validate("task-process-adoption-request", request)?;
    validate("task-process-adoption-attestation", attestation)?;
    let evidence = &attestation["evidence"];
    if evidence["adoption_request_sha256"] != request["adoption_request_sha256"]
        || evidence["process_identity_sha256"] != request["process_identity_sha256"]
    {
        return Err("adoption attestation request binding mismatch".into());
    }
    let executor_matches = request["executor_id"] == policy["executor_id"];
    let key_trusted = policy["trusted_public_keys"]
        .as_array()
        .unwrap()
        .contains(&attestation["public_key"]);
    let trusted = executor_matches && key_trusted;
    let reason = if trusted {
        "trusted-key"
    } else if !executor_matches {
        "executor-mismatch"
    } else {
        "untrusted-key"
    };
    let mut value = json!({"schema":"ailig.task-process-adoption-trust-evaluation/0.1","policy_sha256":policy["policy_sha256"],"adoption_request_sha256":request["adoption_request_sha256"],"attestation_sha256":attestation["attestation_sha256"],"executor_id":request["executor_id"],"public_key":attestation["public_key"],"status":if trusted{"trusted"}else{"untrusted"},"reason":reason,"read_only":true});
    value["evaluation_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-process-adoption-trust-evaluation", &value)?;
    Ok(value)
}
pub fn build_task_adopted_control_receipt(
    request: &Value,
    attestation: &Value,
    evaluation: &Value,
) -> Result<Value, String> {
    validate("task-process-adoption-request", request)?;
    validate("task-process-adoption-attestation", attestation)?;
    validate("task-process-adoption-trust-evaluation", evaluation)?;
    let evidence = &attestation["evidence"];
    if evaluation["status"] != "trusted"
        || evaluation["adoption_request_sha256"] != request["adoption_request_sha256"]
        || evaluation["attestation_sha256"] != attestation["attestation_sha256"]
        || evaluation["executor_id"] != request["executor_id"]
        || evaluation["public_key"] != attestation["public_key"]
        || evidence["adoption_request_sha256"] != request["adoption_request_sha256"]
        || evidence["process_identity_sha256"] != request["process_identity_sha256"]
    {
        return Err("adopted control receipt requires exact trusted chain".into());
    }
    let mut value = json!({"schema":"ailig.task-adopted-control-receipt/0.1","adoption_request_sha256":request["adoption_request_sha256"],"adoption_evidence_sha256":evidence["evidence_sha256"],"attestation_sha256":attestation["attestation_sha256"],"trust_evaluation_sha256":evaluation["evaluation_sha256"],"executor_id":request["executor_id"],"process_identity_sha256":request["process_identity_sha256"],"handle_instance_sha256":evidence["handle_instance_sha256"],"state":"adopted-control","trusted":true,"control_available":true,"apply":false,"read_only":true});
    value["receipt_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-adopted-control-receipt", &value)?;
    Ok(value)
}
pub fn build_task_adopted_termination_receipt(
    request: &Value,
    control: &Value,
    consumption: &Value,
    outcome: &Value,
) -> Result<Value, String> {
    validate("task-process-adoption-request", request)?;
    validate("task-adopted-control-receipt", control)?;
    validate("ticket-consumption", consumption)?;
    validate("task-process-outcome", outcome)?;
    if control["adoption_request_sha256"] != request["adoption_request_sha256"]
        || control["executor_id"] != request["executor_id"]
        || control["process_identity_sha256"] != request["process_identity_sha256"]
        || consumption["principal"] != request["principal"]
        || consumption["namespace"] != request["executor_id"]
        || consumption["capability"] != "task.process.terminate"
        || outcome["executor_id"] != request["executor_id"]
        || outcome["process_identity_sha256"] != request["process_identity_sha256"]
        || outcome["termination"] == "completed"
    {
        return Err("adopted termination receipt requires exact terminal chain".into());
    }
    let mut value = json!({"schema":"ailig.task-adopted-termination-receipt/0.1","adoption_request_sha256":request["adoption_request_sha256"],"adopted_control_receipt_sha256":control["receipt_sha256"],"termination_consumption_sha256":consumption["consumption_sha256"],"process_outcome_sha256":outcome["outcome_sha256"],"executor_id":request["executor_id"],"process_identity_sha256":request["process_identity_sha256"],"termination":outcome["termination"],"exit_code":outcome["exit_code"],"effect":true,"terminal":true,"read_only":true});
    value["receipt_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-adopted-termination-receipt", &value)?;
    Ok(value)
}
pub fn build_task_adopted_termination_intent(
    request: &Value,
    control: &Value,
    consumption: &Value,
    exit_code: i64,
) -> Result<Value, String> {
    validate("task-process-adoption-request", request)?;
    validate("task-adopted-control-receipt", control)?;
    validate("ticket-consumption", consumption)?;
    if control["adoption_request_sha256"] != request["adoption_request_sha256"]
        || control["executor_id"] != request["executor_id"]
        || control["process_identity_sha256"] != request["process_identity_sha256"]
        || consumption["principal"] != request["principal"]
        || consumption["namespace"] != request["executor_id"]
        || consumption["capability"] != "task.process.terminate"
    {
        return Err("adopted termination intent requires exact authorized chain".into());
    }
    let mut value = json!({"schema":"ailig.task-adopted-termination-intent/0.1","adoption_request_sha256":request["adoption_request_sha256"],"adopted_control_receipt_sha256":control["receipt_sha256"],"termination_consumption_sha256":consumption["consumption_sha256"],"executor_id":request["executor_id"],"process_identity_sha256":request["process_identity_sha256"],"exit_code":exit_code,"state":"termination-intent","effect":true,"terminal":false,"read_only":true});
    value["intent_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-adopted-termination-intent", &value)?;
    Ok(value)
}
pub fn build_task_adopted_termination_reconciliation(
    intent: &Value,
    identity: &Value,
    observation: &str,
) -> Result<Value, String> {
    validate("task-adopted-termination-intent", intent)?;
    validate("task-process-identity", identity)?;
    if intent["process_identity_sha256"] != identity["identity_sha256"] {
        return Err("adopted termination reconciliation identity mismatch".into());
    }
    let action = match observation {
        "running" => "manual-review",
        "gone" => "terminal-outcome-missing",
        "reused-or-changed" => "identity-conflict",
        _ => return Err("invalid adopted termination observation".into()),
    };
    let mut value = json!({"schema":"ailig.task-adopted-termination-reconciliation/0.1","adoption_request_sha256":intent["adoption_request_sha256"],"termination_intent_sha256":intent["intent_sha256"],"process_identity_sha256":identity["identity_sha256"],"observation":observation,"action":action,"retry_automatic":false,"mutated":false,"read_only":true});
    value["reconciliation_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-adopted-termination-reconciliation", &value)?;
    Ok(value)
}
pub fn build_task_adopted_termination_resolution(
    request: &Value,
    reconciliation: &Value,
    consumption: &Value,
) -> Result<Value, String> {
    validate("task-process-adoption-request", request)?;
    validate("task-adopted-termination-reconciliation", reconciliation)?;
    validate("ticket-consumption", consumption)?;
    if reconciliation["adoption_request_sha256"] != request["adoption_request_sha256"]
        || reconciliation["process_identity_sha256"] != request["process_identity_sha256"]
        || consumption["principal"] != request["principal"]
        || consumption["namespace"] != request["executor_id"]
        || consumption["capability"] != "task.process.resolve-termination"
    {
        return Err("adopted termination resolution requires exact authorized chain".into());
    }
    let (resolution, state, closed) = match reconciliation["observation"].as_str().unwrap() {
        "running" => ("retain-pending", "pending", false),
        "gone" => ("close-terminal-unobserved", "resolved-unobserved", true),
        "reused-or-changed" => ("quarantine-identity-conflict", "resolved-conflict", true),
        _ => return Err("invalid adopted termination observation".into()),
    };
    let mut value = json!({"schema":"ailig.task-adopted-termination-resolution/0.1","adoption_request_sha256":request["adoption_request_sha256"],"termination_reconciliation_sha256":reconciliation["reconciliation_sha256"],"resolution_consumption_sha256":consumption["consumption_sha256"],"executor_id":request["executor_id"],"process_identity_sha256":request["process_identity_sha256"],"observation":reconciliation["observation"],"resolution":resolution,"state":state,"closed":closed,"effect":false,"read_only":true});
    value["resolution_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-adopted-termination-resolution", &value)?;
    Ok(value)
}
pub fn build_task_process_adoption_inventory(
    recovered: &Value,
    observed_elapsed_ms: u64,
) -> Result<Value, String> {
    let source = recovered
        .as_array()
        .ok_or("recovered adoptions must be an array")?;
    let mut entries = Vec::new();
    for item in source {
        let request = &item["request"];
        let status = item["status"]
            .as_str()
            .ok_or("recovered adoption status is unavailable")?;
        let candidates = [
            ("receipt_sha256", &item["termination"]),
            ("resolution_sha256", &item["resolution"]),
            ("reconciliation_sha256", &item["reconciliation"]),
            ("intent_sha256", &item["intent"]),
            ("receipt_sha256", &item["receipt"]),
            ("evaluation_sha256", &item["evaluation"]),
            ("attestation_sha256", &item["attestation"]),
            ("evidence_sha256", &item["evidence"]),
            ("adoption_request_sha256", request),
        ];
        let (key, artifact) = candidates
            .into_iter()
            .find(|(_, artifact)| !artifact.is_null())
            .ok_or("recovered adoption head is unavailable")?;
        let open = ![
            "resolved-unobserved",
            "resolved-conflict",
            "cancelled",
            "failed",
            "deadline",
        ]
        .contains(&status);
        entries.push(json!({"adoption_request_sha256":request["adoption_request_sha256"],"process_identity_sha256":request["process_identity_sha256"],"status":status,"head_sha256":artifact[key],"open":open}));
    }
    entries.sort_by(|a, b| {
        a["adoption_request_sha256"]
            .as_str()
            .cmp(&b["adoption_request_sha256"].as_str())
    });
    let pending = [
        "termination-pending",
        "termination-pending:running",
        "termination-pending:gone",
        "termination-pending:reused-or-changed",
        "pending",
    ];
    let resolved = ["resolved-unobserved", "resolved-conflict"];
    let terminal = ["cancelled", "failed", "deadline"];
    let count = |states: &[&str]| {
        entries
            .iter()
            .filter(|entry| states.contains(&entry["status"].as_str().unwrap()))
            .count()
    };
    let mut value = json!({"schema":"ailig.task-process-adoption-inventory/0.1","observed_elapsed_ms":observed_elapsed_ms,"counts":{"total":entries.len(),"open":entries.iter().filter(|entry|entry["open"]==true).count(),"pending":count(&pending),"resolved":count(&resolved),"terminal":count(&terminal)},"entries":entries,"read_only":true});
    value["inventory_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-process-adoption-inventory", &value)?;
    Ok(value)
}
pub fn build_task_process_adoption_inventory_diff(
    previous: &Value,
    current: &Value,
) -> Result<Value, String> {
    validate("task-process-adoption-inventory", current)?;
    if !previous.is_null() {
        validate("task-process-adoption-inventory", previous)?;
        if current["observed_elapsed_ms"].as_u64() < previous["observed_elapsed_ms"].as_u64() {
            return Err("adoption inventory observation moved backwards".into());
        }
    }
    use std::collections::BTreeMap;
    let map = |value: &Value| -> BTreeMap<String, Value> {
        if value.is_null() {
            return BTreeMap::new();
        }
        value["entries"]
            .as_array()
            .unwrap()
            .iter()
            .map(|entry| {
                (
                    entry["adoption_request_sha256"]
                        .as_str()
                        .unwrap()
                        .to_string(),
                    entry.clone(),
                )
            })
            .collect()
    };
    let before = map(previous);
    let after = map(current);
    let mut keys = before
        .keys()
        .chain(after.keys())
        .cloned()
        .collect::<Vec<_>>();
    keys.sort();
    keys.dedup();
    let mut transitions = Vec::new();
    for key in keys {
        let old = before.get(&key);
        let new = after.get(&key);
        if old == new {
            continue;
        }
        let kind = if old.is_none() {
            "added"
        } else if new.is_none() {
            "removed"
        } else {
            "changed"
        };
        transitions.push(json!({"adoption_request_sha256":key,"kind":kind,"from_status":old.map(|v|v["status"].clone()).unwrap_or(Value::Null),"to_status":new.map(|v|v["status"].clone()).unwrap_or(Value::Null),"from_head_sha256":old.map(|v|v["head_sha256"].clone()).unwrap_or(Value::Null),"to_head_sha256":new.map(|v|v["head_sha256"].clone()).unwrap_or(Value::Null)}));
    }
    let count = |kind: &str| {
        transitions
            .iter()
            .filter(|entry| entry["kind"] == kind)
            .count()
    };
    let mut value = json!({"schema":"ailig.task-process-adoption-inventory-diff/0.1","previous_inventory_sha256":if previous.is_null(){Value::Null}else{previous["inventory_sha256"].clone()},"current_inventory_sha256":current["inventory_sha256"],"counts":{"added":count("added"),"changed":count("changed"),"removed":count("removed"),"total":transitions.len()},"changed":!transitions.is_empty(),"transitions":transitions,"read_only":true});
    value["diff_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-process-adoption-inventory-diff", &value)?;
    Ok(value)
}
pub fn build_task_process_adoption_watchdog_evaluation(diff: &Value) -> Result<Value, String> {
    validate("task-process-adoption-inventory-diff", diff)?;
    let mut alerts = Vec::new();
    for transition in diff["transitions"].as_array().unwrap() {
        let kind = transition["kind"].as_str().unwrap();
        let status = transition["to_status"].as_str();
        let (severity, reason, route) = if kind == "removed" {
            ("critical", "chain-removed", "operator")
        } else if matches!(
            status,
            Some("termination-pending:reused-or-changed" | "resolved-conflict")
        ) {
            ("critical", "identity-conflict", "operator")
        } else if status == Some("termination-pending:gone") {
            ("warning", "terminal-outcome-missing", "operator")
        } else if matches!(
            status,
            Some("termination-pending" | "termination-pending:running" | "pending")
        ) {
            ("warning", "termination-pending", "orchestrator")
        } else if kind == "added" {
            ("info", "chain-added", "orchestrator")
        } else {
            ("info", "state-changed", "orchestrator")
        };
        alerts.push(json!({"adoption_request_sha256":transition["adoption_request_sha256"],"severity":severity,"reason":reason,"route":route,"action":"notify-only"}));
    }
    let count = |level: &str| {
        alerts
            .iter()
            .filter(|alert| alert["severity"] == level)
            .count()
    };
    let critical = count("critical");
    let warning = count("warning");
    let info = count("info");
    let severity = if critical > 0 {
        "critical"
    } else if warning > 0 {
        "warning"
    } else if info > 0 {
        "info"
    } else {
        "none"
    };
    let mut value = json!({"schema":"ailig.task-process-adoption-watchdog-evaluation/0.1","inventory_diff_sha256":diff["diff_sha256"],"severity":severity,"counts":{"info":info,"warning":warning,"critical":critical,"total":alerts.len()},"alerts":alerts,"effect":false,"read_only":true});
    value["evaluation_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-process-adoption-watchdog-evaluation", &value)?;
    Ok(value)
}
pub fn build_task_process_adoption_watchdog_acknowledgement(
    evaluation: &Value,
    consumption: &Value,
) -> Result<Value, String> {
    validate("task-process-adoption-watchdog-evaluation", evaluation)?;
    validate("ticket-consumption", consumption)?;
    if consumption["namespace"] != "watchdog.process-adoption"
        || consumption["capability"] != "task.process.ack-watchdog"
    {
        return Err("watchdog acknowledgement requires exact authorization".into());
    }
    let mut value = json!({"schema":"ailig.task-process-adoption-watchdog-acknowledgement/0.1","watchdog_evaluation_sha256":evaluation["evaluation_sha256"],"acknowledgement_consumption_sha256":consumption["consumption_sha256"],"principal":consumption["principal"],"namespace":consumption["namespace"],"severity":evaluation["severity"],"alert_count":evaluation["counts"]["total"],"state":"acknowledged","effect":false,"read_only":true});
    value["acknowledgement_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-process-adoption-watchdog-acknowledgement", &value)?;
    Ok(value)
}
pub fn build_task_process_adoption_watchdog_backlog(
    recovered: &Value,
    observed_elapsed_ms: u64,
) -> Result<Value, String> {
    let source = recovered
        .as_array()
        .ok_or("recovered watchdog entries must be an array")?;
    let mut entries = Vec::new();
    for item in source {
        let evaluation = &item["evaluation"];
        let ack = &item["acknowledgement"];
        entries.push(json!({"watchdog_evaluation_sha256":evaluation["evaluation_sha256"],"severity":evaluation["severity"],"alert_count":evaluation["counts"]["total"],"status":item["status"],"head_sha256":if ack.is_null(){evaluation["evaluation_sha256"].clone()}else{ack["acknowledgement_sha256"].clone()}}));
    }
    entries.sort_by(|a, b| {
        a["watchdog_evaluation_sha256"]
            .as_str()
            .cmp(&b["watchdog_evaluation_sha256"].as_str())
    });
    let count = |status: &str, severity: Option<&str>| {
        entries
            .iter()
            .filter(|entry| {
                entry["status"] == status && severity.is_none_or(|level| entry["severity"] == level)
            })
            .count()
    };
    let mut value = json!({"schema":"ailig.task-process-adoption-watchdog-backlog/0.1","observed_elapsed_ms":observed_elapsed_ms,"counts":{"total":entries.len(),"pending":count("pending",None),"acknowledged":count("acknowledged",None),"pending_info":count("pending",Some("info")),"pending_warning":count("pending",Some("warning")),"pending_critical":count("pending",Some("critical"))},"entries":entries,"read_only":true});
    value["backlog_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-process-adoption-watchdog-backlog", &value)?;
    Ok(value)
}
