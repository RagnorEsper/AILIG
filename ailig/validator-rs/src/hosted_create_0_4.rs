//! Explicit host-approved create-new wrapper; replay never performs filesystem I/O.
use crate::hosted_clock_0_4::{exact, hex, name, nodes, parameters};
use crate::hosted_create_store_0_4::{CreateStore, Outcome, ProgramRequest};
use crate::{Result, canonical_hash};
use serde_json::{Value, json};
use std::{fs, path::Path, time::Duration};

pub fn validate_artifact(a: &Value) -> Result<()> {
    exact(
        a,
        &[
            "schema",
            "kernel",
            "entrypoint",
            "target",
            "limits",
            "read_only",
            "artifact_sha256",
        ],
    )?;
    if a["schema"] != "ailig.hosted-create-artifact/0.4" || a["read_only"] != true {
        return Err("invalid create artifact".into());
    }
    crate::validate_structured_linked_module_0_3(&a["kernel"])?;
    crate::validate_structured_linked_execution_limits_0_3(&a["limits"])?;
    if a["kernel"]["interface"]["profile"] != "pure"
        || !a["entrypoint"].is_string()
        || !a["kernel"]["entrypoints"]
            .as_array()
            .unwrap()
            .contains(&a["entrypoint"])
    {
        return Err("create requires exported pure kernel".into());
    }
    let target = &a["target"];
    exact(target, &["capability", "path", "max_bytes"])?;
    if !target["capability"].as_str().is_some_and(name)
        || !target["path"]
            .as_str()
            .is_some_and(|p| crate::hosted_file_0_4::safe_path(p) && !p.contains('/'))
        || !target["max_bytes"].as_u64().is_some_and(|n| n <= 1_048_576)
    {
        return Err("invalid create target".into());
    }
    let types = nodes(a);
    let function = a["kernel"]["interface"]["functions"]
        .as_array()
        .unwrap()
        .iter()
        .find(|f| f["name"] == a["entrypoint"])
        .unwrap();
    if types[function["type_sha256"].as_str().unwrap()]["result"]
        != json!({"kind":"bytes","max_bytes":target["max_bytes"]})
    {
        return Err("create result must match bounded bytes target".into());
    }
    let mut unsigned = a.clone();
    unsigned.as_object_mut().unwrap().remove("artifact_sha256");
    if a["artifact_sha256"] != canonical_hash(&unsigned)? {
        return Err("create artifact identity mismatch".into());
    }
    Ok(())
}

pub fn prepare(a: &Value, arguments: &Value) -> Result<Value> {
    validate_artifact(a)?;
    let args = arguments.as_array().ok_or("invalid create arguments")?;
    let types = nodes(a);
    let params = parameters(a);
    if args.len() != params.len() {
        return Err("create argument count differs".into());
    }
    for (arg, p) in args.iter().zip(params) {
        exact(arg, &["type_sha256", "value"])?;
        if arg["type_sha256"] != p["type_sha256"] {
            return Err("create argument type differs".into());
        }
        crate::validate_typed_runtime_value_0_3(
            &arg["value"],
            &types[p["type_sha256"].as_str().unwrap()],
        )?;
    }
    crate::execute_structured_linked_module_outcome_0_3(
        &a["kernel"],
        &a["entrypoint"],
        arguments,
        &a["limits"],
    )
}

pub(crate) fn intent(
    a: &Value,
    arguments: &Value,
    outcome: &Value,
    session: &str,
    nonce: &str,
) -> Result<String> {
    let bytes = crate::bounded_executor_0_3::decode(&outcome["receipt"]["result"]["value"])?;
    canonical_hash(
        &json!({"session":session,"nonce":nonce,"path":a["target"]["path"],"bytes":bytes,
        "context":{"kind":"pure-program-output","artifact_sha256":a["artifact_sha256"],
            "kernel_sha256":canonical_hash(&a["kernel"])?,"entrypoint":a["entrypoint"],
            "arguments_sha256":canonical_hash(arguments)?,"limits_sha256":canonical_hash(&a["limits"])?,
            "outcome_sha256":outcome["outcome_sha256"]}}),
    )
}

