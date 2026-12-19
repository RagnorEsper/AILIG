use std::io::{self, BufRead};

fn assign(s: &[u8], env: &mut [Option<u32>; 4]) -> Result<(), u64> {
    let (dst, left, op, right) = match *s {
        [d @ b'a'..=b'd', b'=', x] => (d, x, b'+', b'0'),
        [d @ b'a'..=b'd', b'=', x, o @ (b'+' | b'-' | b'*' | b'/'), y] => (d, x, o, y),
        _ => return Err(1),
    };
    let read = |t| match t {
        b'0'..=b'9' => Ok(Some(u32::from(t - b'0'))),
        b'a'..=b'd' => Ok(env[(t - b'a') as usize]),
        _ => Err(1u64),
    };
    let (x, y) = (read(left)?, read(right)?);
    let (a, b) = (x.ok_or(2u64)?, y.ok_or(2u64)?);
    let value = match op {
        b'+' => a + b,
        b'-' => a.checked_sub(b).ok_or(4u64)?,
        b'*' => a * b,
        _ => a.checked_div(b).ok_or(3u64)?,
    };
    if value > 4095 {
        return Err(4);
    }
    env[(dst - b'a') as usize] = Some(value);
    Ok(())
}

fn main() {
    let mut env = [None; 4];
    for line in io::stdin().lock().lines() {
        let mut word = assign(line.unwrap().as_bytes(), &mut env)
            .err()
            .unwrap_or(0)
            << 56;
        for (i, value) in env.iter().enumerate() {
            if let Some(x) = value {
                word |= (1 << (48 + i)) | (u64::from(*x) << (12 * i));
            }
        }
        println!("{word}");
    }
}
