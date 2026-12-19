//! Clock observations are explicit effects outside the pure structured executor.
use crate::{
    Result, canonical_hash, execute_structured_linked_module_outcome_0_3,
    validate_structured_linked_execution_limits_0_3, validate_structured_linked_module_0_3,
    validate_typed_runtime_value_0_3,
};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::Path,
    sync::{Arc, Mutex},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

const OPS: [&str; 2] = ["clock.monotonic-ns", "clock.unix-ns"];
const FAILURES: [&str; 6] = [
    "authority_denied",
    "revoked",
    "expired",
    "call_budget_exceeded",
    "cancelled",
    "clock_unavailable",
];

pub(crate) fn exact(value: &Value, fields: &[&str]) -> Result<()> {
    if !value
        .as_object()
        .is_some_and(|o| o.len() == fields.len() && fields.iter().all(|k| o.contains_key(*k)))
    {
        return Err("hosted clock members differ".into());
    }
    Ok(())
}
pub(crate) fn hex(value: &str, length: usize) -> bool {
    value.len() == length
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
pub(crate) fn name(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 64
        && value.as_bytes()[0].is_ascii_lowercase()
        && value
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}
pub(crate) fn parameters(artifact: &Value) -> &Vec<Value> {
    let body = artifact["kernel"]["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .find(|b| b["function"] == artifact["entrypoint"])
        .unwrap();
    body["blocks"]
        .as_array()
        .unwrap()
        .iter()
        .find(|b| b["name"] == body["entry_block"])
        .unwrap()["parameters"]
        .as_array()
        .unwrap()
}
pub(crate) fn nodes(artifact: &Value) -> BTreeMap<String, Value> {
    artifact["kernel"]["interface"]["types"]
        .as_array()
        .unwrap()
        .iter()
        .map(|t| {
            (
                t["type_sha256"].as_str().unwrap().to_owned(),
                t["type"].clone(),
            )
        })
        .collect()
}

pub fn validate_artifact(artifact: &Value) -> Result<()> {
    exact(
        artifact,
        &[
            "schema",
            "kernel",
            "entrypoint",
            "bindings",
            "limits",
            "read_only",
            "artifact_sha256",
        ],
    )?;
    if artifact["schema"] != "ailig.hosted-clock-artifact/0.4" || artifact["read_only"] != true {
        return Err("unsupported hosted clock artifact".into());
    }
    validate_structured_linked_module_0_3(&artifact["kernel"])?;
    validate_structured_linked_execution_limits_0_3(&artifact["limits"])?;
    if artifact["kernel"]["interface"]["profile"] != "hosted"
        || !artifact["kernel"]["entrypoints"]
            .as_array()
            .unwrap()
            .contains(&artifact["entrypoint"])
    {
        return Err("hosted clock requires exported hosted kernel".into());
    }
    let bindings = artifact["bindings"]
        .as_array()
        .ok_or("invalid hosted bindings")?;
    if bindings.is_empty() || bindings.len() > 64 || bindings.len() != parameters(artifact).len() {
        return Err("hosted clock binding count differs".into());
    }
    let types = nodes(artifact);
    let mut arguments = 0;
    let mut clocks = 0;
    for (binding, parameter) in bindings.iter().zip(parameters(artifact)) {
        if binding["kind"] == "clock" {
            exact(binding, &["kind", "capability", "operation"])?;
            if !binding["capability"].as_str().is_some_and(name)
                || !binding["operation"]
                    .as_str()
                    .is_some_and(|s| OPS.contains(&s))
            {
                return Err("invalid hosted clock import".into());
            }
            if types[parameter["type_sha256"].as_str().unwrap()]
                != json!({"kind":"primitive","name":"u64"})
            {
                return Err("hosted clock result must be u64".into());
            }
            clocks += 1;
        } else {
            exact(binding, &["kind", "index"])?;
            if binding["kind"] != "argument" || binding["index"].as_u64() != Some(arguments) {
                return Err("hosted arguments must be consecutive".into());
            }
            arguments += 1;
        }
    }
    if clocks == 0 {
        return Err("hosted clock artifact has no clock imports".into());
    }
    let mut unsigned = artifact.clone();
    unsigned.as_object_mut().unwrap().remove("artifact_sha256");
    if artifact["artifact_sha256"] != canonical_hash(&unsigned)? {
        return Err("hosted clock artifact identity mismatch".into());
    }
    Ok(())
}

pub(crate) fn preflight(artifact: &Value, arguments: &Value) -> Result<()> {
    validate_artifact(artifact)?;
    let args = arguments
        .as_array()
        .ok_or("hosted arguments must be an array")?;
    let bindings = artifact["bindings"].as_array().unwrap();
    if args.len() != bindings.iter().filter(|b| b["kind"] == "argument").count() {
        return Err("hosted argument count differs".into());
    }
    let types = nodes(artifact);
    for (binding, parameter) in bindings.iter().zip(parameters(artifact)) {
        if binding["kind"] == "argument" {
            let argument = &args[binding["index"].as_u64().unwrap() as usize];
            exact(argument, &["type_sha256", "value"])?;
            if argument["type_sha256"] != parameter["type_sha256"] {
                return Err("hosted argument type differs".into());
            }
            validate_typed_runtime_value_0_3(
                &argument["value"],
                &types[parameter["type_sha256"].as_str().unwrap()],
            )?;
        }
    }
    Ok(())
}

pub fn replay(
    artifact: &Value,
    arguments: &Value,
    observations: &Value,
    terminal_failure: &Value,
) -> Result<Value> {
    preflight(artifact, arguments)?;
    let imports: Vec<_> = artifact["bindings"]
        .as_array()
        .unwrap()
        .iter()
        .enumerate()
        .filter(|(_, b)| b["kind"] == "clock")
        .collect();
    let observations_array = observations
        .as_array()
        .ok_or("invalid hosted observations")?;
    if observations_array.len() > imports.len() {
        return Err("invalid hosted observations".into());
    }
    let mut epoch: Option<&str> = None;
    let mut previous: Option<u64> = None;
    for (observation, (index, binding)) in observations_array.iter().zip(&imports) {
        exact(
            observation,
            &["binding", "capability", "operation", "epoch", "value"],
        )?;
        if observation["binding"].as_u64() != Some(*index as u64)
            || observation["capability"] != binding["capability"]
            || observation["operation"] != binding["operation"]
        {
            return Err("hosted observation does not match import".into());
        }
        let current_epoch = observation["epoch"]
            .as_str()
            .filter(|s| hex(s, 32))
            .ok_or("invalid hosted clock epoch")?;
        let value = observation["value"]
            .as_u64()
            .ok_or("invalid hosted clock observation")?;
        if epoch.is_some_and(|s| s != current_epoch) {
            return Err("clock observations mix epochs".into());
        }
        epoch = Some(current_epoch);
        if binding["operation"] == "clock.monotonic-ns" {
            if previous.is_some_and(|p| value < p) {
                return Err("monotonic clock regressed".into());
            }
            previous = Some(value);
        }
    }
    if terminal_failure.is_null() {
        if observations_array.len() != imports.len() {
            return Err("missing hosted observations".into());
        }
    } else {
        exact(terminal_failure, &["binding", "code"])?;
        if observations_array.len() == imports.len()
            || terminal_failure["binding"].as_u64()
                != Some(imports[observations_array.len()].0 as u64)
            || !terminal_failure["code"]
                .as_str()
                .is_some_and(|s| FAILURES.contains(&s))
        {
            return Err("invalid hosted terminal failure".into());
        }
    }
    let mut kernel_outcome = Value::Null;
    if terminal_failure.is_null() {
        let observed: BTreeMap<_, _> = observations_array
            .iter()
            .map(|v| (v["binding"].as_u64().unwrap() as usize, v))
            .collect();
        let values: Vec<_> = artifact["bindings"]
            .as_array()
            .unwrap()
            .iter()
            .zip(parameters(artifact))
            .enumerate()
            .map(|(i, (b, p))| {
                if b["kind"] == "argument" {
                    arguments[b["index"].as_u64().unwrap() as usize].clone()
                } else {
                    json!({"type_sha256":p["type_sha256"],"value":observed[&i]["value"]})
                }
            })
            .collect();
        kernel_outcome = execute_structured_linked_module_outcome_0_3(
            &artifact["kernel"],
            &artifact["entrypoint"],
            &json!(values),
            &artifact["limits"],
        )?;
    }
    let mut receipt = json!({"schema":"ailig.hosted-clock-receipt/0.4","artifact_sha256":artifact["artifact_sha256"],
        "arguments":arguments,"observations":observations,"terminal_failure":terminal_failure,
        "status":if kernel_outcome["status"] == "succeeded" {"succeeded"} else {"failed"},
        "kernel_outcome":kernel_outcome,"read_only":false});
    receipt["receipt_sha256"] = json!(canonical_hash(&receipt)?);
    Ok(receipt)
}

pub fn validate_receipt(artifact: &Value, receipt: &Value) -> Result<()> {
    exact(
        receipt,
        &[
            "schema",
            "artifact_sha256",
            "arguments",
            "observations",
            "terminal_failure",
            "kernel_outcome",
            "status",
            "read_only",
            "receipt_sha256",
        ],
    )?;
    if *receipt
        != replay(
            artifact,
            &receipt["arguments"],
            &receipt["observations"],
            &receipt["terminal_failure"],
        )?
    {
        return Err("hosted clock receipt mismatch".into());
    }
    Ok(())
}

struct AuthorityState {
    artifact: String,
    grants: BTreeMap<String, BTreeSet<String>>,
    epoch: String,
    remaining: u64,
    start: Instant,
    ttl: Duration,
    revoked: BTreeSet<String>,
    cancelled: bool,
}
/// Host-owned, process-local authority. No deserialization from program JSON.
#[derive(Clone)]
pub struct ClockAuthority(Arc<Mutex<AuthorityState>>);
impl ClockAuthority {
    pub(crate) fn flow_scope(&self) -> Result<Value> {
        let state = self.0.lock().map_err(|_| "clock authority poisoned")?;
        if state.cancelled || !state.revoked.is_empty() || state.start.elapsed() >= state.ttl {
            return Err("inactive clock grant".into());
        }
        Ok(
            json!({"artifact":state.artifact,"epoch":state.epoch,"calls":state.remaining,
                  "grants":state.grants,"ttl_ms":state.ttl.as_millis()}),
        )
    }
    pub fn new(
        artifact: &str,
        grants: BTreeMap<String, BTreeSet<String>>,
        epoch: &str,
        max_calls: u64,
        ttl_ms: u64,
    ) -> Result<Self> {
        if !hex(artifact, 64)
            || !hex(epoch, 32)
            || max_calls > 64
            || !(1..=60000).contains(&ttl_ms)
            || grants.iter().any(|(k, v)| {
                !name(k) || v.is_empty() || v.iter().any(|s| !OPS.contains(&s.as_str()))
            })
        {
            return Err("invalid host clock authority".into());
        }
        Ok(Self(Arc::new(Mutex::new(AuthorityState {
            artifact: artifact.to_owned(),
            grants,
            epoch: epoch.to_owned(),
            remaining: max_calls,
            start: Instant::now(),
            ttl: Duration::from_millis(ttl_ms),
            revoked: BTreeSet::new(),
            cancelled: false,
        }))))
    }
    pub fn revoke(&self, capability: &str) {
        self.0.lock().unwrap().revoked.insert(capability.to_owned());
    }
    pub fn cancel(&self) {
        self.0.lock().unwrap().cancelled = true;
    }
    fn sample(
        &self,
        artifact: &str,
        binding: &Value,
        index: usize,
    ) -> std::result::Result<Value, &'static str> {
        let mut state = self.0.lock().map_err(|_| "clock_unavailable")?;
        let capability = binding["capability"].as_str().unwrap();
        let operation = binding["operation"].as_str().unwrap();
        if artifact != state.artifact
            || !state
                .grants
                .get(capability)
                .is_some_and(|v| v.contains(operation))
        {
            return Err("authority_denied");
        }
        if state.cancelled {
            return Err("cancelled");
        }
        if state.revoked.contains(capability) {
            return Err("revoked");
        }
        let elapsed = state.start.elapsed();
        if elapsed >= state.ttl {
            return Err("expired");
        }
        if state.remaining == 0 {
            return Err("call_budget_exceeded");
        }
        state.remaining -= 1;
        let ns = if operation == "clock.monotonic-ns" {
            elapsed.as_nanos()
        } else {
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_err(|_| "clock_unavailable")?
                .as_nanos()
        };
        let value = u64::try_from(ns).map_err(|_| "clock_unavailable")?;
        Ok(
            json!({"binding":index,"capability":capability,"operation":operation,"epoch":state.epoch,"value":value}),
        )
    }
}

pub fn execute(artifact: &Value, arguments: &Value, authority: &ClockAuthority) -> Result<Value> {
    preflight(artifact, arguments)?;
    let mut observations = Vec::new();
    let mut failure = Value::Null;
    for (index, binding) in artifact["bindings"].as_array().unwrap().iter().enumerate() {
        if binding["kind"] == "clock" {
            match authority.sample(
                artifact["artifact_sha256"].as_str().unwrap(),
                binding,
                index,
            ) {
                Ok(value) => observations.push(value),
                Err(code) => {
                    failure = json!({"binding":index,"code":code});
                    break;
                }
            }
        }
    }
    replay(artifact, arguments, &json!(observations), &failure)
}

fn read(path: &str) -> Result<Value> {
    let bytes = fs::read(path).map_err(|e| e.to_string())?;
    serde_json::from_slice(&bytes).map_err(|e| e.to_string())
}
pub fn cli(args: &[String]) -> Result<i32> {
    match args {
        [command, path] if command == "check" => { validate_artifact(&read(path)?)?; println!("{{\"valid\":true}}"); }
        [command, path, receipt] if command == "replay" => {
            let value = read(receipt)?; validate_receipt(&read(path)?, &value)?; println!("{value}");
        }
        [command, path, arguments, flag, capability, epoch] if command == "run" && flag == "--allow-clock" => {
            let artifact = read(path)?;
            validate_artifact(&artifact)?;
            let args = if Path::new(arguments).is_file() { read(arguments)? }
                else {serde_json::from_str(arguments).map_err(|e| e.to_string())?};
            let authority = ClockAuthority::new(artifact["artifact_sha256"].as_str().unwrap(),
                BTreeMap::from([(capability.clone(), OPS.into_iter().map(str::to_owned).collect())]), epoch, 64, 5000)?;
            println!("{}", execute(&artifact, &args, &authority)?);
        }
        _ => return Err("usage: ailig hosted-clock check ARTIFACT | replay ARTIFACT RECEIPT | run ARTIFACT ARGUMENTS --allow-clock CAPABILITY EPOCH_HEX32".into()),
    }
    Ok(0)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn authority(max: u64, ttl: u64) -> ClockAuthority {
        ClockAuthority::new(
            &"0".repeat(64),
            BTreeMap::from([("timer".into(), OPS.into_iter().map(str::to_owned).collect())]),
            &"1".repeat(32),
            max,
            ttl,
        )
        .unwrap()
    }
    fn binding() -> Value {
        json!({"capability":"timer","operation":"clock.monotonic-ns"})
    }
    #[test]
    fn authority_is_bound_revocable_cancellable_and_finite() {
        let a = authority(1, 5000);
        assert_eq!(
            Err("authority_denied"),
            a.sample(&"2".repeat(64), &binding(), 0)
        );
        assert!(a.sample(&"0".repeat(64), &binding(), 0).is_ok());
        assert_eq!(
            Err("call_budget_exceeded"),
            a.sample(&"0".repeat(64), &binding(), 0)
        );
        let a = authority(1, 5000);
        a.revoke("timer");
        assert_eq!(Err("revoked"), a.sample(&"0".repeat(64), &binding(), 0));
        let a = authority(1, 5000);
        a.cancel();
        assert_eq!(Err("cancelled"), a.sample(&"0".repeat(64), &binding(), 0));
        let a = authority(1, 1);
        std::thread::sleep(Duration::from_millis(10));
        assert_eq!(Err("expired"), a.sample(&"0".repeat(64), &binding(), 0));
    }
    #[test]
    fn concurrent_clones_cannot_overspend_the_shared_budget() {
        let a = authority(4, 60000);
        let threads: Vec<_> = (0..32)
            .map(|_| {
                let a = a.clone();
                std::thread::spawn(move || a.sample(&"0".repeat(64), &binding(), 0).is_ok())
            })
            .collect();
        assert_eq!(
            4,
            threads
                .into_iter()
                .map(|t| u32::from(t.join().unwrap()))
                .sum::<u32>()
        );
    }
}