pub fn replay(
    a: &Value,
    arguments: &Value,
    session: &str,
    nonce: &str,
    status: &str,
) -> Result<Value> {
    if !hex(session, 32) || !hex(nonce, 32) {
        return Err("invalid create session/nonce".into());
    }
    let outcome = prepare(a, arguments)?;
    receipt_from_prepared(a, arguments, session, nonce, status, &outcome)
}

pub(crate) fn receipt_from_prepared(
    a: &Value,
    arguments: &Value,
    session: &str,
    nonce: &str,
    status: &str,
    outcome: &Value,
) -> Result<Value> {
    let failed = outcome["status"] != "succeeded";
    if (failed && status != "kernel_failed")
        || (!failed && !["created", "conflict", "uncertain"].contains(&status))
    {
        return Err("create status inconsistent with kernel".into());
    }
    let identity = if failed {
        Value::Null
    } else {
        json!(intent(a, arguments, outcome, session, nonce)?)
    };
    let mut value = json!({"schema":"ailig.hosted-create-receipt/0.4","artifact_sha256":a["artifact_sha256"],
        "arguments":arguments,"session":session,"nonce":nonce,"status":status,
        "intent_sha256":identity,"kernel_outcome":outcome,"read_only":false});
    value["receipt_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}

pub fn validate_receipt(a: &Value, r: &Value) -> Result<()> {
    exact(
        r,
        &[
            "schema",
            "artifact_sha256",
            "arguments",
            "session",
            "nonce",
            "status",
            "intent_sha256",
            "kernel_outcome",
            "read_only",
            "receipt_sha256",
        ],
    )?;
    let expected = replay(
        a,
        &r["arguments"],
        r["session"].as_str().ok_or("invalid create session")?,
        r["nonce"].as_str().ok_or("invalid create nonce")?,
        r["status"].as_str().ok_or("invalid create status")?,
    )?;
    if &expected != r {
        return Err("create receipt mismatch".into());
    }
    Ok(())
}

fn read(path: &str) -> Result<Value> {
    serde_json::from_slice(&fs::read(path).map_err(|_| "cannot read create input")?)
        .map_err(|_| "invalid create JSON".into())
}

pub fn cli(args: &[String]) -> Result<i32> {
    match args {
        [cmd, rest @ ..] if cmd=="serve-approved" => return crate::hosted_create_provider_0_4::cli(rest),
        [cmd,path] if cmd=="check"=> {validate_artifact(&read(path)?)?;println!("{{\"valid\":true}}");}
        [cmd,path,receipt] if cmd=="replay"=> {let a=read(path)?;let r=read(receipt)?;validate_receipt(&a,&r)?;println!("{r}");}
        [cmd,path,arguments,flag,cap,root,state,session,nonce] if cmd=="run" && flag=="--approve-create"=> {
            let a=read(path)?;let arguments=read(arguments)?;
            let outcome=prepare(&a,&arguments)?;
            if !hex(session,32)||!hex(nonce,32)||a["target"]["capability"]!=cap.as_str()
                || !Path::new(root).is_absolute() || !Path::new(state).is_absolute() {
                return Err("invalid explicit create authority".into());
            }
            let status=if outcome["status"]!="succeeded" {"kernel_failed"} else {
                let store=CreateStore::open(Path::new(root),Path::new(state),session).map_err(|_|"create store unavailable")?;
                let (approval,actual)=store.approve_scoped_program(nonce,a["target"]["path"].as_str().unwrap(),
                    ProgramRequest {kernel:&a["kernel"],entrypoint:&a["entrypoint"],arguments:&arguments,limits:&a["limits"]},
                    Duration::from_secs(60),a["artifact_sha256"].as_str()).map_err(|_|"create approval unavailable")?;
                if actual!=outcome || approval.intent_sha256()!=intent(&a,&arguments,&outcome,session,nonce)? {
                    return Err("create preparation changed".into());
                }
                match store.apply(&approval).unwrap_or(Outcome::Uncertain) {
                    Outcome::Created=>"created",Outcome::Conflict=>"conflict",Outcome::Uncertain=>"uncertain",
                }
            };
            println!("{}",replay(&a,&arguments,session,nonce,status)?);
        }
        _=>return Err("usage: ailig hosted-create check ARTIFACT | replay ARTIFACT RECEIPT | run ARTIFACT ARGS_FILE --approve-create CAP ROOT PRIVATE_STATE SESSION_HEX32 NONCE_HEX32".into()),
    }
    Ok(0)
}
