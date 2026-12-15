use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Map, Value, json};

use crate::structured_linked_0_3::{add_cost, parameter_width};
use crate::{Result, canonical_hash};

pub const STRUCTURED_OPERATIONS_0_3: &[&str] = &[
    "graph.length",
    "graph.empty",
    "graph.append",
    "graph.ref",
    "graph.get",
    "graph.set",
    "i128.add.saturating",
    "i128.add.wrapping",
    "i128.and",
    "i128.mul.saturating",
    "i128.mul.wrapping",
    "i128.not",
    "i128.or",
    "i128.rem",
    "i128.shl",
    "i128.shr",
    "i128.sub.saturating",
    "i128.sub.wrapping",
    "i128.to-i128.checked",
    "i128.to-i128.saturating",
    "i128.to-i128.wrapping",
    "i128.to-i16.checked",
    "i128.to-i16.saturating",
    "i128.to-i16.wrapping",
    "i128.to-i32.checked",
    "i128.to-i32.saturating",
    "i128.to-i32.wrapping",
    "i128.to-i64.checked",
    "i128.to-i64.saturating",
    "i128.to-i64.wrapping",
    "i128.to-i8.checked",
    "i128.to-i8.saturating",
    "i128.to-i8.wrapping",
    "i128.to-u128.checked",
    "i128.to-u128.saturating",
    "i128.to-u128.wrapping",
    "i128.to-u16.checked",
    "i128.to-u16.saturating",
    "i128.to-u16.wrapping",
    "i128.to-u32.checked",
    "i128.to-u32.saturating",
    "i128.to-u32.wrapping",
    "i128.to-u64.checked",
    "i128.to-u64.saturating",
    "i128.to-u64.wrapping",
    "i128.to-u8.checked",
    "i128.to-u8.saturating",
    "i128.to-u8.wrapping",
    "i128.xor",
    "i16.add.saturating",
    "i16.add.wrapping",
    "i16.and",
    "i16.mul.saturating",
    "i16.mul.wrapping",
    "i16.not",
    "i16.or",
    "i16.rem",
    "i16.shl",
    "i16.shr",
    "i16.sub.saturating",
    "i16.sub.wrapping",
    "i16.to-i128.checked",
    "i16.to-i128.saturating",
    "i16.to-i128.wrapping",
    "i16.to-i16.checked",
    "i16.to-i16.saturating",
    "i16.to-i16.wrapping",
    "i16.to-i32.checked",
    "i16.to-i32.saturating",
    "i16.to-i32.wrapping",
    "i16.to-i64.checked",
    "i16.to-i64.saturating",
    "i16.to-i64.wrapping",
    "i16.to-i8.checked",
    "i16.to-i8.saturating",
    "i16.to-i8.wrapping",
    "i16.to-u128.checked",
    "i16.to-u128.saturating",
    "i16.to-u128.wrapping",
    "i16.to-u16.checked",
    "i16.to-u16.saturating",
    "i16.to-u16.wrapping",
    "i16.to-u32.checked",
    "i16.to-u32.saturating",
    "i16.to-u32.wrapping",
    "i16.to-u64.checked",
    "i16.to-u64.saturating",
    "i16.to-u64.wrapping",
    "i16.to-u8.checked",
    "i16.to-u8.saturating",
    "i16.to-u8.wrapping",
    "i16.xor",
    "i32.add.saturating",
    "i32.add.wrapping",
    "i32.and",
    "i32.mul.saturating",
    "i32.mul.wrapping",
    "i32.not",
    "i32.or",
    "i32.rem",
    "i32.shl",
    "i32.shr",
    "i32.sub.saturating",
    "i32.sub.wrapping",
    "i32.to-i128.checked",
    "i32.to-i128.saturating",
    "i32.to-i128.wrapping",
    "i32.to-i16.checked",
    "i32.to-i16.saturating",
    "i32.to-i16.wrapping",
    "i32.to-i32.checked",
    "i32.to-i32.saturating",
    "i32.to-i32.wrapping",
    "i32.to-i64.checked",
    "i32.to-i64.saturating",
    "i32.to-i64.wrapping",
    "i32.to-i8.checked",
    "i32.to-i8.saturating",
    "i32.to-i8.wrapping",
    "i32.to-u128.checked",
    "i32.to-u128.saturating",
    "i32.to-u128.wrapping",
    "i32.to-u16.checked",
    "i32.to-u16.saturating",
    "i32.to-u16.wrapping",
    "i32.to-u32.checked",
    "i32.to-u32.saturating",
    "i32.to-u32.wrapping",
    "i32.to-u64.checked",
    "i32.to-u64.saturating",
    "i32.to-u64.wrapping",
    "i32.to-u8.checked",
    "i32.to-u8.saturating",
    "i32.to-u8.wrapping",
    "i32.xor",
    "i64.add.saturating",
    "i64.add.wrapping",
    "i64.and",
    "i64.mul.saturating",
    "i64.mul.wrapping",
    "i64.not",
    "i64.or",
    "i64.rem",
    "i64.shl",
    "i64.shr",
    "i64.sub.saturating",
    "i64.sub.wrapping",
    "i64.to-i128.checked",
    "i64.to-i128.saturating",
    "i64.to-i128.wrapping",
    "i64.to-i16.checked",
    "i64.to-i16.saturating",
    "i64.to-i16.wrapping",
    "i64.to-i32.checked",
    "i64.to-i32.saturating",
    "i64.to-i32.wrapping",
    "i64.to-i64.checked",
    "i64.to-i64.saturating",
    "i64.to-i64.wrapping",
    "i64.to-i8.checked",
    "i64.to-i8.saturating",
    "i64.to-i8.wrapping",
    "i64.to-u128.checked",
    "i64.to-u128.saturating",
    "i64.to-u128.wrapping",
    "i64.to-u16.checked",
    "i64.to-u16.saturating",
    "i64.to-u16.wrapping",
    "i64.to-u32.checked",
    "i64.to-u32.saturating",
    "i64.to-u32.wrapping",
    "i64.to-u64.checked",
    "i64.to-u64.saturating",
    "i64.to-u64.wrapping",
    "i64.to-u8.checked",
    "i64.to-u8.saturating",
    "i64.to-u8.wrapping",
    "i64.xor",
    "i8.add.saturating",
    "i8.add.wrapping",
    "i8.and",
    "i8.mul.saturating",
    "i8.mul.wrapping",
    "i8.not",
    "i8.or",
    "i8.rem",
    "i8.shl",
    "i8.shr",
    "i8.sub.saturating",
    "i8.sub.wrapping",
    "i8.to-i128.checked",
    "i8.to-i128.saturating",
    "i8.to-i128.wrapping",
    "i8.to-i16.checked",
    "i8.to-i16.saturating",
    "i8.to-i16.wrapping",
    "i8.to-i32.checked",
    "i8.to-i32.saturating",
    "i8.to-i32.wrapping",
    "i8.to-i64.checked",
    "i8.to-i64.saturating",
    "i8.to-i64.wrapping",
    "i8.to-i8.checked",
    "i8.to-i8.saturating",
    "i8.to-i8.wrapping",
    "i8.to-u128.checked",
    "i8.to-u128.saturating",
    "i8.to-u128.wrapping",
    "i8.to-u16.checked",
    "i8.to-u16.saturating",
    "i8.to-u16.wrapping",
    "i8.to-u32.checked",
    "i8.to-u32.saturating",
    "i8.to-u32.wrapping",
    "i8.to-u64.checked",
    "i8.to-u64.saturating",
    "i8.to-u64.wrapping",
    "i8.to-u8.checked",
    "i8.to-u8.saturating",
    "i8.to-u8.wrapping",
    "i8.xor",
    "u128.add.saturating",
    "u128.add.wrapping",
    "u128.and",
    "u128.mul.saturating",
    "u128.mul.wrapping",
    "u128.not",
    "u128.or",
    "u128.rem",
    "u128.shl",
    "u128.shr",
    "u128.sub.saturating",
    "u128.sub.wrapping",
    "u128.to-i128.checked",
    "u128.to-i128.saturating",
    "u128.to-i128.wrapping",
    "u128.to-i16.checked",
    "u128.to-i16.saturating",
    "u128.to-i16.wrapping",
    "u128.to-i32.checked",
    "u128.to-i32.saturating",
    "u128.to-i32.wrapping",
    "u128.to-i64.checked",
    "u128.to-i64.saturating",
    "u128.to-i64.wrapping",
    "u128.to-i8.checked",
    "u128.to-i8.saturating",
    "u128.to-i8.wrapping",
    "u128.to-u128.checked",
    "u128.to-u128.saturating",
    "u128.to-u128.wrapping",
    "u128.to-u16.checked",
    "u128.to-u16.saturating",
    "u128.to-u16.wrapping",
    "u128.to-u32.checked",
    "u128.to-u32.saturating",
    "u128.to-u32.wrapping",
    "u128.to-u64.checked",
    "u128.to-u64.saturating",
    "u128.to-u64.wrapping",
    "u128.to-u8.checked",
    "u128.to-u8.saturating",
    "u128.to-u8.wrapping",
    "u128.xor",
    "u16.add.saturating",
    "u16.add.wrapping",
    "u16.and",
    "u16.mul.saturating",
    "u16.mul.wrapping",
    "u16.not",
    "u16.or",
    "u16.rem",
    "u16.shl",
    "u16.shr",
    "u16.sub.saturating",
    "u16.sub.wrapping",
    "u16.to-i128.checked",
    "u16.to-i128.saturating",
    "u16.to-i128.wrapping",
    "u16.to-i16.checked",
    "u16.to-i16.saturating",
    "u16.to-i16.wrapping",
    "u16.to-i32.checked",
    "u16.to-i32.saturating",
    "u16.to-i32.wrapping",
    "u16.to-i64.checked",
    "u16.to-i64.saturating",
    "u16.to-i64.wrapping",
    "u16.to-i8.checked",
    "u16.to-i8.saturating",
    "u16.to-i8.wrapping",
    "u16.to-u128.checked",
    "u16.to-u128.saturating",
    "u16.to-u128.wrapping",
    "u16.to-u16.checked",
    "u16.to-u16.saturating",
    "u16.to-u16.wrapping",
    "u16.to-u32.checked",
    "u16.to-u32.saturating",
    "u16.to-u32.wrapping",
    "u16.to-u64.checked",
    "u16.to-u64.saturating",
    "u16.to-u64.wrapping",
    "u16.to-u8.checked",
    "u16.to-u8.saturating",
    "u16.to-u8.wrapping",
    "u16.xor",
    "u32.add.saturating",
    "u32.add.wrapping",
    "u32.and",
    "u32.mul.saturating",
    "u32.mul.wrapping",
    "u32.not",
    "u32.or",
    "u32.rem",
    "u32.shl",
    "u32.shr",
    "u32.sub.saturating",
    "u32.sub.wrapping",
    "u32.to-i128.checked",
    "u32.to-i128.saturating",
    "u32.to-i128.wrapping",
    "u32.to-i16.checked",
    "u32.to-i16.saturating",
    "u32.to-i16.wrapping",
    "u32.to-i32.checked",
    "u32.to-i32.saturating",
    "u32.to-i32.wrapping",
    "u32.to-i64.checked",
    "u32.to-i64.saturating",
    "u32.to-i64.wrapping",
    "u32.to-i8.checked",
    "u32.to-i8.saturating",
    "u32.to-i8.wrapping",
    "u32.to-u128.checked",
    "u32.to-u128.saturating",
    "u32.to-u128.wrapping",
    "u32.to-u16.checked",
    "u32.to-u16.saturating",
    "u32.to-u16.wrapping",
    "u32.to-u32.checked",
    "u32.to-u32.saturating",
    "u32.to-u32.wrapping",
    "u32.to-u64.checked",
    "u32.to-u64.saturating",
    "u32.to-u64.wrapping",
    "u32.to-u8.checked",
    "u32.to-u8.saturating",
    "u32.to-u8.wrapping",
    "u32.xor",
    "u64.add.saturating",
    "u64.add.wrapping",
    "u64.and",
    "u64.mul.saturating",
    "u64.mul.wrapping",
    "u64.not",
    "u64.or",
    "u64.rem",
    "u64.shl",
    "u64.shr",
    "u64.sub.saturating",
    "u64.sub.wrapping",
    "u64.to-i128.checked",
    "u64.to-i128.saturating",
    "u64.to-i128.wrapping",
    "u64.to-i16.checked",
    "u64.to-i16.saturating",
    "u64.to-i16.wrapping",
    "u64.to-i32.checked",
    "u64.to-i32.saturating",
    "u64.to-i32.wrapping",
    "u64.to-i64.checked",
    "u64.to-i64.saturating",
    "u64.to-i64.wrapping",
    "u64.to-i8.checked",
    "u64.to-i8.saturating",
    "u64.to-i8.wrapping",
    "u64.to-u128.checked",
    "u64.to-u128.saturating",
    "u64.to-u128.wrapping",
    "u64.to-u16.checked",
    "u64.to-u16.saturating",
    "u64.to-u16.wrapping",
    "u64.to-u32.checked",
    "u64.to-u32.saturating",
    "u64.to-u32.wrapping",
    "u64.to-u64.checked",
    "u64.to-u64.saturating",
    "u64.to-u64.wrapping",
    "u64.to-u8.checked",
    "u64.to-u8.saturating",
    "u64.to-u8.wrapping",
    "u64.xor",
    "u8.add.saturating",
    "u8.add.wrapping",
    "u8.and",
    "u8.mul.saturating",
    "u8.mul.wrapping",
    "u8.not",
    "u8.or",
    "u8.rem",
    "u8.shl",
    "u8.shr",
    "u8.sub.saturating",
    "u8.sub.wrapping",
    "u8.to-i128.checked",
    "u8.to-i128.saturating",
    "u8.to-i128.wrapping",
    "u8.to-i16.checked",
    "u8.to-i16.saturating",
    "u8.to-i16.wrapping",
    "u8.to-i32.checked",
    "u8.to-i32.saturating",
    "u8.to-i32.wrapping",
    "u8.to-i64.checked",
    "u8.to-i64.saturating",
    "u8.to-i64.wrapping",
    "u8.to-i8.checked",
    "u8.to-i8.saturating",
    "u8.to-i8.wrapping",
    "u8.to-u128.checked",
    "u8.to-u128.saturating",
    "u8.to-u128.wrapping",
    "u8.to-u16.checked",
    "u8.to-u16.saturating",
    "u8.to-u16.wrapping",
    "u8.to-u32.checked",
    "u8.to-u32.saturating",
    "u8.to-u32.wrapping",
    "u8.to-u64.checked",
    "u8.to-u64.saturating",
    "u8.to-u64.wrapping",
    "u8.to-u8.checked",
    "u8.to-u8.saturating",
    "u8.to-u8.wrapping",
    "u8.xor",
    "float.soft.f32.from-i128",
    "float.soft.f32.from-i16",
    "float.soft.f32.from-i32",
    "float.soft.f32.from-i64",
    "float.soft.f32.from-i8",
    "float.soft.f32.from-u128",
    "float.soft.f32.from-u16",
    "float.soft.f32.from-u32",
    "float.soft.f32.from-u64",
    "float.soft.f32.from-u8",
    "float.soft.f32.is-finite",
    "float.soft.f32.is-infinite",
    "float.soft.f32.is-nan",
    "float.soft.f32.is-normal",
    "float.soft.f32.is-subnormal",
    "float.soft.f32.is-zero",
    "float.soft.f32.is-sign-negative",
    "float.soft.f32.to-f32",
    "float.soft.f32.to-f64",
    "float.soft.f32.to-i128-checked",
    "float.soft.f32.to-i16-checked",
    "float.soft.f32.to-i32-checked",
    "float.soft.f32.to-i64-checked",
    "float.soft.f32.to-i8-checked",
    "float.soft.f32.to-u128-checked",
    "float.soft.f32.to-u16-checked",
    "float.soft.f32.to-u32-checked",
    "float.soft.f32.to-u64-checked",
    "float.soft.f32.to-u8-checked",
    "float.soft.f64.from-i128",
    "float.soft.f64.from-i16",
    "float.soft.f64.from-i32",
    "float.soft.f64.from-i64",
    "float.soft.f64.from-i8",
    "float.soft.f64.from-u128",
    "float.soft.f64.from-u16",
    "float.soft.f64.from-u32",
    "float.soft.f64.from-u64",
    "float.soft.f64.from-u8",
    "float.soft.f64.is-finite",
    "float.soft.f64.is-infinite",
    "float.soft.f64.is-nan",
    "float.soft.f64.is-normal",
    "float.soft.f64.is-subnormal",
    "float.soft.f64.is-zero",
    "float.soft.f64.is-sign-negative",
    "float.soft.f64.to-f32",
    "float.soft.f64.to-f64",
    "float.soft.f64.to-i128-checked",
    "float.soft.f64.to-i16-checked",
    "float.soft.f64.to-i32-checked",
    "float.soft.f64.to-i64-checked",
    "float.soft.f64.to-i8-checked",
    "float.soft.f64.to-u128-checked",
    "float.soft.f64.to-u16-checked",
    "float.soft.f64.to-u32-checked",
    "float.soft.f64.to-u64-checked",
    "float.soft.f64.to-u8-checked",
    "const.f32",
    "const.f64",
    "float.soft.f32.abs",
    "float.soft.f32.add",
    "float.soft.f32.div",
    "float.soft.f32.eq",
    "float.soft.f32.ge",
    "float.soft.f32.gt",
    "float.soft.f32.le",
    "float.soft.f32.lt",
    "float.soft.f32.mul",
    "float.soft.f32.ne",
    "float.soft.f32.neg",
    "float.soft.f32.sub",
    "float.soft.f64.abs",
    "float.soft.f64.add",
    "float.soft.f64.div",
    "float.soft.f64.eq",
    "float.soft.f64.ge",
    "float.soft.f64.gt",
    "float.soft.f64.le",
    "float.soft.f64.lt",
    "float.soft.f64.mul",
    "float.soft.f64.ne",
    "float.soft.f64.neg",
    "float.soft.f64.sub",
    "const.char",
    "char.to-u32",
    "char.lt",
    "char.le",
    "char.gt",
    "char.ge",
    "char.from-u32",
    "char.eq",
    "arith.add",
    "arith.mul",
    "arith.sub",
    "array.get",
    "array.make",
    "bool.and",
    "bool.not",
    "bool.or",
    "bytes.concat",
    "bytes.eq",
    "bytes.length",
    "call.pure",
    "call.table",
    "cmp.eq",
    "cmp.lt",
    "const.bool",
    "const.bytes",
    "const.i128",
    "const.i16",
    "const.i32",
    "const.i64",
    "const.i8",
    "const.int",
    "const.string",
    "const.u128",
    "const.u16",
    "const.u32",
    "const.u64",
    "const.u8",
    "i128.add.checked",
    "i128.div.checked",
    "i128.eq",
    "i128.ge",
    "i128.gt",
    "i128.le",
    "i128.lt",
    "i128.mul.checked",
    "i128.sub.checked",
    "i16.add.checked",
    "i16.div.checked",
    "i16.eq",
    "i16.ge",
    "i16.gt",
    "i16.le",
    "i16.lt",
    "i16.mul.checked",
    "i16.sub.checked",
    "i32.add.checked",
    "i32.div.checked",
    "i32.eq",
    "i32.ge",
    "i32.gt",
    "i32.le",
    "i32.lt",
    "i32.mul.checked",
    "i32.sub.checked",
    "i64.add.checked",
    "i64.div.checked",
    "i64.eq",
    "i64.ge",
    "i64.gt",
    "i64.le",
    "i64.lt",
    "i64.mul.checked",
    "i64.sub.checked",
    "i8.add.checked",
    "i8.div.checked",
    "i8.eq",
    "i8.ge",
    "i8.gt",
    "i8.le",
    "i8.lt",
    "i8.mul.checked",
    "i8.sub.checked",
    "option.is-some",
    "option.none",
    "option.some",
    "option.some-value",
    "record.get",
    "record.make",
    "result.error",
    "result.error-value",
    "result.is-ok",
    "result.ok",
    "result.ok-value",
    "string.byte-length",
    "string.concat",
    "string.eq",
    "tuple.get",
    "tuple.make",
    "u128.add.checked",
    "u128.div.checked",
    "u128.eq",
    "u128.ge",
    "u128.gt",
    "u128.le",
    "u128.lt",
    "u128.mul.checked",
    "u128.sub.checked",
    "u16.add.checked",
    "u16.div.checked",
    "u16.eq",
    "u16.ge",
    "u16.gt",
    "u16.le",
    "u16.lt",
    "u16.mul.checked",
    "u16.sub.checked",
    "u32.add.checked",
    "u32.div.checked",
    "u32.eq",
    "u32.ge",
    "u32.gt",
    "u32.le",
    "u32.lt",
    "u32.mul.checked",
    "u32.sub.checked",
    "u64.add.checked",
    "u64.div.checked",
    "u64.eq",
    "u64.ge",
    "u64.gt",
    "u64.le",
    "u64.lt",
    "u64.mul.checked",
    "u64.sub.checked",
    "u8.add.checked",
    "u8.div.checked",
    "u8.eq",
    "u8.ge",
    "u8.gt",
    "u8.le",
    "u8.lt",
    "u8.mul.checked",
    "u8.sub.checked",
    "value.select",
    "variant.case-value",
    "variant.is-case",
    "variant.make",
];

