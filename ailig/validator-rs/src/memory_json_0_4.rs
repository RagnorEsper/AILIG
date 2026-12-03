//! Iterative depth/node admission and a non-allocating bounded JSON byte counter.
use crate::Result;
use serde_json::Value;
use std::io::{self, Write};

pub fn bounded(value: &Value, maximum: usize) -> Result<usize> {
    let mut pending = vec![(value, 0usize)];
    let mut seen = 0usize;
    while let Some((item, depth)) = pending.pop() {
        seen += 1;
        if depth > 96 || seen > 524288 {
            return Err("JSON structural budget exhausted".into());
        }
        let children = match item {
            Value::Array(items) => items.len(),
            Value::Object(items) => items.len(),
            _ => 0,
        };
        if seen + pending.len() + children > 524288 {
            return Err("JSON node budget exhausted".into());
        }
        match item {
            Value::Array(items) => pending.extend(items.iter().map(|v| (v, depth + 1))),
            Value::Object(items) => pending.extend(items.values().map(|v| (v, depth + 1))),
            _ => (),
        }
    }
    struct Counter {
        count: usize,
        maximum: usize,
    }
    impl Write for Counter {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if bytes.len() > self.maximum - self.count {
                return Err(io::Error::other("JSON wire budget exhausted"));
            }
            self.count += bytes.len();
            Ok(bytes.len())
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }
    let mut output = Counter { count: 0, maximum };
    serde_json::to_writer(&mut output, value).map_err(|e| e.to_string())?;
    let mut pending = vec![value];
    while let Some(item) = pending.pop() {
        match item {
            Value::Array(items) => pending.extend(items),
            Value::Object(items) => pending.extend(items.values()),
            Value::Number(n) => {
                let text = n.to_string();
                if !text.parse::<i128>().is_ok_and(|v| v.to_string() == text)
                    && !text.parse::<u128>().is_ok_and(|v| v.to_string() == text)
                {
                    return Err("JSON number outside canonical integer domain".into());
                }
            }
            _ => (),
        }
    }
    Ok(output.count)
}
