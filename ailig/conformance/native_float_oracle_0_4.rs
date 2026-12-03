// Independent hardware floating-point oracle; no AILIG arithmetic is imported.
use std::io::{self, Read};
fn main() {
    let mut source = String::new();
    io::stdin()
        .take(2_000_001)
        .read_to_string(&mut source)
        .unwrap();
    assert!(source.len() <= 2_000_000);
    for line in source.lines() {
        let columns = line.split_whitespace().collect::<Vec<_>>();
        assert_eq!(columns.len(), 4);
        let (width, op, left, right) = (columns[0], columns[1], columns[2], columns[3]);
        if width == "32" {
            let a = f32::from_bits(u32::from_str_radix(left, 16).unwrap());
            let b = f32::from_bits(u32::from_str_radix(right, 16).unwrap());
            let result = match op {
                "add" => a + b,
                "sub" => a - b,
                "mul" => a * b,
                "div" => a / b,
                _ => panic!("unknown op"),
            };
            println!(
                "{:08x}",
                if result.is_nan() {
                    0x7fc00000
                } else {
                    result.to_bits()
                }
            );
        } else {
            assert_eq!(width, "64");
            let a = f64::from_bits(u64::from_str_radix(left, 16).unwrap());
            let b = f64::from_bits(u64::from_str_radix(right, 16).unwrap());
            let result = match op {
                "add" => a + b,
                "sub" => a - b,
                "mul" => a * b,
                "div" => a / b,
                _ => panic!("unknown op"),
            };
            println!(
                "{:016x}",
                if result.is_nan() {
                    0x7ff8000000000000
                } else {
                    result.to_bits()
                }
            );
        }
    }
}