fn object<'a>(value: &'a Value, path: &str) -> Result<&'a Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| format!("{path}: must be an object"))
}
fn array<'a>(value: &'a Value, path: &str) -> Result<&'a Vec<Value>> {
    value
        .as_array()
        .ok_or_else(|| format!("{path}: must be an array"))
}
fn text<'a>(value: &'a Value, path: &str) -> Result<&'a str> {
    value
        .as_str()
        .ok_or_else(|| format!("{path}: must be a string"))
}
fn identifier(value: &Value, path: &str) -> Result<String> {
    let value = text(value, path)?;
    if value.is_empty()
        || value.len() > 96
        || !value.bytes().enumerate().all(|(index, byte)| {
            byte.is_ascii_lowercase()
                || index > 0 && byte.is_ascii_digit()
                || index > 0 && matches!(byte, b'.' | b'_' | b'-')
        })
    {
        return Err(format!("{path}: invalid identifier"));
    }
    Ok(value.into())
}
fn exact(object: &Map<String, Value>, expected: &[&str], path: &str) -> Result<()> {
    let actual = object.keys().map(String::as_str).collect::<BTreeSet<_>>();
    let expected = expected.iter().copied().collect::<BTreeSet<_>>();
    if actual != expected {
        return Err(format!("{path}: members differ from contract"));
    }
    Ok(())
}
fn descriptor_identity(descriptors: &BTreeMap<String, Value>, node: &Value) -> Result<String> {
    descriptors
        .iter()
        .find_map(|(identity, candidate)| (candidate == node).then(|| identity.clone()))
        .ok_or_else(|| "signature type has no descriptor".into())
}

