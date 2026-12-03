//! One preapproved intent per owned provider. The guest wire cannot issue approval.
use crate::hosted_clock_0_4::{exact, hex};
use crate::hosted_create_store_0_4::{CreateBudget, CreateStore, Outcome, ProgramRequest};
use crate::{Result, hosted_create_0_4 as create};
use serde_json::{Value, json};
use std::{
    fs::File,
    io::{self, BufRead, Read, Write},
    path::Path,
    time::Duration,
};

pub const MAX_INPUT: u64 = 1_048_576;
pub const MAX_RESPONSE: usize = 4_194_304 + 4096;
pub const MAX_REQUEST: usize = 4096;

/// Conservative provider profile; operator one-shot wrappers retain their own limits.
pub fn validate_policy(a: &Value) -> Result<()> {
    create::validate_artifact(a)?;
    let l = &a["limits"];
    for (key, maximum) in [
        ("max_call_depth", 16),
        ("max_operations", 10_000),
        ("max_trace_entries", 256),
        ("max_argument_bytes", 65_536),
        ("max_live_value_bytes", 65_536),
    ] {
        if l[key].as_u64().unwrap() > maximum {
            return Err("create provider execution budget exceeds policy".into());
        }
    }
    if l["max_trace_entries"].as_u64().unwrap() * l["max_live_value_bytes"].as_u64().unwrap()
        > 1_048_576
        || a["target"]["max_bytes"].as_u64().unwrap() > 65_536
    {
        return Err("create provider capacity exceeds policy".into());
    }
    Ok(())
}

fn bounded_read(path: &str) -> Result<Value> {
    let mut bytes = Vec::new();
    File::open(path)
        .map_err(|_| "cannot open provider input")?
        .take(MAX_INPUT + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| "cannot read provider input")?;
    if bytes.len() as u64 > MAX_INPUT {
        return Err("provider input too large".into());
    }
    serde_json::from_slice(&bytes).map_err(|_| "invalid provider input JSON".into())
}

