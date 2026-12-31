//! Internal pure execution worker. Resource enforcement is provided by the SDK supervisor.
use ailig_validator::{ArtifactKind, compile_g, execute_pure, validate_artifact};
use serde::Deserialize;
use serde_json::{Value, json};
use std::io::{self, Read};

const SCHEMA: &str = "ailig.ai-execution/0.1";
const MAX_INPUT: u64 = 65536;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    schema: String,
    source: String,
    max_operations: usize,
    max_output_bytes: usize,
}

fn failure(status: &str, message: &str) -> Value {
    json!({"schema": SCHEMA, "status": status, "diagnostic": message})
}

fn run_inner(input: &[u8]) -> Value {
    if input.len() > MAX_INPUT as usize {
        return failure("invalid", "input exceeds limit");
    }
    let request: Request = match serde_json::from_slice(input) {
        Ok(request) => request,
        Err(_) => return failure("invalid", "invalid request"),
    };
    if request.schema != SCHEMA
        || !(1..=256).contains(&request.max_operations)
        || !(256..=65536).contains(&request.max_output_bytes)
    {
        return failure("invalid", "invalid schema or limits");
    }
    let module = match compile_g(&request.source, "sdk-input") {
        Ok(module) => module,
        Err(diagnostic) => {
            return json!({"schema": SCHEMA, "status": "invalid",
            "details": diagnostic.as_value()});
        }
    };
    if module["profile"] != "pure" || validate_artifact(ArtifactKind::Module, &module).is_err() {
        return failure("invalid", "only validated pure modules are supported");
    }
    if module["operations"]
        .as_array()
        .is_none_or(|ops| ops.len() > request.max_operations)
    {
        return failure("quota_exceeded", "operation limit exceeded");
    }
    match execute_pure(&module, None) {
        Ok(receipt) => json!({"schema": SCHEMA, "status": "success", "receipt": receipt.document}),
        Err(_) => failure("execution_error", "pure execution failed"),
    }
}

fn run(input: &[u8]) -> Value {
    let limit = if input.len() <= MAX_INPUT as usize {
        serde_json::from_slice::<Request>(input)
            .ok()
            .map(|r| r.max_output_bytes)
            .filter(|n| (256..=65536).contains(n))
            .unwrap_or(256)
    } else {
        256
    };
    let result = run_inner(input);
    if serde_json::to_vec(&result).map_or(true, |bytes| bytes.len() + 1 > limit) {
        return failure("quota_exceeded", "output limit exceeded");
    }
    result
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().take(MAX_INPUT + 1).read_to_end(&mut input)?;
    println!("{}", run(&input));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    const SOURCE: &str =
        "ailig 0.1\nmodule tests.runner\nprofile pure\nlet answer:i32 = 42\nreturn answer\n";

    #[test]
    fn executes_and_enforces_limits() {
        let mut request = json!({"schema": SCHEMA, "source": SOURCE, "max_operations": 8, "max_output_bytes": 4096});
        let invoke = |r: &Value| run(r.to_string().as_bytes());
        assert_eq!(invoke(&request)["receipt"]["result"]["value"], 42);
        request["max_operations"] = json!(1);
        assert_eq!(invoke(&request)["status"], "quota_exceeded");
        request["max_operations"] = json!(999);
        assert_eq!(invoke(&request)["status"], "invalid");
        request["max_operations"] = json!(8);
        request["source"] = json!("bad");
        assert_eq!(invoke(&request)["status"], "invalid");
    }
}