fn semantic_width_0_3(node: &Value) -> Result<u64> {
    match node["name"].as_str() {
        Some("bool") => Ok(1),
        Some("f32") => Ok(4),
        Some("f64") => Ok(8),
        Some("char") => Ok(4),
        Some(name) if node["kind"] == "primitive" => {
            crate::typed_function_body_0_3::integer_width_bytes(name)
                .ok_or_else(|| "type has no semantic width".into())
        }
        _ => match node["kind"].as_str() {
            Some("bytes") => node["max_bytes"]
                .as_u64()
                .ok_or_else(|| "invalid bytes width".into()),
            Some("string") => node["max_utf8_bytes"]
                .as_u64()
                .ok_or_else(|| "invalid string width".into()),
            Some("array") => {
                let length = node["length"]
                    .as_u64()
                    .ok_or_else(|| "invalid array length".to_string())?;
                semantic_width_0_3(&node["element"])?
                    .checked_mul(length)
                    .ok_or_else(|| "array width overflow".into())
            }
            Some("record") => node["fields"]
                .as_array()
                .ok_or_else(|| "invalid record fields".to_string())?
                .iter()
                .try_fold(0_u64, |total, field| {
                    total
                        .checked_add(semantic_width_0_3(&field["type"])?)
                        .ok_or_else(|| "record width overflow".into())
                }),
            Some("tuple") => node["elements"]
                .as_array()
                .ok_or_else(|| "invalid tuple width".to_string())?
                .iter()
                .try_fold(0_u64, |total, element| {
                    total
                        .checked_add(semantic_width_0_3(element)?)
                        .ok_or_else(|| "tuple width overflow".into())
                }),
            Some("variant") => {
                let payload = node["cases"]
                    .as_array()
                    .ok_or_else(|| "invalid variant width".to_string())?
                    .iter()
                    .map(|case| semantic_width_0_3(&case["type"]))
                    .collect::<Result<Vec<_>>>()?
                    .into_iter()
                    .max()
                    .ok_or_else(|| "variant requires at least one case".to_string())?;
                payload
                    .checked_add(1)
                    .ok_or_else(|| "variant width overflow".into())
            }
            Some("option") => semantic_width_0_3(&node["value"])?
                .checked_add(1)
                .ok_or_else(|| "option width overflow".into()),
            Some("result") => semantic_width_0_3(&node["ok"])?
                .max(semantic_width_0_3(&node["error"])?)
                .checked_add(1)
                .ok_or_else(|| "result width overflow".into()),
            _ => Err("type has no semantic width".into()),
        },
    }
}

