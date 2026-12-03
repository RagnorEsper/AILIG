//! Experimental finite epochs with resumable pure state and no lifetime fuel.
use crate::{
    Result, canonical_hash, execute_structured_conditional_loop_plan_0_4,
    validate_structured_conditional_loop_plan_0_4, validate_typed_runtime_value_0_3,
};
use serde_json::{Value, json};
use std::collections::BTreeSet;
use std::io::Read;

pub(crate) fn read_input(path: &std::path::Path, limit: u64) -> Result<Value> {
    let mut bytes = Vec::new();
    std::fs::File::open(path)
        .map_err(|e| e.to_string())?
        .take(limit + 1)
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    if bytes.len() as u64 > limit {
        return Err("epoch input limit exceeded".into());
    }
    serde_json::from_slice(&bytes).map_err(|e| e.to_string())
}

fn seal(mut value: Value, key: &str) -> Result<Value> {
    value[key] = Value::String(canonical_hash(&value)?);
    Ok(value)
}
fn hex(value: &Value) -> bool {
    value.as_str().is_some_and(|s| {
        s.len() == 64
            && s.bytes()
                .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
    })
}
fn validate_arguments(program: &Value, arguments: &Value) -> Result<()> {
    let module = &program["module"];
    let body = module["bodies"]
        .as_array()
        .unwrap()
        .iter()
        .find(|b| b["function"] == program["step"])
        .unwrap();
    let parameters = body["blocks"]
        .as_array()
        .unwrap()
        .iter()
        .find(|b| b["name"] == body["entry_block"])
        .unwrap()["parameters"]
        .as_array()
        .unwrap();
    let args = arguments.as_array().ok_or("epoch arguments differ")?;
    if args.len() != parameters.len() {
        return Err("epoch arguments differ".into());
    }
    if arguments.to_string().len() > 65536 {
        return Err("epoch arguments exceed policy".into());
    }
    for (arg, param) in args.iter().zip(parameters) {
        let object = arg.as_object().ok_or("epoch argument type differs")?;
        if object.len() != 2
            || !object.contains_key("value")
            || !object.contains_key("type_sha256")
            || arg["type_sha256"] != param["type_sha256"]
        {
            return Err("epoch argument type differs".into());
        }
        let ty = module["interface"]["types"]
            .as_array()
            .unwrap()
            .iter()
            .find(|t| t["type_sha256"] == param["type_sha256"])
            .unwrap();
        validate_typed_runtime_value_0_3(&arg["value"], &ty["type"])?;
    }
    Ok(())
}
fn validate_program(program: &Value) -> Result<()> {
    validate_structured_conditional_loop_plan_0_4(program)?;
    let interface = &program["module"]["interface"];
    if !matches!(
        interface["profile"].as_str(),
        Some("pure" | "hosted" | "systems" | "freestanding")
    ) {
        return Err("unsupported epoch profile".into());
    }
    for declaration in interface["functions"].as_array().unwrap() {
        let signature = &interface["types"]
            .as_array()
            .unwrap()
            .iter()
            .find(|t| t["type_sha256"] == declaration["type_sha256"])
            .unwrap()["type"];
        if signature["effects"] != json!([]) || signature["abi"] != "ailig" {
            return Err("epoch requires effect-free AILIG value functions".into());
        }
    }
    if program["max_iterations"].as_u64().unwrap() > 64 {
        return Err("epoch fuel exceeds 64".into());
    }
    for (key, cap) in [
        ("max_call_depth", 16),
        ("max_operations", 10000),
        ("max_trace_entries", 10000),
        ("max_argument_bytes", 65536),
        ("max_live_value_bytes", 65536),
    ] {
        if program["limits"][key].as_u64().unwrap() > cap {
            return Err("epoch limits exceed policy".into());
        }
    }
    if program["limits"]["max_trace_entries"].as_u64().unwrap()
        * program["limits"]["max_live_value_bytes"].as_u64().unwrap()
        > 1048576
    {
        return Err("epoch trace/live product exceeds policy".into());
    }
    if (2 * program["max_iterations"].as_u64().unwrap() + 1)
        * program["limits"]["max_operations"].as_u64().unwrap()
        > 1000000
    {
        return Err("epoch operation product exceeds policy".into());
    }
    if program.to_string().len() > 1048576 {
        return Err("epoch program exceeds policy".into());
    }
    validate_arguments(program, &program["arguments"])
}
fn checkpoint(program: &Value, args: &Value, parent: Value, terminal: bool) -> Result<Value> {
    validate_arguments(program, args)?;
    seal(
        json!({"schema":"ailig.loop-checkpoint/0.4","program_sha256":program["plan_sha256"],
        "arguments":args,"parent_checkpoint_sha256":parent,"terminal":terminal,"read_only":true}),
        "checkpoint_sha256",
    )
}
pub fn start(program: &Value) -> Result<Value> {
    validate_program(program)?;
    checkpoint(program, &program["arguments"], Value::Null, false)
}
fn validate_checkpoint(program: &Value, current: &Value, expected: &str) -> Result<()> {
    validate_program(program)?;
    let fields = current.as_object().ok_or("checkpoint members differ")?;
    let required = BTreeSet::from([
        "schema",
        "program_sha256",
        "arguments",
        "parent_checkpoint_sha256",
        "terminal",
        "read_only",
        "checkpoint_sha256",
    ]);
    if fields.keys().map(String::as_str).collect::<BTreeSet<_>>() != required {
        return Err("checkpoint members differ".into());
    }
    if current["schema"] != "ailig.loop-checkpoint/0.4"
        || current["read_only"] != true
        || !current["terminal"].is_boolean()
    {
        return Err("unsupported checkpoint".into());
    }
    if !hex(&json!(expected)) {
        return Err("checkpoint anchor required".into());
    }
    if current["program_sha256"] != program["plan_sha256"] {
        return Err("foreign checkpoint program".into());
    }
    let mut unsigned = current.clone();
    unsigned
        .as_object_mut()
        .unwrap()
        .remove("checkpoint_sha256");
    if current["checkpoint_sha256"] != expected || canonical_hash(&unsigned)? != expected {
        return Err("checkpoint identity mismatch".into());
    }
    let parent = &current["parent_checkpoint_sha256"];
    if !parent.is_null() && !hex(parent) {
        return Err("invalid checkpoint parent".into());
    }
    if parent.is_null()
        && (current["arguments"] != program["arguments"] || current["terminal"] != false)
    {
        return Err("invalid initial checkpoint".into());
    }
    validate_arguments(program, &current["arguments"])
}
pub fn execute(program: &Value, current: &Value, expected: &str, cancel: bool) -> Result<Value> {
    validate_checkpoint(program, current, expected)?;
    if current["terminal"] == true {
        return Err("checkpoint is terminal".into());
    }
    let (status, args, steps, execution) = if cancel {
        (
            "cancelled",
            current["arguments"].clone(),
            json!(0),
            Value::Null,
        )
    } else {
        let mut plan = program.clone();
        plan.as_object_mut().unwrap().remove("plan_sha256");
        plan["arguments"] = current["arguments"].clone();
        let plan = seal(plan, "plan_sha256")?;
        let outcome = execute_structured_conditional_loop_plan_0_4(&plan)?;
        (
            if outcome["status"] == "completed" {
                "completed"
            } else {
                "yielded"
            },
            outcome["final_arguments"].clone(),
            outcome["fuel_consumed"].clone(),
            outcome["execution_sha256"].clone(),
        )
    };
    let next = checkpoint(program, &args, json!(expected), status != "yielded")?;
    seal(
        json!({"schema":"ailig.loop-epoch-outcome/0.4","program_sha256":program["plan_sha256"],
        "input_checkpoint_sha256":expected,"status":status,"steps":steps,"loop_execution_sha256":execution,
        "checkpoint":next,"read_only":true}),
        "epoch_sha256",
    )
}
