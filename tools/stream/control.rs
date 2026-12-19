use std::io::{self, Read, Write};

fn main() {
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data).unwrap();
    let mut output = Vec::new();
    if let Some(length) = std::env::args().nth(1) {
        let limit: usize = length.parse().unwrap();
        for (i, token) in data.iter().copied().enumerate() {
            let n = usize::from(token >> 4);
            if n == 0
                || n > limit - output.len()
                || (i > 0 && data[i - 1] < 240 && data[i - 1] % 16 == token % 16)
            {
                std::process::exit(2);
            }
            output.resize(output.len() + n, token % 16);
        }
        if output.len() != limit {
            std::process::exit(3);
        }
    } else {
        for run in data.chunk_by(|a, b| a == b) {
            if run[0] >= 16 {
                std::process::exit(2);
            }
            for part in run.chunks(15) {
                output.push(16 * part.len() as u8 + part[0]);
            }
        }
    }
    io::stdout().write_all(&output).unwrap();
}