fn validate_operations(
    operations: &Value,
    path: &str,
    descriptors: &BTreeMap<String, Value>,
    interface: &Map<String, Value>,
    function: &str,
    mut available: BTreeMap<String, String>,
    memory: bool,
) -> Result<BTreeMap<String, String>> {
    let mut ids = BTreeSet::new();
    for (index, raw) in array(operations, path)?.iter().enumerate() {
        let operation_path = format!("{path}[{index}]");
        let operation = object(raw, &operation_path)?;
        let opcode = text(
            operation.get("op").ok_or("operation opcode missing")?,
            &format!("{operation_path}.op"),
        )?;
        if memory && crate::memory_operations_0_4::OPERATIONS.contains(&opcode) {
            let mut members = vec!["id", "op", "inputs", "outputs", "effects"];
            members.extend_from_slice(crate::memory_operations_0_4::extra(opcode));
            exact(operation, &members, &operation_path)?;
        } else {
            exact(
                operation,
                if opcode == "call.pure" {
                    &["id", "op", "inputs", "outputs", "effects", "callee"]
                } else if opcode == "call.table" {
                    &["id", "op", "inputs", "outputs", "effects", "callees"]
                } else if matches!(
                    opcode,
                    "array.get"
                        | "record.get"
                        | "tuple.get"
                        | "variant.make"
                        | "variant.is-case"
                        | "variant.case-value"
                ) {
                    &["id", "op", "inputs", "outputs", "effects", "selector"]
                } else {
                    &["id", "op", "inputs", "outputs", "effects"]
                },
                &operation_path,
            )?;
        }
        let id = identifier(&operation["id"], &format!("{operation_path}.id"))?;
        if !ids.insert(id.clone()) {
            return Err(format!("{operation_path}.id: duplicate operation"));
        }
        if !STRUCTURED_OPERATIONS_0_3.contains(&opcode)
            && !(memory && crate::memory_operations_0_4::OPERATIONS.contains(&opcode))
        {
            return Err(format!(
                "{operation_path}.op: opcode unavailable in blocks 0.3"
            ));
        }
        if !array(&operation["effects"], &format!("{operation_path}.effects"))?.is_empty()
            && !(memory && crate::memory_operations_0_4::OPERATIONS.contains(&opcode))
        {
            return Err(format!(
                "{operation_path}.effects: block core is effect-free"
            ));
        }
        let parse_ports = |raw_ports: &Value,
                           member: &str,
                           input: bool|
         -> Result<Vec<(String, String, Value)>> {
            let member_path = format!("{operation_path}.{member}");
            let mut result = Vec::new();
            let mut names = Vec::new();
            for (port_index, raw_port) in array(raw_ports, &member_path)?.iter().enumerate() {
                let port_path = format!("{member_path}[{port_index}]");
                let port = object(raw_port, &port_path)?;
                if input {
                    let source = port.contains_key("source");
                    let literal = port.contains_key("literal");
                    if source == literal {
                        return Err(format!("{port_path}: input needs source xor literal"));
                    }
                    exact(
                        port,
                        if source {
                            &["name", "type_sha256", "source"]
                        } else {
                            &["name", "type_sha256", "literal"]
                        },
                        &port_path,
                    )?;
                } else {
                    exact(port, &["name", "type_sha256"], &port_path)?;
                }
                let name = identifier(&port["name"], &format!("{port_path}.name"))?;
                let identity =
                    text(&port["type_sha256"], &format!("{port_path}.type_sha256"))?.to_owned();
                if !descriptors.contains_key(&identity) {
                    return Err(format!("{port_path}.type_sha256: undeclared type"));
                }
                if let Some(source) = port.get("source")
                    && available.get(text(source, &format!("{port_path}.source"))?)
                        != Some(&identity)
                {
                    return Err(format!("{port_path}.source: unknown or mistyped source"));
                }
                if memory
                    && input
                    && let Some(literal) = port.get("literal")
                {
                    crate::memory_values_0_4::validate(
                        &descriptors[&identity],
                        literal,
                        None,
                        true,
                        false,
                        64,
                    )?;
                }
                names.push(name.clone());
                result.push((name, identity, raw_port.clone()));
            }
            let mut sorted = names.clone();
            sorted.sort();
            sorted.dedup();
            if names != sorted {
                return Err(format!(
                    "{member_path}: port names must be unique and sorted"
                ));
            }
            Ok(result)
        };
        let inputs = parse_ports(&operation["inputs"], "inputs", true)?;
        let outputs = parse_ports(&operation["outputs"], "outputs", false)?;
        let input_names = inputs
            .iter()
            .map(|item| item.0.as_str())
            .collect::<Vec<_>>();
        let output_names = outputs
            .iter()
            .map(|item| item.0.as_str())
            .collect::<Vec<_>>();
        let input_types = inputs
            .iter()
            .map(|item| item.1.as_str())
            .collect::<Vec<_>>();
        let output_types = outputs
            .iter()
            .map(|item| item.1.as_str())
            .collect::<Vec<_>>();
        let primitive = |identity: &str| {
            if descriptors[identity]["kind"] == "primitive" {
                descriptors[identity]["name"].as_str()
            } else {
                None
            }
        };
        let valid = if memory && crate::memory_operations_0_4::OPERATIONS.contains(&opcode) {
            crate::memory_operations_0_4::signature(raw, interface, descriptors, function)?
        } else {
            match opcode {
                op if crate::recursive_graph_0_4::OPS.contains(&op) => {
                    crate::recursive_graph_0_4::signature(
                        op,
                        &input_names,
                        &input_types
                            .iter()
                            .map(|t| descriptors[*t].clone())
                            .collect::<Vec<_>>(),
                        &output_names,
                        &output_types
                            .iter()
                            .map(|t| descriptors[*t].clone())
                            .collect::<Vec<_>>(),
                    )?
                }
                "call.table" => crate::indirect_call_0_4::signature(
                    operation,
                    interface,
                    descriptors,
                    function,
                    (&input_names, &input_types),
                    (&output_names, &output_types),
                )?,
                op if crate::systems_integer_0_4::types(op).is_some() => {
                    let (incoming, outgoing) = crate::systems_integer_0_4::types(op).unwrap();
                    let expected = if incoming.len() == 1 {
                        vec!["value"]
                    } else {
                        vec!["left", "right"]
                    };
                    input_names == expected
                        && input_types.len() == incoming.len()
                        && output_names == ["value"]
                        && output_types.len() == 1
                        && input_types
                            .iter()
                            .zip(incoming)
                            .all(|(id, k)| descriptors[*id] == json!({"kind":"primitive","name":k}))
                        && descriptors[output_types[0]]
                            == json!({"kind":"primitive","name":outgoing})
                }
                op if crate::float_bounded_0_4::parts(op).is_some() => {
                    let (_, suffix) = crate::float_bounded_0_4::parts(op).unwrap();
                    let (node, expected) = crate::float_bounded_0_4::types(op)?;
                    let unary = crate::float_bounded_0_4::unary(suffix);
                    input_names
                        == if unary {
                            vec!["value"]
                        } else {
                            vec!["left", "right"]
                        }
                        && input_types.len() == if unary { 1 } else { 2 }
                        && input_types.iter().all(|i| descriptors[*i] == node)
                        && output_names == ["value"]
                        && output_types.len() == 1
                        && descriptors[output_types[0]] == expected
                }
                op if crate::float_bounded_0_4::constant(op) => {
                    if input_names != ["literal"]
                        || output_names != ["value"]
                        || input_types.len() != 1
                        || output_types != input_types
                    {
                        return Err("floating constant signature mismatch".into());
                    }
                    let node = &descriptors[input_types[0]];
                    if node
                        != &json!({"kind":"primitive","name":op.strip_prefix("const.").unwrap()})
                    {
                        return Err("floating constant width mismatch".into());
                    }
                    crate::float_bounded_0_4::validate_value(&inputs[0].2["literal"], node)?;
                    true
                }
                "const.int" => {
                    input_names == ["literal"]
                        && output_names == ["value"]
                        && input_types == output_types
                        && matches!(primitive(input_types[0]), Some("i32" | "i64"))
                        && inputs[0].2["literal"].as_i64().is_some()
                }
                "const.bool" => {
                    input_names == ["literal"]
                        && output_names == ["value"]
                        && input_types == output_types
                        && primitive(input_types[0]) == Some("bool")
                        && inputs[0].2["literal"].is_boolean()
                }
                "arith.add" | "arith.sub" | "arith.mul" => {
                    input_names == ["left", "right"]
                        && output_names == ["value"]
                        && input_types[0] == input_types[1]
                        && input_types[0] == output_types[0]
                        && matches!(primitive(input_types[0]), Some("i32" | "i64"))
                }
                "cmp.eq" | "cmp.lt" => {
                    input_names == ["left", "right"]
                        && output_names == ["value"]
                        && input_types[0] == input_types[1]
                        && matches!(primitive(input_types[0]), Some("i32" | "i64"))
                        && primitive(output_types[0]) == Some("bool")
                }
                "value.select" => {
                    input_names == ["condition", "if_false", "if_true"]
                        && output_names == ["value"]
                        && primitive(input_types[0]) == Some("bool")
                        && input_types[1] == input_types[2]
                        && input_types[1] == output_types[0]
                }
                opcode
                    if matches!(opcode, "const.bytes" | "const.string" | "const.char")
                        || crate::typed_function_body_0_3::integer_constant_opcode(opcode) =>
                {
                    let kind = opcode.split('.').nth(1).unwrap();
                    let node = &descriptors[input_types[0]];
                    let signature_matches = input_names == ["literal"]
                        && output_names == ["value"]
                        && input_types == output_types
                        && (node["kind"].as_str() == Some(kind)
                            || node == &json!({"kind":"primitive","name":kind}));
                    if signature_matches {
                        crate::typed_function_body_0_3::bounded_literal(
                            &inputs[0].2["literal"],
                            node,
                            &operation_path,
                        )?;
                    }
                    signature_matches
                }
                "bytes.length" | "string.byte-length" => {
                    let kind = opcode.split('.').next().unwrap();
                    input_names == ["value"]
                        && output_names == ["value"]
                        && descriptors[input_types[0]]["kind"].as_str() == Some(kind)
                        && descriptors[output_types[0]] == json!({"kind":"primitive","name":"u64"})
                }
                "bytes.eq" | "string.eq" => {
                    let kind = opcode.split('.').next().unwrap();
                    input_names == ["left", "right"]
                        && output_names == ["value"]
                        && input_types
                            .iter()
                            .all(|identity| descriptors[*identity]["kind"].as_str() == Some(kind))
                        && descriptors[output_types[0]] == json!({"kind":"primitive","name":"bool"})
                }
                "bytes.concat" | "string.concat" => {
                    let kind = opcode.split('.').next().unwrap();
                    let nodes = input_types
                        .iter()
                        .chain(output_types.iter())
                        .map(|identity| &descriptors[*identity])
                        .collect::<Vec<_>>();
                    let cap =
                        |node: &Value| crate::typed_function_body_0_3::capacity(node).unwrap_or(0);
                    input_names == ["left", "right"]
                        && output_names == ["value"]
                        && nodes.iter().all(|node| node["kind"].as_str() == Some(kind))
                        && cap(nodes[2]) >= cap(nodes[0]).saturating_add(cap(nodes[1]))
                }
                opcode if crate::typed_function_body_0_3::char_comparison_opcode(opcode) => {
                    let character = json!({"kind":"primitive","name":"char"});
                    let boolean = json!({"kind":"primitive","name":"bool"});
                    input_names == ["left", "right"]
                        && output_names == ["value"]
                        && input_types
                            .iter()
                            .all(|identity| descriptors[*identity] == character)
                        && descriptors[output_types[0]] == boolean
                }
                "char.to-u32" => {
                    input_names == ["value"]
                        && output_names == ["value"]
                        && descriptors[input_types[0]] == json!({"kind":"primitive","name":"char"})
                        && descriptors[output_types[0]] == json!({"kind":"primitive","name":"u32"})
                }
                "char.from-u32" => {
                    if input_names != ["value"]
                        || output_names != ["value"]
                        || input_types.len() != 1
                        || output_types.len() != 1
                    {
                        false
                    } else {
                        let output = &descriptors[output_types[0]];
                        descriptors[input_types[0]] == json!({"kind":"primitive","name":"u32"})
                            && output["kind"] == "option"
                            && output["value"] == json!({"kind":"primitive","name":"char"})
                    }
                }
                opcode
                    if crate::typed_function_body_0_3::integer_arithmetic_opcode(opcode)
                        || crate::typed_function_body_0_3::integer_comparison_opcode(opcode) =>
                {
                    let name = opcode.split('.').next().unwrap();
                    let integer_type = json!({"kind":"primitive","name":name});
                    let result =
                        if crate::typed_function_body_0_3::integer_comparison_opcode(opcode) {
                            json!({"kind":"primitive","name":"bool"})
                        } else {
                            integer_type.clone()
                        };
                    input_names == ["left", "right"]
                        && output_names == ["value"]
                        && input_types
                            .iter()
                            .all(|identity| descriptors[*identity] == integer_type)
                        && descriptors[output_types[0]] == result
                }
                "bool.not" => {
                    let boolean = json!({"kind":"primitive","name":"bool"});
                    input_names == ["value"]
                        && output_names == ["value"]
                        && input_types
                            .iter()
                            .chain(output_types.iter())
                            .all(|identity| descriptors[*identity] == boolean)
                }
                "bool.and" | "bool.or" => {
                    let boolean = json!({"kind":"primitive","name":"bool"});
                    input_names == ["left", "right"]
                        && output_names == ["value"]
                        && input_types
                            .iter()
                            .chain(output_types.iter())
                            .all(|identity| descriptors[*identity] == boolean)
                }
                "array.make" => {
                    let array_node = output_types.first().map(|identity| &descriptors[*identity]);
                    let element = array_node.map(|node| &node["element"]);
                    let length = array_node
                        .and_then(|node| node["length"].as_u64())
                        .and_then(|value| usize::try_from(value).ok());
                    let expected_names =
                        length
                            .filter(|length| *length == input_names.len())
                            .map(|length| {
                                (0..length)
                                    .map(|index| format!("item{index:04}"))
                                    .collect::<Vec<_>>()
                            });
                    input_names.len() == input_types.len()
                        && output_names == ["value"]
                        && array_node.is_some_and(|node| node["kind"] == "array")
                        && expected_names.is_some_and(|names| {
                            input_names == names.iter().map(String::as_str).collect::<Vec<_>>()
                        })
                        && length == Some(input_types.len())
                        && element.is_some_and(|node| {
                            input_types
                                .iter()
                                .all(|identity| descriptors[*identity] == *node)
                        })
                }
                "array.get" => {
                    let array_node = input_types.first().map(|identity| &descriptors[*identity]);
                    let selector = operation["selector"].as_u64();
                    let in_range = selector
                        .zip(array_node.and_then(|node| node["length"].as_u64()))
                        .is_some_and(|(index, length)| index < length);
                    input_names == ["value"]
                        && output_names == ["value"]
                        && array_node.is_some_and(|node| node["kind"] == "array")
                        && in_range
                        && array_node.is_some_and(|node| {
                            descriptor_identity(descriptors, &node["element"])
                                .is_ok_and(|identity| output_types == [identity.as_str()])
                        })
                }
                "record.make" => {
                    let record_node = output_types.first().map(|identity| &descriptors[*identity]);
                    let fields = record_node.and_then(|node| node["fields"].as_array());
                    input_names.len() == input_types.len()
                        && output_names == ["value"]
                        && record_node.is_some_and(|node| node["kind"] == "record")
                        && fields.is_some_and(|fields| {
                            fields.len() == input_types.len()
                                && fields.iter().zip(&input_types).zip(&input_names).all(
                                    |((field, identity), name)| {
                                        field["name"].as_str() == Some(name)
                                            && descriptor_identity(descriptors, &field["type"])
                                                .is_ok_and(|expected| expected == *identity)
                                    },
                                )
                        })
                }
                "record.get" => {
                    let record_node = input_types.first().map(|identity| &descriptors[*identity]);
                    let selected = operation["selector"].as_str().and_then(|name| {
                        record_node?["fields"]
                            .as_array()?
                            .iter()
                            .find(|field| field["name"].as_str() == Some(name))
                    });
                    input_names == ["value"]
                        && output_names == ["value"]
                        && record_node.is_some_and(|node| node["kind"] == "record")
                        && selected.is_some_and(|field| {
                            descriptor_identity(descriptors, &field["type"])
                                .is_ok_and(|identity| output_types == [identity.as_str()])
                        })
                }
                "tuple.make" => {
                    let tuple_node = output_types.first().map(|identity| &descriptors[*identity]);
                    let elements = tuple_node.and_then(|node| node["elements"].as_array());
                    let expected_names = elements.map(|elements| {
                        (0..elements.len())
                            .map(|index| format!("item{index:04}"))
                            .collect::<Vec<_>>()
                    });
                    input_names.len() == input_types.len()
                        && output_names == ["value"]
                        && tuple_node.is_some_and(|node| node["kind"] == "tuple")
                        && expected_names.is_some_and(|names| {
                            input_names == names.iter().map(String::as_str).collect::<Vec<_>>()
                        })
                        && elements.is_some_and(|elements| {
                            elements.len() == input_types.len()
                                && elements.iter().zip(&input_types).all(|(node, identity)| {
                                    descriptor_identity(descriptors, node)
                                        .is_ok_and(|expected| expected == *identity)
                                })
                        })
                }
                "tuple.get" => {
                    let tuple_node = input_types.first().map(|identity| &descriptors[*identity]);
                    let selected = operation["selector"]
                        .as_u64()
                        .and_then(|index| usize::try_from(index).ok())
                        .and_then(|index| tuple_node?["elements"].as_array()?.get(index));
                    input_names == ["value"]
                        && output_names == ["value"]
                        && tuple_node.is_some_and(|node| node["kind"] == "tuple")
                        && selected.is_some_and(|node| {
                            descriptor_identity(descriptors, node)
                                .is_ok_and(|identity| output_types == [identity.as_str()])
                        })
                }
                "variant.make" => {
                    let variant_node = output_types.first().map(|identity| &descriptors[*identity]);
                    let selected = operation["selector"].as_str().and_then(|name| {
                        variant_node?["cases"]
                            .as_array()?
                            .iter()
                            .find(|case| case["name"].as_str() == Some(name))
                    });
                    input_names == ["payload"]
                        && output_names == ["value"]
                        && variant_node.is_some_and(|node| node["kind"] == "variant")
                        && selected.is_some_and(|case| {
                            descriptor_identity(descriptors, &case["type"])
                                .is_ok_and(|identity| input_types == [identity.as_str()])
                        })
                }
                "variant.is-case" => {
                    let variant_node = input_types.first().map(|identity| &descriptors[*identity]);
                    let selected = operation["selector"].as_str().and_then(|name| {
                        variant_node?["cases"]
                            .as_array()?
                            .iter()
                            .find(|case| case["name"].as_str() == Some(name))
                    });
                    input_names == ["value"]
                        && output_names == ["value"]
                        && variant_node.is_some_and(|node| node["kind"] == "variant")
                        && selected.is_some()
                        && output_types.first().is_some_and(|identity| {
                            descriptors[*identity] == json!({"kind":"primitive","name":"bool"})
                        })
                }
                "variant.case-value" => {
                    let variant_node = input_types.first().map(|identity| &descriptors[*identity]);
                    let selected = operation["selector"].as_str().and_then(|name| {
                        variant_node?["cases"]
                            .as_array()?
                            .iter()
                            .find(|case| case["name"].as_str() == Some(name))
                    });
                    input_names == ["value"]
                        && output_names == ["value"]
                        && variant_node.is_some_and(|node| node["kind"] == "variant")
                        && selected.is_some_and(|case| {
                            descriptor_identity(descriptors, &case["type"])
                                .is_ok_and(|identity| output_types == [identity.as_str()])
                        })
                }
                "option.none" => {
                    let option_node = output_types.first().map(|identity| &descriptors[*identity]);
                    input_names.is_empty()
                        && output_names == ["value"]
                        && option_node.is_some_and(|node| node["kind"] == "option")
                }
                "option.some" => {
                    let option_node = output_types.first().map(|identity| &descriptors[*identity]);
                    input_names == ["payload"]
                        && output_names == ["value"]
                        && option_node.is_some_and(|node| node["kind"] == "option")
                        && option_node.is_some_and(|node| {
                            descriptor_identity(descriptors, &node["value"])
                                .is_ok_and(|identity| input_types == [identity.as_str()])
                        })
                }
                "option.is-some" => {
                    input_names == ["value"]
                        && output_names == ["value"]
                        && input_types
                            .first()
                            .is_some_and(|identity| descriptors[*identity]["kind"] == "option")
                        && output_types.first().is_some_and(|identity| {
                            descriptors[*identity] == json!({"kind":"primitive","name":"bool"})
                        })
                }
                "option.some-value" => {
                    let option_node = input_types.first().map(|identity| &descriptors[*identity]);
                    input_names == ["value"]
                        && output_names == ["value"]
                        && option_node.is_some_and(|node| node["kind"] == "option")
                        && option_node.is_some_and(|node| {
                            descriptor_identity(descriptors, &node["value"])
                                .is_ok_and(|identity| output_types == [identity.as_str()])
                        })
                }
                "result.ok" | "result.error" => {
                    let branch = if opcode == "result.ok" { "ok" } else { "error" };
                    let result_node = &descriptors[output_types[0]];
                    input_names == ["payload"]
                        && output_names == ["value"]
                        && result_node["kind"] == "result"
                        && descriptor_identity(descriptors, &result_node[branch])
                            .is_ok_and(|identity| identity == input_types[0])
                }
                "result.is-ok" => {
                    input_names == ["value"]
                        && output_names == ["value"]
                        && descriptors[input_types[0]]["kind"] == "result"
                        && descriptors[output_types[0]] == json!({"kind":"primitive","name":"bool"})
                }
                "result.ok-value" | "result.error-value" => {
                    let branch = if opcode == "result.ok-value" {
                        "ok"
                    } else {
                        "error"
                    };
                    let result_node = &descriptors[input_types[0]];
                    input_names == ["value"]
                        && output_names == ["value"]
                        && result_node["kind"] == "result"
                        && descriptor_identity(descriptors, &result_node[branch])
                            .is_ok_and(|identity| identity == output_types[0])
                }
                _ => {
                    let callee = operation["callee"].as_str();
                    let declaration = callee.and_then(|name| {
                        interface["functions"]
                            .as_array()?
                            .iter()
                            .find(|candidate| candidate["name"].as_str() == Some(name))
                    });
                    let signature = declaration
                        .and_then(|candidate| descriptors.get(candidate["type_sha256"].as_str()?));
                    let expected_parameters = signature.and_then(|signature| {
                        signature["parameters"].as_array().map(|parameters| {
                            parameters
                                .iter()
                                .map(|node| descriptor_identity(descriptors, node))
                                .collect::<Result<Vec<_>>>()
                        })
                    });
                    let expected_result = signature
                        .map(|signature| descriptor_identity(descriptors, &signature["result"]));
                    callee.is_some_and(|name| name != function)
                        && expected_parameters.is_some_and(|expected| {
                            expected.is_ok_and(|expected| {
                                input_types
                                    == expected.iter().map(String::as_str).collect::<Vec<_>>()
                            })
                        })
                        && output_names == ["value"]
                        && expected_result.is_some_and(|expected| {
                            expected.is_ok_and(|expected| output_types == [expected.as_str()])
                        })
                        && signature.is_some_and(|signature| signature["effects"] == json!([]))
                }
            }
        };
        if !valid {
            return Err(format!("{operation_path}: {opcode} signature mismatch"));
        }
        for (name, identity, _) in outputs {
            let origin = format!("{id}:{name}");
            if available.contains_key(&origin) {
                return Err(format!("{operation_path}: duplicate value origin {origin}"));
            }
            available.insert(origin, identity);
        }
    }
    Ok(available)
}

