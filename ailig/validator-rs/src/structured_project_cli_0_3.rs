//! Explicit CLI for immutable, single-source structured projects.
use crate::{
    Result, build_structured_project_0_3, build_structured_project_manifest_0_3,
    build_structured_runtime_artifact_0_3, canonical_hash, execute_structured_runtime_artifact_0_3,
    format_g_structured_0_3, run_structured_project_tests_0_3,
    validate_structured_project_manifest_0_3,
};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    fs,
    path::{Path, PathBuf},
};

fn read_json(path: &Path) -> Result<Value> {
    let bytes = fs::read(path).map_err(|error| format!("{}: {error}", path.display()))?;
    serde_json::from_slice(&bytes).map_err(|error| error.to_string())
}

fn write_json(path: &Path, value: &Value) -> Result<()> {
    let mut bytes = serde_json::to_vec_pretty(value).map_err(|error| error.to_string())?;
    bytes.push(b'\n');
    crate::content_store::atomic_write(path, &bytes).map_err(|error| error.to_string())
}

fn source_path(root: &Path, manifest: &Value) -> Result<PathBuf> {
    let relative = manifest["source_path"]
        .as_str()
        .ok_or("invalid source path")?;
    // Portable project paths; not an OS capability boundary against concurrent changes.
    if relative.split('/').any(|part| {
        let stem = part.split('.').next().unwrap_or("").to_ascii_lowercase();
        let device = matches!(stem.as_str(), "con" | "prn" | "aux" | "nul")
            || (stem.len() == 4
                && (stem.starts_with("com") || stem.starts_with("lpt"))
                && matches!(stem.as_bytes()[3], b'1'..=b'9'));
        part.is_empty()
            || part == "."
            || part == ".."
            || device
            || part.ends_with(['.', ' '])
            || part
                .chars()
                .any(|c| c.is_control() || "<>:\"|?*\\".contains(c))
    }) {
        return Err("structured source must have a safe relative path".into());
    }
    let root = root.canonicalize().map_err(|error| error.to_string())?;
    let path = root
        .join(relative)
        .canonicalize()
        .map_err(|error| error.to_string())?;
    if !path.starts_with(&root) {
        return Err("structured source leaves project directory".into());
    }
    Ok(path)
}

fn load(root: &Path) -> Result<(Value, String)> {
    let manifest = read_json(&root.join("ailig-project.json"))?;
    validate_structured_project_manifest_0_3(&manifest)?;
    let text =
        fs::read_to_string(source_path(root, &manifest)?).map_err(|error| error.to_string())?;
    Ok((manifest, text))
}

fn create(root: &Path) -> Result<i32> {
    if root.exists() {
        return Err("structured project directory already exists".into());
    }
    let text = "ailig 0.3\nmodule structured.app\nprofile pure\nexport fn main() -> i64\n  block entry()\n    let answer:i64 = 42\n    return answer\nend\n";
    let mut limits = json!({"schema":"ailig.structured-linked-execution-limits/0.3",
        "max_call_depth":64,"max_operations":100000,"max_trace_entries":100000,
        "max_argument_bytes":1048576,"max_live_value_bytes":4194304,"read_only":true});
    limits["limits_sha256"] = json!(canonical_hash(&limits)?);
    let manifest = build_structured_project_manifest_0_3(
        "structured-app",
        "src/main.ailig",
        &format!("{:x}", Sha256::digest(text.as_bytes())),
        "main",
        &limits,
        &json!([{"name":"returns_42","arguments":[],
            "expected":{"status":"succeeded","value":42}}]),
    )?;
    let build = build_structured_project_0_3(&manifest, text)?;
    if run_structured_project_tests_0_3(&build, &manifest)?["passed"] != true {
        return Err("structured project template failed its test".into());
    }
    // create_dir provides exclusive ownership; never overwrite an existing directory.
    fs::create_dir(root).map_err(|error| error.to_string())?;
    fs::create_dir(root.join("src")).map_err(|error| error.to_string())?;
    fs::write(root.join("src/main.ailig"), text).map_err(|error| error.to_string())?;
    write_json(&root.join("ailig-project.json"), &manifest)?;
    println!(
        "{}",
        json!({"created":true,"manifest_sha256":manifest["manifest_sha256"]})
    );
    Ok(0)
}

