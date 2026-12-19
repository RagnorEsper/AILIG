use std::io::{self, BufRead};

fn run(program: &[u8]) -> u64 {
    let mut stack = Vec::<u8>::new();
    let mut pc = 0;
    let mut fuel = 32;
    let status: u64 = loop {
        if fuel == 0 {
            break 6;
        }
        fuel -= 1;
        let Some(&op) = program.get(pc) else {
            break 5;
        };
        let dest = (op & 15) as usize;
        match op {
            0 => break 1,
            0x60..=0x7f if dest >= program.len() => break 5,
            0x60..=0x6f => {
                pc = dest;
                continue;
            }
            0x70..=0x7f => match stack.pop() {
                None => break 3,
                Some(0) => {
                    pc = dest;
                    continue;
                }
                _ => {}
            },
            0x10..=0x1f | 0x30 if stack.len() == 6 => break 4,
            0x10..=0x1f => stack.push(op & 15),
            0x20 => {
                if stack.pop().is_none() {
                    break 3;
                }
            }
            0x30 => {
                if let Some(&x) = stack.last() {
                    stack.push(x)
                } else {
                    break 3;
                }
            }
            0x40 | 0x50 | 0x80 | 0x90 => {
                if stack.len() < 2 {
                    break 3;
                }
                let b = stack.pop().unwrap();
                let a = stack.pop().unwrap();
                match op {
                    0x40 => stack.push(a.wrapping_add(b)),
                    0x50 => stack.push(a.wrapping_sub(b)),
                    0x90 => stack.push(a.wrapping_mul(b)),
                    _ => stack.extend([b, a]),
                }
            }
            _ => break 2,
        }
        pc += 1;
    };
    (status << 60) | ((pc as u64) << 56) | stack.iter().fold(1u64, |v, &x| v * 256 + u64::from(x))
}

fn main() {
    for line in io::stdin().lock().lines() {
        let text = line.unwrap();
        let (code, n) = text.split_once(' ').unwrap();
        let bytes = code.parse::<u64>().unwrap().to_le_bytes();
        println!("{}", run(&bytes[..n.parse::<usize>().unwrap()]));
    }
}