pub fn validate_structured_function_body_0_3(value: &Value) -> Result<()> {
    validate_structured_body(value, false)
}

pub(crate) fn validate_structured_memory_function_body_0_4(value: &Value) -> Result<()> {
    validate_structured_body(value, true)
}

fn validate_structured_body(value: &Value, memory: bool) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "interface",
            "function",
            "entry_block",
            "blocks",
            "read_only",
            "body_sha256",
        ],
        "$",
    )?;
    let expected_schema = if memory {
        "ailig.structured-memory-function-body/0.4"
    } else {
        "ailig.structured-function-body/0.3"
    };
    if root["schema"] != expected_schema || root["read_only"] != true {
        return Err("$.schema: unsupported structured function body".into());
    }
    if memory && root["interface"]["schema"] != "ailig.typed-module-interface/0.3" {
        return Err("memory body requires interface 0.3".into());
    }
    if root["interface"]["schema"] == "ailig.typed-module-interface/0.3" {
        crate::typed_module_0_2::validate_typed_module_interface_0_3(&root["interface"])?;
    } else {
        crate::typed_module_0_2::validate_typed_module_interface(&root["interface"])?;
    }
    let interface = object(&root["interface"], "$.interface")?;
    let function = identifier(&root["function"], "$.function")?;
    let declaration = array(&interface["functions"], "$.interface.functions")?
        .iter()
        .find(|candidate| candidate["name"] == function)
        .ok_or("$.function: function is not declared")?;
    let mut descriptors = BTreeMap::new();
    for descriptor in array(&interface["types"], "$.interface.types")? {
        descriptors.insert(
            text(&descriptor["type_sha256"], "$.type_sha256")?.to_owned(),
            descriptor["type"].clone(),
        );
    }
    let signature = descriptors
        .get(text(&declaration["type_sha256"], "$.function.type_sha256")?)
        .ok_or("$.function: signature is absent")?;
    if memory {
        let effects = signature["effects"]
            .as_array()
            .ok_or("invalid memory effects")?;
        if signature["abi"] != "ailig"
            || effects.iter().any(|e| {
                !matches!(
                    e.as_str(),
                    Some("memory" | "memory.unsafe" | "synchronization")
                )
            })
        {
            return Err("memory function has unsupported effects or ABI".into());
        }
        if effects.contains(&json!("memory.unsafe"))
            && !matches!(
                interface["profile"].as_str(),
                Some("systems" | "freestanding")
            )
        {
            return Err("unsafe memory effect unavailable in profile".into());
        }
        if effects.contains(&json!("synchronization"))
            && !matches!(
                interface["profile"].as_str(),
                Some("systems" | "freestanding")
            )
        {
            return Err("synchronization effect unavailable in profile".into());
        }
    }
    let parameter_types = array(&signature["parameters"], "$.signature.parameters")?
        .iter()
        .map(|node| descriptor_identity(&descriptors, node))
        .collect::<Result<Vec<_>>>()?;
    let result_type = descriptor_identity(&descriptors, &signature["result"])?;
    let blocks = array(&root["blocks"], "$.blocks")?;
    if blocks.is_empty() {
        return Err("$.blocks: must not be empty".into());
    }
    let mut names = Vec::new();
    let mut parameters = BTreeMap::<String, Vec<(String, String)>>::new();
    let mut available_by_block = BTreeMap::<String, BTreeMap<String, String>>::new();
    let mut terminators = BTreeMap::<String, &Value>::new();
    for (index, raw) in blocks.iter().enumerate() {
        let path = format!("$.blocks[{index}]");
        let block = object(raw, &path)?;
        exact(
            block,
            &["name", "parameters", "operations", "terminator"],
            &path,
        )?;
        let name = identifier(&block["name"], &format!("{path}.name"))?;
        let mut block_parameters = Vec::new();
        let mut parameter_names = Vec::new();
        for (parameter_index, raw_parameter) in
            array(&block["parameters"], &format!("{path}.parameters"))?
                .iter()
                .enumerate()
        {
            let parameter_path = format!("{path}.parameters[{parameter_index}]");
            let parameter = object(raw_parameter, &parameter_path)?;
            exact(parameter, &["name", "type_sha256"], &parameter_path)?;
            let parameter_name = identifier(&parameter["name"], &format!("{parameter_path}.name"))?;
            let identity = text(
                &parameter["type_sha256"],
                &format!("{parameter_path}.type_sha256"),
            )?
            .to_owned();
            if !descriptors.contains_key(&identity) {
                return Err(format!("{parameter_path}.type_sha256: undeclared type"));
            }
            parameter_names.push(parameter_name.clone());
            block_parameters.push((parameter_name, identity));
        }
        let mut sorted_parameter_names = parameter_names.clone();
        sorted_parameter_names.sort();
        sorted_parameter_names.dedup();
        if parameter_names != sorted_parameter_names {
            return Err(format!(
                "{path}.parameters: names must be unique and sorted"
            ));
        }
        names.push(name.clone());
        let initial = block_parameters
            .iter()
            .map(|(parameter, identity)| (format!("param:{parameter}"), identity.clone()))
            .collect();
        available_by_block.insert(
            name.clone(),
            validate_operations(
                &block["operations"],
                &format!("{path}.operations"),
                &descriptors,
                interface,
                &function,
                initial,
                memory,
            )?,
        );
        parameters.insert(name.clone(), block_parameters);
        terminators.insert(name, &block["terminator"]);
    }
    let mut sorted_names = names.clone();
    sorted_names.sort();
    sorted_names.dedup();
    if names != sorted_names {
        return Err("$.blocks: names must be unique and sorted".into());
    }
    let entry = identifier(&root["entry_block"], "$.entry_block")?;
    let entry_parameters = parameters
        .get(&entry)
        .ok_or("$.entry_block: entry block is absent")?;
    if entry_parameters
        .iter()
        .map(|(_, kind)| kind)
        .ne(parameter_types.iter())
    {
        return Err("$.entry_block: parameters differ from signature".into());
    }
    let bool_type = descriptors.iter().find_map(|(identity, node)| {
        (node["kind"] == "primitive" && node["name"] == "bool").then(|| identity.clone())
    });
    let mut graph = names
        .iter()
        .map(|name| (name.clone(), Vec::<String>::new()))
        .collect::<BTreeMap<_, _>>();

    for name in &names {
        let terminator = object(terminators[name], "$.terminator")?;
        let available = &available_by_block[name];
        let check_value = |raw: &Value, expected: &str, path: &str| -> Result<()> {
            let edge = object(raw, path)?;
            exact(edge, &["source", "type_sha256"], path)?;
            let source = text(&edge["source"], &format!("{path}.source"))?;
            let identity = text(&edge["type_sha256"], &format!("{path}.type_sha256"))?;
            if available.get(source).map(String::as_str) != Some(identity) || identity != expected {
                return Err(format!("{path}: unknown or mistyped source"));
            }
            Ok(())
        };
        let check_edge = |target: &str, raw: &Value, path: &str| -> Result<()> {
            let target_parameters = parameters
                .get(target)
                .ok_or_else(|| format!("{path}: target is absent"))?;
            let arguments = array(raw, path)?;
            if arguments.len() != target_parameters.len() {
                return Err(format!("{path}: argument count mismatch"));
            }
            for (index, (argument, (_, expected))) in
                arguments.iter().zip(target_parameters).enumerate()
            {
                check_value(argument, expected, &format!("{path}[{index}]"))?;
            }
            Ok(())
        };
        match text(&terminator["kind"], "$.terminator.kind")? {
            "return" => {
                exact(terminator, &["kind", "value"], "$.terminator")?;
                check_value(&terminator["value"], &result_type, "$.terminator.value")?;
            }
            "jump" => {
                exact(terminator, &["kind", "target", "arguments"], "$.terminator")?;
                let target = identifier(&terminator["target"], "$.terminator.target")?;
                check_edge(&target, &terminator["arguments"], "$.terminator.arguments")?;
                graph.get_mut(name).unwrap().push(target);
            }
            "branch" => {
                let bool_type = bool_type
                    .as_ref()
                    .ok_or("branch requires declared bool type")?;
                exact(
                    terminator,
                    &[
                        "kind",
                        "condition",
                        "true_target",
                        "true_arguments",
                        "false_target",
                        "false_arguments",
                    ],
                    "$.terminator",
                )?;
                check_value(
                    &terminator["condition"],
                    bool_type,
                    "$.terminator.condition",
                )?;
                let yes = identifier(&terminator["true_target"], "$.terminator.true_target")?;
                let no = identifier(&terminator["false_target"], "$.terminator.false_target")?;
                if yes == no {
                    return Err("$.terminator: branch targets must be distinct".into());
                }
                check_edge(
                    &yes,
                    &terminator["true_arguments"],
                    "$.terminator.true_arguments",
                )?;
                check_edge(
                    &no,
                    &terminator["false_arguments"],
                    "$.terminator.false_arguments",
                )?;
                graph.get_mut(name).unwrap().extend([yes, no]);
            }
            _ => return Err("$.terminator.kind: unsupported terminator".into()),
        }
    }
    let mut reached = BTreeSet::new();
    let mut pending = vec![entry.clone()];
    while let Some(name) = pending.pop() {
        if !reached.insert(name.clone()) {
            continue;
        }
        pending.extend(graph[&name].iter().cloned());
    }
    let reachable = graph
        .iter()
        .filter(|(name, _)| reached.contains(*name))
        .map(|(name, children)| (name.clone(), children.clone()))
        .collect();
    crate::graph_order_0_4::order(&reachable, "$.blocks", "block graph")?;
    if reached.len() != names.len() {
        return Err("$.blocks: every block must be reachable".into());
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("body_sha256");
    if text(&root["body_sha256"], "$.body_sha256")? != canonical_hash(&unsigned)? {
        return Err("$.body_sha256: structured body identity mismatch".into());
    }
    Ok(())
}

