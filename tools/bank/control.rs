use std::io::{self, BufRead};

fn apply(
    [
        version,
        batch,
        cancel,
        expected,
        key,
        mask,
        mode,
        quota,
        state,
    ]: [u64; 9],
) -> u64 {
    let mut cells = state.to_le_bytes();
    let current = cells.get(key as usize).copied();
    if mode == 1 {
        return current.map_or(256, u64::from);
    }
    if mode != 0 || (version >= 5 && cancel != 0) {
        return state;
    }
    if version >= 2 {
        let bits = if version >= 3 { mask as u8 } else { 255 };
        if current.map(|x| x & bits) != Some(expected as u8 & bits) {
            return state;
        }
    }
    for cmd in batch.to_le_bytes() {
        let slot = &mut cells[(cmd % 8) as usize];
        *slot = match cmd / 8 {
            31 => slot.wrapping_add(1),
            value => value,
        };
    }
    if version >= 4 && cells.iter().copied().map(u64::from).sum::<u64>() > quota {
        return state;
    }
    u64::from_le_bytes(cells)
}

fn main() {
    for line in io::stdin().lock().lines() {
        let values: Vec<u64> = line
            .unwrap()
            .split_whitespace()
            .map(|x| x.parse().unwrap())
            .collect();
        println!("{}", apply(values.try_into().unwrap()));
    }
}
