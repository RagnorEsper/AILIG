use std::env;

fn number(text: u64) -> u64 {
    ((text & 255) - 48) * 10 + ((text >> 8) & 255) - 48
}

fn run(task: &str, mut word: u64, mut state: u64) -> u64 {
    if task == "expr" {
        state = state.wrapping_add(number(word));
        for shift in [16, 40] {
            let right = number(word >> (shift + 8));
            state = match (word >> shift) & 255 {
                43 => state.wrapping_add(right),
                45 => state.wrapping_sub(right),
                _ => state.wrapping_mul(right),
            };
        }
        return state;
    }
    for _ in 0..8 {
        let byte = word & 255;
        word >>= 8;
        match task {
            "vm" => {
                let operand = byte >> 2;
                state = match byte & 3 {
                    0 => state.wrapping_add(operand),
                    1 => state ^ operand,
                    2 => state.wrapping_mul(operand),
                    _ => state.wrapping_sub(operand),
                };
            }
            "rle" => {
                state = if state & 15 == byte {
                    state + 16
                } else {
                    (state << 8) | 16 | byte
                };
            }
            "store" => {
                let offset = (byte & 7) * 8;
                let mut value = byte >> 3;
                if value == 31 {
                    value = (state >> offset).wrapping_add(1) & 255;
                }
                state = (state & !(255 << offset)) | (value << offset);
            }
            _ => panic!("unknown task"),
        }
    }
    state
}

fn main() {
    let args: Vec<_> = env::args().collect();
    let mut state = args[2].parse().unwrap();
    let mut checksum = 0_u64;
    for item in &args[3..] {
        let word = item.parse().unwrap();
        state = run(&args[1], word, if args[1] == "rle" { 0 } else { state });
        checksum = checksum.wrapping_mul(257).wrapping_add(state);
    }
    println!("{checksum}");
}