pub fn build_structured_execution_requirements_0_3(body: &Value) -> Result<Value> {
    validate_structured_function_body_0_3(body)?;
    if crate::recursive_graph_0_4::contains(&body["interface"]["types"]) {
        return Err("recursive graphs require linked executor".into());
    }
    let blocks = array(&body["blocks"], "$.blocks")?
        .iter()
        .map(|block| (block["name"].as_str().unwrap().to_owned(), block))
        .collect::<BTreeMap<_, _>>();
    let widths = array(&body["interface"]["types"], "$.interface.types")?
        .iter()
        .filter_map(|descriptor| {
            let width = semantic_width_0_3(&descriptor["type"]).ok()?;
            Some((
                descriptor["type_sha256"].as_str().unwrap().to_owned(),
                width,
            ))
        })
        .collect::<BTreeMap<_, u64>>();
    fn derive(
        name: &str,
        blocks: &BTreeMap<String, &Value>,
        widths: &BTreeMap<String, u64>,
        memo: &mut BTreeMap<String, (u64, u64, u64)>,
    ) -> Result<(u64, u64, u64)> {
        if let Some(requirement) = memo.get(name) {
            return Ok(*requirement);
        }
        let block = blocks[name];
        let operations = array(&block["operations"], "$.operations")?;
        let local_operations = operations.len() as u64;
        let mut local_live = parameter_width(array(&block["parameters"], "$.parameters")?, widths)?;
        let mut local_peak = local_live;
        for operation in operations {
            local_live = add_cost(
                local_live,
                parameter_width(array(&operation["outputs"], "$.outputs")?, widths)?,
            )?;
            local_peak = local_peak.max(local_live);
        }
        let terminator = &block["terminator"];
        let downstream = match terminator["kind"].as_str().unwrap() {
            "return" => (0, 0, 0),
            "jump" => derive(terminator["target"].as_str().unwrap(), blocks, widths, memo)?,
            _ => {
                let yes = derive(
                    terminator["true_target"].as_str().unwrap(),
                    blocks,
                    widths,
                    memo,
                )?;
                let no = derive(
                    terminator["false_target"].as_str().unwrap(),
                    blocks,
                    widths,
                    memo,
                )?;
                (yes.0.max(no.0), yes.1.max(no.1), yes.2.max(no.2))
            }
        };
        let result = (
            add_cost(local_operations, downstream.0)?,
            add_cost(add_cost(local_operations, 1)?, downstream.1)?,
            local_peak.max(downstream.2),
        );
        memo.insert(name.into(), result);
        Ok(result)
    }
    let entry = body["entry_block"].as_str().unwrap();
    let mut memo = BTreeMap::new();
    for name in crate::graph_order_0_4::blocks(body)? {
        derive(&name, &blocks, &widths, &mut memo)?;
    }
    let (operations, trace, peak) = memo[entry];
    let arguments = parameter_width(
        array(&blocks[entry]["parameters"], "$.parameters")?,
        &widths,
    )?;
    let mut requirements = json!({
        "schema": "ailig.structured-execution-requirements/0.3",
        "body_sha256": body["body_sha256"],
        "max_operations": operations,
        "max_trace_entries": trace,
        "argument_bytes": arguments,
        "peak_live_value_bytes": peak,
        "read_only": true
    });
    requirements["requirements_sha256"] = Value::String(canonical_hash(&requirements)?);
    Ok(requirements)
}