pub fn cli(args: &[String]) -> Result<i32> {
    let [
        artifact_path,
        arguments_path,
        flag,
        cap,
        root,
        state,
        session,
        nonce,
        approved,
        ttl,
        calls,
    ] = args
    else {
        return Err("usage: hosted-create serve-approved ARTIFACT ARGS_FILE --approve-create CAP ROOT PRIVATE_STATE SESSION NONCE APPROVED_INTENT TTL_MS REQUESTS".into());
    };
    let ttl: u64 = ttl.parse().map_err(|_| "invalid provider lease")?;
    let calls: u64 = calls
        .parse()
        .map_err(|_| "invalid provider request budget")?;
    if flag != "--approve-create"
        || !hex(session, 32)
        || !hex(nonce, 32)
        || !hex(approved, 64)
        || !(1..=60_000).contains(&ttl)
        || !(1..=64).contains(&calls)
        || !Path::new(root).is_absolute()
        || !Path::new(state).is_absolute()
    {
        return Err("invalid explicit provider authority".into());
    }
    let a = bounded_read(artifact_path)?;
    let arguments = bounded_read(arguments_path)?;
    validate_policy(&a)?;
    if a["target"]["capability"] != cap.as_str()
        || serde_json::to_vec(&a)
            .map_err(|_| "invalid artifact encoding")?
            .len()
            + serde_json::to_vec(&arguments)
                .map_err(|_| "invalid argument encoding")?
                .len()
            > MAX_INPUT as usize
    {
        return Err("provider capability/input mismatch".into());
    }
    let outcome = create::prepare(&a, &arguments)?;
    if outcome["status"] != "succeeded"
        || create::intent(&a, &arguments, &outcome, session, nonce)? != *approved
    {
        return Err("exact operator preview required".into());
    }
    let identity = json!({"artifact_sha256":a["artifact_sha256"],"session":session,"nonce":nonce,"intent_sha256":approved});
    let mut responses = std::collections::BTreeMap::new();
    for status in ["created", "conflict", "uncertain"] {
        let receipt =
            create::receipt_from_prepared(&a, &arguments, session, nonce, status, &outcome)?;
        if serde_json::to_vec(&receipt)
            .map_err(|_| "invalid receipt encoding")?
            .len()
            > 4_194_304
        {
            return Err("provider receipt too large".into());
        }
        let mut response = identity.clone();
        response["schema"] = json!("ailig.create-provider-response/0.4");
        response["receipt"] = receipt;
        response["failure"] = Value::Null;
        let encoded = serde_json::to_vec(&response).map_err(|_| "invalid provider response")?;
        if encoded.len() > MAX_RESPONSE {
            return Err("provider response too large".into());
        }
        responses.insert(status, encoded);
    }
    let mut denied = identity.clone();
    denied["schema"] = json!("ailig.create-provider-response/0.4");
    denied["receipt"] = Value::Null;
    denied["failure"] = json!("authority_denied");
    let denied = serde_json::to_vec(&denied).map_err(|_| "invalid provider response")?;
    let store = CreateStore::open_with_budget(
        Path::new(root),
        Path::new(state),
        session,
        CreateBudget {
            max_approvals: 1,
            max_content_bytes: 65_536,
        },
    )
    .map_err(|_| "provider store unavailable")?;
    let (approval, actual) = store
        .approve_scoped_program(
            nonce,
            a["target"]["path"].as_str().unwrap(),
            ProgramRequest {
                kernel: &a["kernel"],
                entrypoint: &a["entrypoint"],
                arguments: &arguments,
                limits: &a["limits"],
            },
            Duration::from_millis(ttl),
            a["artifact_sha256"].as_str(),
        )
        .map_err(|_| "provider approval unavailable")?;
    if actual != outcome || approval.intent_sha256() != approved {
        return Err("provider preparation changed".into());
    }
    drop((actual, outcome, arguments, a));
    let mut ready = identity.clone();
    ready["ready"] = json!(true);
    let mut output = io::stdout().lock();
    writeln!(output, "{ready}").map_err(|_| "provider output failed")?;
    output.flush().map_err(|_| "provider output failed")?;
    let mut input = io::stdin().lock();
    let mut result = None;
    for _ in 0..calls {
        let mut line = Vec::new();
        input
            .by_ref()
            .take((MAX_REQUEST + 1) as u64)
            .read_until(b'\n', &mut line)
            .map_err(|_| "provider input failed")?;
        if line.is_empty() {
            return Ok(0);
        }
        if line.len() > MAX_REQUEST || line.last() != Some(&b'\n') {
            return Err("invalid provider frame length".into());
        }
        let request = serde_json::from_slice::<Value>(&line).ok();
        let allowed = request.as_ref().is_some_and(|r| {
            exact(
                r,
                &[
                    "schema",
                    "artifact_sha256",
                    "session",
                    "nonce",
                    "intent_sha256",
                ],
            )
            .is_ok()
                && r["schema"] == "ailig.create-provider-request/0.4"
                && ["artifact_sha256", "session", "nonce", "intent_sha256"]
                    .iter()
                    .all(|key| r[key] == identity[key])
        });
        if allowed && result.is_none() {
            result = Some(match store.apply(&approval).unwrap_or(Outcome::Uncertain) {
                Outcome::Created => "created",
                Outcome::Conflict => "conflict",
                Outcome::Uncertain => "uncertain",
            });
        }
        let encoded = if allowed {
            &responses[result.unwrap()]
        } else {
            &denied
        };
        output
            .write_all(encoded)
            .and_then(|_| output.write_all(b"\n"))
            .and_then(|_| output.flush())
            .map_err(|_| "provider output failed")?;
    }
    // Exhaustion terminates this issuer. It never creates another approval.
    Ok(0)
}
