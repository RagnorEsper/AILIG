//! Test-only worker for supervisor timeout, cancellation and memory tests.
use std::io::{self, Read};
use std::time::Duration;

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    if input.contains("memory-fixture") {
        let bytes = vec![1_u8; 160 * 1024 * 1024];
        std::hint::black_box(bytes);
    } else if input.contains("cpu-fixture") {
        loop {
            std::hint::black_box(1_u64.wrapping_add(2));
        }
    } else {
        std::thread::sleep(Duration::from_secs(8));
    }
    println!("{{\"schema\":\"ailig.ai-execution/0.1\",\"status\":\"success\"}}");
}