#[derive(Clone, Copy)]
struct StructuredLimits {
    operations: u64,
    trace: u64,
    argument_bytes: u64,
    live_value_bytes: u64,
}

pub fn validate_structured_execution_limits_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "max_operations",
            "max_trace_entries",
            "max_argument_bytes",
            "max_live_value_bytes",
            "read_only",
            "limits_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.structured-execution-limits/0.3" || root["read_only"] != true {
        return Err("$.schema: unsupported structured limits".into());
    }
    for member in [
        "max_operations",
        "max_trace_entries",
        "max_argument_bytes",
        "max_live_value_bytes",
    ] {
        if root[member]
            .as_u64()
            .is_none_or(|limit| limit > 1_000_000_000)
        {
            return Err(format!("$.{member}: limit outside supported range"));
        }
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("limits_sha256");
    if root["limits_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.limits_sha256: structured limits identity mismatch".into());
    }
    Ok(())
}

pub fn build_structured_execution_limits_0_3(
    max_operations: u64,
    max_trace_entries: u64,
    max_argument_bytes: u64,
    max_live_value_bytes: u64,
) -> Result<Value> {
    let mut limits = json!({
        "schema": "ailig.structured-execution-limits/0.3",
        "max_operations": max_operations,
        "max_trace_entries": max_trace_entries,
        "max_argument_bytes": max_argument_bytes,
        "max_live_value_bytes": max_live_value_bytes,
        "read_only": true
    });
    limits["limits_sha256"] = Value::String(canonical_hash(&limits)?);
    validate_structured_execution_limits_0_3(&limits)?;
    Ok(limits)
}

pub fn validate_structured_execution_outcome_0_3(value: &Value) -> Result<()> {
    let root = object(value, "$")?;
    exact(
        root,
        &[
            "schema",
            "body_sha256",
            "arguments_sha256",
            "limits",
            "status",
            "receipt",
            "failure",
            "effects",
            "read_only",
            "outcome_sha256",
        ],
        "$",
    )?;
    if root["schema"] != "ailig.structured-execution-outcome/0.3"
        || root["read_only"] != true
        || root["effects"] != json!([])
    {
        return Err("$.schema: unsupported structured outcome".into());
    }
    validate_structured_execution_limits_0_3(&root["limits"])?;
    match root["status"].as_str() {
        Some("succeeded") => {
            if !root["receipt"].is_object() || !root["failure"].is_null() {
                return Err("$.status: successful outcome shape mismatch".into());
            }
            if root["receipt"]["body_sha256"] != root["body_sha256"] {
                return Err("$.receipt: body binding mismatch".into());
            }
        }
        Some("failed") => {
            let failure = object(&root["failure"], "$.failure")?;
            exact(failure, &["phase", "code"], "$.failure")?;
            let pair = (
                failure["phase"].as_str().unwrap_or(""),
                failure["code"].as_str().unwrap_or(""),
            );
            if !matches!(
                pair,
                ("validation", "invalid_body")
                    | ("argument", "invalid_arguments")
                    | ("execution", "arithmetic_overflow")
                    | ("resource", "operation_budget_exceeded")
                    | ("resource", "trace_budget_exceeded")
                    | ("resource", "argument_bytes_exceeded")
                    | ("resource", "live_value_bytes_exceeded")
            ) || !root["receipt"].is_null()
            {
                return Err("$.failure: unsupported structured failure".into());
            }
        }
        _ => return Err("$.status: unknown structured outcome status".into()),
    }
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("outcome_sha256");
    if root["outcome_sha256"].as_str() != Some(&canonical_hash(&unsigned)?) {
        return Err("$.outcome_sha256: structured outcome identity mismatch".into());
    }
    Ok(())
}

pub fn execute_structured_function_body_outcome_0_3(
    body: &Value,
    arguments: &[Value],
    limits: &Value,
) -> Result<Value> {
    validate_structured_execution_limits_0_3(limits)?;
    let arguments_sha256 = canonical_hash(&Value::Array(arguments.to_vec()))?;
    let supplied_body_sha256 = canonical_hash(body)?;
    let (body_sha256, receipt, failure) = if validate_structured_function_body_0_3(body).is_err() {
        (
            supplied_body_sha256,
            Value::Null,
            json!({"phase": "validation", "code": "invalid_body"}),
        )
    } else {
        let body_sha256 = body["body_sha256"].as_str().unwrap().to_owned();
        match execute_structured_function_body_bounded_0_3(body, arguments, limits) {
            Ok(receipt) => (body_sha256, receipt, Value::Null),
            Err(error) => {
                let failure = match error.as_str() {
                    "resource:operation_budget_exceeded" => {
                        json!({"phase": "resource", "code": "operation_budget_exceeded"})
                    }
                    "resource:trace_budget_exceeded" => {
                        json!({"phase": "resource", "code": "trace_budget_exceeded"})
                    }
                    "resource:argument_bytes_exceeded" => {
                        json!({"phase": "resource", "code": "argument_bytes_exceeded"})
                    }
                    "resource:live_value_bytes_exceeded" => {
                        json!({"phase": "resource", "code": "live_value_bytes_exceeded"})
                    }
                    "checked integer overflow" | "i64 arithmetic overflow" => {
                        json!({"phase": "execution", "code": "arithmetic_overflow"})
                    }
                    _ => {
                        json!({"phase": "argument", "code": "invalid_arguments"})
                    }
                };
                (body_sha256, Value::Null, failure)
            }
        }
    };
    let succeeded = failure.is_null();
    let mut outcome = json!({
        "schema": "ailig.structured-execution-outcome/0.3",
        "body_sha256": body_sha256,
        "arguments_sha256": arguments_sha256,
        "limits": limits,
        "status": if succeeded { "succeeded" } else { "failed" },
        "receipt": receipt,
        "failure": failure,
        "effects": [],
        "read_only": true
    });
    outcome["outcome_sha256"] = Value::String(canonical_hash(&outcome)?);
    validate_structured_execution_outcome_0_3(&outcome)?;
    Ok(outcome)
}

pub fn execute_structured_function_body_0_3(body: &Value, arguments: &[Value]) -> Result<Value> {
    execute_structured_internal(
        body,
        arguments,
        StructuredLimits {
            operations: 1_000_000_000,
            trace: 1_000_000_000,
            argument_bytes: 1_000_000_000,
            live_value_bytes: 1_000_000_000,
        },
    )
}

pub fn execute_structured_function_body_bounded_0_3(
    body: &Value,
    arguments: &[Value],
    limits: &Value,
) -> Result<Value> {
    validate_structured_execution_limits_0_3(limits)?;
    execute_structured_internal(
        body,
        arguments,
        StructuredLimits {
            operations: limits["max_operations"].as_u64().unwrap(),
            trace: limits["max_trace_entries"].as_u64().unwrap(),
            argument_bytes: limits["max_argument_bytes"].as_u64().unwrap(),
            live_value_bytes: limits["max_live_value_bytes"].as_u64().unwrap(),
        },
    )
}