pub fn run(args: &[String]) -> Result<i32> {
    let (command, path, arguments) = match args {
        [command, path] if ["new", "check", "build", "test", "seal", "fmt"].contains(&command.as_str()) =>
            (command.as_str(), path.as_str(), None),
        [command, flag, path] if command == "fmt" && flag == "--check" => ("fmt-check", path.as_str(), None),
        [command, path, arguments] if command == "run" =>
            (command.as_str(), path.as_str(), Some(arguments.as_str())),
        _ => return Err("usage: ailig structured new|check|build|test|seal|fmt PROJECT | ailig structured fmt --check PROJECT | ailig structured run PROJECT ARGUMENTS_JSON_OR_FILE".into()),
    };
    let root = Path::new(path);
    if command == "new" {
        return create(root);
    }
    let (mut manifest, text) = load(root)?;
    if command == "fmt" || command == "fmt-check" {
        let formatted = format_g_structured_0_3(&text).map_err(|error| error.to_string())?;
        let changed = formatted != text;
        if command == "fmt" && changed {
            crate::content_store::atomic_write(
                &source_path(root, &manifest)?,
                formatted.as_bytes(),
            )
            .map_err(|error| error.to_string())?;
        }
        let resulting = if command == "fmt" {
            formatted.as_bytes()
        } else {
            text.as_bytes()
        };
        let requires_seal = manifest["source_sha256"] != format!("{:x}", Sha256::digest(resulting));
        println!(
            "{}",
            json!({"changed":changed,"checked":command=="fmt-check","requires_seal":requires_seal})
        );
        return Ok(if command == "fmt-check" && changed {
            1
        } else {
            0
        });
    }
    if command == "seal" {
        manifest = build_structured_project_manifest_0_3(
            manifest["name"].as_str().unwrap(),
            manifest["source_path"].as_str().unwrap(),
            &format!("{:x}", Sha256::digest(text.as_bytes())),
            manifest["entrypoint"].as_str().unwrap(),
            &manifest["limits"],
            &manifest["tests"],
        )?;
    }
    let build = build_structured_project_0_3(&manifest, &text)?;
    match command {
        "check" => println!(
            "{}",
            json!({"valid":true,"build_sha256":build["build_sha256"]})
        ),
        "seal" => {
            write_json(&root.join("ailig-project.json"), &manifest)?;
            println!(
                "{}",
                json!({"sealed":true,"manifest_sha256":manifest["manifest_sha256"]})
            );
        }
        "build" => {
            let artifact = build_structured_runtime_artifact_0_3(&build)?;
            let output = root.join("build/ailig-runtime.json");
            write_json(&output, &artifact)?;
            println!(
                "{}",
                json!({"built":true,"path":output.to_string_lossy().replace('\\',"/"),"artifact_sha256":artifact["artifact_sha256"]})
            );
        }
        "test" => {
            let report = run_structured_project_tests_0_3(&build, &manifest)?;
            println!("{report}");
            return Ok(if report["passed"] == true { 0 } else { 1 });
        }
        "run" => {
            let arguments = arguments.unwrap();
            let values = if Path::new(arguments).is_file() {
                read_json(Path::new(arguments))?
            } else {
                serde_json::from_str(arguments).map_err(|error| error.to_string())?
            };
            let artifact = build_structured_runtime_artifact_0_3(&build)?;
            println!(
                "{}",
                execute_structured_runtime_artifact_0_3(&artifact, &values)?
            );
        }
        _ => unreachable!(),
    }
    Ok(0)
}
