use std::io::{Read, Write};
fn main() {
    let result = (|| -> Result<serde_json::Value, String> {
        let mut input = String::new();
        std::io::stdin()
            .take(131073)
            .read_to_string(&mut input)
            .map_err(|e| e.to_string())?;
        if input.len() > 131072 {
            return Err("input limit exceeded".into());
        }
        let program = serde_json::from_str(&input).map_err(|e| e.to_string())?;
        ailig_validator::soft_float_program_0_4::execute(&program)
    })();
    match result {
        Ok(receipt) => {
            let bytes = serde_json::to_vec(&receipt).unwrap();
            std::io::stdout().write_all(&bytes).unwrap();
        }
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(1);
        }
    }
}
