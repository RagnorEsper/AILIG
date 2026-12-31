//! Experimental read-only JSON adapter for AI clients.
use ailig_validator::{API_VERSION, ArtifactKind, compile_g, validate_artifact};
use serde::Deserialize;
use serde_json::{Value, json};
use std::io::{self, Read};

const VERSION: &str = "ailig.ai-sdk/0.1";
const MAX_BYTES: usize = 65536;

#[derive(Deserialize)]
#[serde(tag = "operation", deny_unknown_fields)]
enum Operation {
    #[serde(rename = "capabilities")]
    Capabilities { schema: String },
    #[serde(rename = "check")]
    Check { schema: String, source: String },
}

fn error(status: &str, message: &str) -> Value {
    json!({"schema": VERSION, "status": status, "diagnostic": message})
}

fn handle(input: &[u8]) -> Value {
    if input.len() > MAX_BYTES {
        return error("invalid", "request exceeds byte limit");
    }
    let request: Operation = match serde_json::from_slice(input) {
        Ok(value) => value,
        Err(_) => return error("invalid", "invalid or unsupported request"),
    };
    match request {
        Operation::Capabilities { schema } => {
            if schema != VERSION {
                return error("invalid", "unsupported schema");
            }
            json!({"schema": VERSION, "status": "success", "core_api": API_VERSION,
                "operations": ["capabilities", "check"], "source_profile": "minimal AILIG-G 0.1",
                "max_request_bytes": MAX_BYTES, "execution": false, "mutation": false})
        }
        Operation::Check { schema, source } => {
            if schema != VERSION {
                return error("invalid", "unsupported schema");
            }
            let module = match compile_g(&source, "sdk-input") {
                Ok(module) => module,
                Err(_) => return error("invalid", "source compilation failed"),
            };
            match validate_artifact(ArtifactKind::Module, &module) {
                Ok(receipt) => json!({"schema": VERSION, "status": "success",
                    "core_api": receipt.api, "canonical_sha256": receipt.canonical_sha256}),
                Err(_) => error("invalid", "artifact validation failed"),
            }
        }
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().take((MAX_BYTES + 1) as u64).read_to_end(&mut input)?;
    println!("{}", handle(&input));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn known_core_hash() {
        let source = "ailig 0.1\nmodule tests.api\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";
        let request = json!({"schema": VERSION, "operation": "check", "source": source});
        let response = handle(request.to_string().as_bytes());
        assert_eq!(response["status"], "success");
        assert_eq!(response["canonical_sha256"],
            "e0d2820031cae05b86c98bcf4d5bcc7fdd1ee6468ac803a554ea925c01690943");
    }

    #[test]
    fn rejects_invalid_requests() {
        for request in [
            r#"{"schema":"ailig.ai-sdk/0.1","operation":"execute"}"#,
            r#"{"schema":"wrong","operation":"capabilities"}"#,
            r#"{"schema":"ailig.ai-sdk/0.1","operation":"capabilities","extra":true}"#,
            r#"{"schema":"ailig.ai-sdk/0.1","operation":"check","source":"invalid"}"#,
        ] {
            assert_eq!(handle(request.as_bytes())["status"], "invalid");
        }
        assert_eq!(handle(&vec![b' '; MAX_BYTES + 1])["status"], "invalid");
    }

    #[test]
    fn capabilities_are_read_only() {
        let response = handle(br#"{"schema":"ailig.ai-sdk/0.1","operation":"capabilities"}"#);
        assert_eq!(response["status"], "success");
        assert_eq!(response["execution"], false);
        assert_eq!(response["mutation"], false);
    }
}
