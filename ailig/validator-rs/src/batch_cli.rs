use serde_json::Value;
use std::{env, fs};

fn read_json(path: &str) -> Result<Value, String> {
    let text = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
    serde_json::from_str(&text).map_err(|error| format!("{path}: {error}"))
}

pub fn run() -> Result<i32, String> {
    let args = env::args().collect::<Vec<_>>();
    match args.as_slice() {
        [
            _,
            command,
            source_path,
            source_name,
            entrypoints_path,
            arguments_path,
            limits_path,
        ] if command == "run-g-structured-transactions-0.3" => {
            let source = fs::read_to_string(source_path)
                .map_err(|error| format!("{source_path}: {error}"))?;
            let entrypoints = read_json(entrypoints_path)?;
            if !entrypoints.is_array() {
                return Err("structured transaction batch entrypoints must be an array".into());
            }
            let arguments = read_json(arguments_path)?;
            let limits = read_json(limits_path)?;
            println!(
                "{}",
                ailig_validator::run_g_structured_transactions_0_3(
                    &source,
                    source_name,
                    &entrypoints,
                    &arguments,
                    &limits,
                )?
            );
            Ok(0)
        }
        _ => ailig_validator::run(),
    }
}
