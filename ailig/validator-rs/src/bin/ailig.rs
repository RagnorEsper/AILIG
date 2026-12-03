#[path = "../batch_cli.rs"]
mod batch_cli;

fn main() {
    let result = std::thread::Builder::new()
        .name("ailig-cli".into())
        .stack_size(32 * 1024 * 1024)
        .spawn(batch_cli::run)
        .expect("failed to start AILIG CLI thread")
        .join()
        .expect("AILIG CLI thread panicked");

    match result {
        Ok(code) => std::process::exit(code),
        Err(error) => {
            eprintln!("{}", serde_json::json!({"error": error, "valid": false}));
            std::process::exit(2);
        }
    }
}
