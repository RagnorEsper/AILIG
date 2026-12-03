mod batch_cli;

fn main() {
    // Canonical audit chains can contain deeply nested JSON values.  The
    // default Windows main-thread stack is too small to drop those values
    // reliably, so run the CLI on an explicitly sized worker stack.
    let result = std::thread::Builder::new()
        .name("ailig-validator-cli".into())
        .stack_size(32 * 1024 * 1024)
        .spawn(batch_cli::run)
        .expect("failed to start AILIG validator CLI thread")
        .join()
        .expect("AILIG validator CLI thread panicked");

    match result {
        Ok(code) => std::process::exit(code),
        Err(error) => {
            eprintln!("{}", serde_json::json!({"error": error, "valid": false}));
            std::process::exit(2);
        }
    }
}
