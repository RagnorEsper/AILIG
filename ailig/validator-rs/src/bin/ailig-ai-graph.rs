//! Internal bounded graph worker for the experimental workspace SDK.
use ailig_validator::ai_typed_patch_0_4 as graph;
use serde::Deserialize;
use serde_json::{Value, json};
use std::io::{self, Read};

const SCHEMA: &str = "ailig.ai-graph/0.1";
const LIMIT: u64 = 131072;

#[derive(Deserialize)]
#[serde(tag = "operation", deny_unknown_fields)]
enum Request {
    #[serde(rename = "inspect")]
    Inspect { schema: String, source: String },
    #[serde(rename = "propose")]
    Propose {
        schema: String,
        source: String,
        base: String,
        replacements: Value,
        allowed: Value,
    },
    #[serde(rename = "validate")]
    Validate {
        schema: String,
        source: String,
        patch: Value,
        allowed: Value,
    },
}

fn failure(status: &str, diagnostic: &str) -> Value {
    json!({"schema": SCHEMA, "status": status, "diagnostic": diagnostic})
}

fn run(input: &[u8]) -> Value {
    if input.len() > LIMIT as usize {
        return failure("invalid", "input exceeds limit");
    }
    let request: Request = match serde_json::from_slice(input) {
        Ok(request) => request,
        Err(_) => return failure("invalid", "invalid request"),
    };
    let (schema, source) = match &request {
        Request::Inspect { schema, source }
        | Request::Propose { schema, source, .. }
        | Request::Validate { schema, source, .. } => (schema, source),
    };
    if schema != SCHEMA || source.len() > 65536 {
        return failure("invalid", "invalid schema or source size");
    }
    if !source.lines().any(|line| line.trim() == "profile pure") {
        return failure("denied", "only pure structured modules are supported");
    }
    let snapshot = match graph::build_snapshot(source, "workspace.ailig") {
        Ok(snapshot) => snapshot,
        Err(_) => return failure("invalid", "structured source rejected"),
    };
    let nodes = match snapshot["nodes"].as_array() {
        Some(nodes) if nodes.len() <= 256 => nodes,
        _ => return failure("quota_exceeded", "node limit exceeded"),
    };
    if nodes.iter().any(|node| {
        node["cir"]["effects"]
            .as_array()
            .is_none_or(|effects| !effects.is_empty())
    }) {
        return failure("denied", "effectful nodes are not supported");
    }
    match request {
        Request::Inspect { .. } => {
            let rows = nodes
                .iter()
                .map(|n| {
                    json!({"node_id":n["node_id"],
                "revision_sha256":n["revision_sha256"], "function":n["function"],
                "block":n["block"], "operation":n["operation"], "statement":n["statement"]})
                })
                .collect::<Vec<_>>();
            json!({"schema":SCHEMA,"status":"success","snapshot_sha256":snapshot["snapshot_sha256"],"nodes":rows})
        }
        Request::Propose {
            base,
            replacements,
            allowed,
            ..
        } => {
            if snapshot["snapshot_sha256"] != base {
                return failure("conflict", "stale base");
            }
            let patch = match graph::build_patch(&snapshot, &replacements) {
                Ok(patch) => patch,
                Err(_) => return failure("invalid", "invalid patch proposal"),
            };
            match graph::apply(&snapshot, &patch, &allowed) {
                Ok(_) => json!({"schema":SCHEMA,"status":"success","patch":patch}),
                Err(_) => failure("denied", "patch outside scope or structurally invalid"),
            }
        }
        Request::Validate { patch, allowed, .. } => {
            if patch["base_snapshot_sha256"] != snapshot["snapshot_sha256"] {
                return failure("conflict", "stale base");
            }
            match graph::apply(&snapshot, &patch, &allowed) {
                Ok(result) => {
                    json!({"schema":SCHEMA,"status":"success","source":result["snapshot"]["source"],
                    "snapshot_sha256":result["snapshot"]["snapshot_sha256"],"receipt":result["receipt"]})
                }
                Err(_) => failure("denied", "patch outside scope or structurally invalid"),
            }
        }
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().take(LIMIT + 1).read_to_end(&mut input)?;
    let output = run(&input).to_string();
    if output.len() + 1 > 65536 {
        println!("{}", failure("quota_exceeded", "output exceeds limit"));
    } else {
        println!("{output}");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_unknown_operations_and_non_pure_source() {
        for request in [
            json!({"schema":SCHEMA,"operation":"commit","source":""}),
            json!({"schema":SCHEMA,"operation":"inspect","source":"profile freestanding"}),
            json!({"schema":"wrong","operation":"inspect","source":"profile pure"}),
        ] {
            assert_ne!(run(request.to_string().as_bytes())["status"], "success");
        }
        assert_eq!(run(&vec![b' '; LIMIT as usize + 1])["status"], "invalid");
    }
}
