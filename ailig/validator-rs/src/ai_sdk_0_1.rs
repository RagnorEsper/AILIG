//! Experimental read-only JSON adapter for AI clients.
use crate::{API_VERSION, ArtifactKind, compile_g, validate_artifact};
use serde::Deserialize;
use serde_json::{Value, json};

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

/// Discover the operations available through the experimental SDK.
pub fn capabilities() -> Value {
    handle(
        json!({"schema": VERSION, "operation": "capabilities"})
            .to_string()
            .as_bytes(),
    )
}

/// Validate source under the same request limit as the JSON transport.
pub fn check(source: &str) -> Value {
    handle(
        json!({"schema": VERSION, "operation": "check", "source": source})
            .to_string()
            .as_bytes(),
    )
}

/// Handle one bounded JSON request without executing code or modifying files.
pub fn handle(input: &[u8]) -> Value {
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
                Err(diagnostic) => {
                    return json!({"schema": VERSION, "status": "invalid",
                    "diagnostic": "source compilation failed", "details": diagnostic.as_value()});
                }
            };
            match validate_artifact(ArtifactKind::Module, &module) {
                Ok(receipt) => json!({"schema": VERSION, "status": "success",
                    "core_api": receipt.api, "canonical_sha256": receipt.canonical_sha256}),
                Err(_) => error("invalid", "artifact validation failed"),
            }
        }
    }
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
        let module = compile_g(source, "sdk-input").unwrap();
        let receipt = validate_artifact(ArtifactKind::Module, &module).unwrap();
        assert_eq!(response["canonical_sha256"], receipt.canonical_sha256);
        // Provenance is part of the canonical identity.
        let other = compile_g(source, "external-test").unwrap();
        assert_ne!(module, other);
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