fn execute_structured_internal(
    body: &Value,
    arguments: &[Value],
    limits: StructuredLimits,
) -> Result<Value> {
    validate_structured_function_body_0_3(body)?;
    if crate::recursive_graph_0_4::contains(&body["interface"]["types"]) {
        return Err("recursive graphs require linked executor".into());
    }
    let blocks = array(&body["blocks"], "$.blocks")?
        .iter()
        .map(|block| (block["name"].as_str().unwrap().to_owned(), block))
        .collect::<BTreeMap<_, _>>();
    let descriptors = array(&body["interface"]["types"], "$.interface.types")?
        .iter()
        .map(|descriptor| {
            (
                descriptor["type_sha256"].as_str().unwrap().to_owned(),
                &descriptor["type"],
            )
        })
        .collect::<BTreeMap<_, _>>();
    let mut current = blocks[body["entry_block"].as_str().unwrap()];
    let mut values = Vec::new();
    let mut operation_count = 0_u64;
    let mut trace_count = 0_u64;
    let semantic_width =
        |identity: &str| -> Result<u64> { semantic_width_0_3(descriptors[identity]) };
    let entry_parameters = array(&current["parameters"], "$.parameters")?;
    if arguments.len() != entry_parameters.len() {
        return Err("$.arguments: argument count mismatch".into());
    }
    for (index, (argument, parameter)) in arguments.iter().zip(entry_parameters).enumerate() {
        if argument["type_sha256"] != parameter["type_sha256"] {
            return Err("$.arguments: argument type mismatch".into());
        }
        let identity = argument["type_sha256"].as_str().unwrap();
        let node = descriptors[identity];
        let name = node["name"].as_str().unwrap_or("");
        let valid = match name {
            "bool" => argument["value"].is_boolean(),
            "f32" | "f64" => {
                crate::float_bounded_0_4::validate_value(&argument["value"], node).is_ok()
            }
            "char" => crate::validate_char_value_0_3(&argument["value"], "$.argument").is_ok(),
            "i32" => argument["value"]
                .as_i64()
                .is_some_and(|value| i32::try_from(value).is_ok()),
            "i64" => argument["value"].as_i64().is_some(),
            "u64" => argument["value"].as_u64().is_some(),
            _ if matches!(node["kind"].as_str(), Some("bytes" | "string")) => {
                crate::typed_function_body_0_3::bounded_literal(
                    &argument["value"],
                    node,
                    "$.argument",
                )
                .is_ok()
            }
            _ if matches!(
                node["kind"].as_str(),
                Some("array" | "record" | "tuple" | "variant" | "option" | "result")
            ) =>
            {
                crate::result_value_0_3::validate_typed_runtime_value_0_3(&argument["value"], node)
                    .is_ok()
            }
            _ => false,
        };
        if !valid {
            return Err(format!(
                "$.arguments[{index}].value: value differs from {name}"
            ));
        }
        values.push(argument["value"].clone());
    }
    let argument_bytes = entry_parameters
        .iter()
        .map(|parameter| semantic_width(parameter["type_sha256"].as_str().unwrap()))
        .collect::<Result<Vec<_>>>()?
        .into_iter()
        .try_fold(0u64, add_cost)?;
    if argument_bytes > limits.argument_bytes {
        return Err("resource:argument_bytes_exceeded".into());
    }
    let mut trace = Vec::new();
    let result;
    loop {
        let parameters = array(&current["parameters"], "$.parameters")?;
        let mut available = parameters
            .iter()
            .zip(&values)
            .map(|(parameter, value)| {
                (
                    format!("param:{}", parameter["name"].as_str().unwrap()),
                    value.clone(),
                )
            })
            .collect::<BTreeMap<_, _>>();
        let mut live_bytes = parameters
            .iter()
            .map(|parameter| semantic_width(parameter["type_sha256"].as_str().unwrap()))
            .collect::<Result<Vec<_>>>()?
            .into_iter()
            .try_fold(0u64, add_cost)?;
        if live_bytes > limits.live_value_bytes {
            return Err("resource:live_value_bytes_exceeded".into());
        }
        for operation in array(&current["operations"], "$.operations")? {
            operation_count += 1;
            if operation_count > limits.operations {
                return Err("resource:operation_budget_exceeded".into());
            }
            let resolved = array(&operation["inputs"], "$.operation.inputs")?
                .iter()
                .map(|port| {
                    port.get("source")
                        .map(|source| available[source.as_str().unwrap()].clone())
                        .unwrap_or_else(|| port["literal"].clone())
                })
                .collect::<Vec<_>>();
            let opcode = operation["op"].as_str().unwrap();
            let named = array(&operation["inputs"], "$.operation.inputs")?
                .iter()
                .enumerate()
                .map(|(index, port)| (port["name"].as_str().unwrap(), resolved[index].clone()))
                .collect::<BTreeMap<_, _>>();
            let produced = match opcode {
                op if crate::systems_integer_0_4::types(op).is_some() => {
                    crate::systems_integer_0_4::execute(op, &named)?
                }
                op if crate::float_bounded_0_4::parts(op).is_some() => {
                    crate::float_bounded_0_4::execute(op, &named)?
                }
                op if crate::float_bounded_0_4::constant(op) => resolved[0].clone(),
                opcode
                    if matches!(
                        opcode,
                        "const.int" | "const.bool" | "const.bytes" | "const.string" | "const.char"
                    ) || crate::typed_function_body_0_3::integer_constant_opcode(opcode) =>
                {
                    resolved[0].clone()
                }
                "arith.add" => Value::from(
                    resolved[0]
                        .as_i64()
                        .unwrap()
                        .checked_add(resolved[1].as_i64().unwrap())
                        .ok_or("checked integer overflow")?,
                ),
                "arith.sub" => Value::from(
                    resolved[0]
                        .as_i64()
                        .unwrap()
                        .checked_sub(resolved[1].as_i64().unwrap())
                        .ok_or("checked integer overflow")?,
                ),
                "arith.mul" => Value::from(
                    resolved[0]
                        .as_i64()
                        .unwrap()
                        .checked_mul(resolved[1].as_i64().unwrap())
                        .ok_or("checked integer overflow")?,
                ),
                "cmp.eq" => Value::Bool(resolved[0] == resolved[1]),
                "cmp.lt" => {
                    Value::Bool(resolved[0].as_i64().unwrap() < resolved[1].as_i64().unwrap())
                }
                "value.select" => {
                    if resolved[0].as_bool().unwrap() {
                        resolved[2].clone()
                    } else {
                        resolved[1].clone()
                    }
                }
                "bytes.length" => {
                    Value::from(crate::bounded_executor_0_3::decode(&named["value"])?.len() as u64)
                }
                "string.byte-length" => {
                    Value::from(named["value"].as_str().ok_or("string required")?.len() as u64)
                }
                "bytes.eq" | "string.eq" => Value::Bool(named["left"] == named["right"]),
                "bytes.concat" => {
                    let mut joined = crate::bounded_executor_0_3::decode(&named["left"])?;
                    joined.extend(crate::bounded_executor_0_3::decode(&named["right"])?);
                    json!({"bytes":crate::bounded_executor_0_3::encode_base64url(&joined)})
                }
                "string.concat" => Value::String(format!(
                    "{}{}",
                    named["left"].as_str().ok_or("string required")?,
                    named["right"].as_str().ok_or("string required")?
                )),
                opcode if crate::typed_function_body_0_3::char_comparison_opcode(opcode) => {
                    Value::Bool(crate::compare_char_0_3(
                        opcode,
                        &named["left"],
                        &named["right"],
                        "$.execution",
                    )?)
                }
                "char.to-u32" => {
                    Value::from(crate::char_to_u32_0_3(&named["value"], "$.execution")?)
                }
                "char.from-u32" => crate::char_from_u32_0_3(&named["value"], "$.execution")?,
                opcode
                    if crate::typed_function_body_0_3::integer_arithmetic_opcode(opcode)
                        || crate::typed_function_body_0_3::integer_comparison_opcode(opcode) =>
                {
                    crate::typed_function_body_0_3::execute_integer_binary(
                        opcode,
                        &named["left"],
                        &named["right"],
                    )?
                }
                "tuple.make" => Value::Array(resolved.clone()),
                "tuple.get" => {
                    let index = operation["selector"]
                        .as_u64()
                        .and_then(|value| usize::try_from(value).ok())
                        .ok_or("tuple selector required")?;
                    named["value"]
                        .as_array()
                        .and_then(|value| value.get(index))
                        .cloned()
                        .ok_or("tuple selector out of range")?
                }
                "variant.make" => json!({
                    "case": operation["selector"],
                    "value": named["payload"]
                }),
                "variant.is-case" => Value::Bool(named["value"]["case"] == operation["selector"]),
                "variant.case-value" => {
                    if named["value"]["case"] != operation["selector"] {
                        return Err(format!(
                            "Variant case is not {}",
                            operation["selector"].as_str().unwrap_or("<invalid>")
                        ));
                    }
                    named["value"]["value"].clone()
                }
                "option.none" => json!({"case":"none"}),
                "option.some" => json!({
                    "case":"some",
                    "value": named["payload"]
                }),
                "option.is-some" => Value::Bool(named["value"]["case"] == "some"),
                "option.some-value" => {
                    if named["value"]["case"] != "some" {
                        return Err("Option case is not some".into());
                    }
                    named["value"]["value"].clone()
                }
                "bool.not" => Value::Bool(!named["value"].as_bool().unwrap()),
                "bool.and" => Value::Bool(
                    named["left"].as_bool().unwrap() && named["right"].as_bool().unwrap(),
                ),
                "bool.or" => Value::Bool(
                    named["left"].as_bool().unwrap() || named["right"].as_bool().unwrap(),
                ),
                _ => return Err(format!("unsupported structured opcode {opcode}")),
            };
            let output = &operation["outputs"][0];
            let identity = output["type_sha256"].as_str().unwrap();
            let output_node = descriptors[identity];
            let type_name = output_node["name"].as_str().unwrap_or("");
            if type_name == "i32"
                && produced
                    .as_i64()
                    .is_none_or(|value| i32::try_from(value).is_err())
            {
                return Err("checked integer overflow".into());
            }
            if matches!(
                output_node["kind"].as_str(),
                Some("array" | "record" | "tuple" | "variant" | "option" | "result")
            ) {
                crate::result_value_0_3::validate_typed_runtime_value_0_3(&produced, output_node)?;
            } else {
                crate::typed_function_body_0_3::bounded_literal(
                    &produced,
                    output_node,
                    "$.operation.result",
                )
                .or_else(|error| {
                    if matches!(type_name, "i32" | "i64") {
                        Ok(())
                    } else {
                        Err(error)
                    }
                })?;
            }
            available.insert(
                format!(
                    "{}:{}",
                    operation["id"].as_str().unwrap(),
                    output["name"].as_str().unwrap()
                ),
                produced,
            );
            live_bytes = add_cost(live_bytes, semantic_width(identity)?)?;
            if live_bytes > limits.live_value_bytes {
                return Err("resource:live_value_bytes_exceeded".into());
            }
            trace.push(json!({
                "block": current["name"],
                "operation": operation["id"],
                "op": operation["op"]
            }));
            trace_count += 1;
            if trace_count > limits.trace {
                return Err("resource:trace_budget_exceeded".into());
            }
        }
        let terminator = &current["terminator"];
        let kind = terminator["kind"].as_str().unwrap();
        if kind == "return" {
            let returned = &terminator["value"];
            result = json!({
                "type_sha256": returned["type_sha256"],
                "value": available[returned["source"].as_str().unwrap()]
            });
            trace.push(
                json!({"block": current["name"], "terminator": "return", "target": Value::Null}),
            );
            trace_count += 1;
            if trace_count > limits.trace {
                return Err("resource:trace_budget_exceeded".into());
            }
            break;
        }
        let (target, edge) = if kind == "jump" {
            (
                terminator["target"].as_str().unwrap(),
                &terminator["arguments"],
            )
        } else if available[terminator["condition"]["source"].as_str().unwrap()] == true {
            (
                terminator["true_target"].as_str().unwrap(),
                &terminator["true_arguments"],
            )
        } else {
            (
                terminator["false_target"].as_str().unwrap(),
                &terminator["false_arguments"],
            )
        };
        trace.push(json!({"block": current["name"], "terminator": kind, "target": target}));
        trace_count += 1;
        if trace_count > limits.trace {
            return Err("resource:trace_budget_exceeded".into());
        }
        values = array(edge, "$.edge")?
            .iter()
            .map(|argument| available[argument["source"].as_str().unwrap()].clone())
            .collect();
        current = blocks[target];
    }
    let mut receipt = json!({
        "schema": "ailig.structured-execution-receipt/0.3",
        "body_sha256": body["body_sha256"],
        "function": body["function"],
        "arguments": arguments,
        "result": result,
        "trace": trace,
        "effects": [],
        "read_only": true
    });
    let identity = canonical_hash(&receipt)?;
    receipt["execution_sha256"] = Value::String(identity);
    Ok(receipt)
}
