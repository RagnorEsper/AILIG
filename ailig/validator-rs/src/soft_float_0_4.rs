//! Candidate exact rational binary32/binary64 core. Not yet admitted by CIR.
use num_bigint::BigInt;
use num_rational::BigRational;
use num_traits::{Signed, ToPrimitive, Zero};

pub fn from_decimal(width: u32, text: &str) -> Result<String, String> {
    format(width)?;
    if text.len() > 128 || !text.is_ascii() {
        return Err("invalid bounded decimal literal".into());
    }
    let negative = text.starts_with('-');
    let magnitude = text.strip_prefix('-').unwrap_or(text);
    let (mantissa, exponent) = magnitude.split_once(['e', 'E']).unwrap_or((magnitude, "0"));
    let exponent_magnitude = exponent.strip_prefix(['-', '+']).unwrap_or(exponent);
    let integer_digits = |s: &str| {
        !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit()) && (s == "0" || !s.starts_with('0'))
    };
    if !integer_digits(exponent_magnitude) {
        return Err("invalid bounded decimal literal".into());
    }
    let exponent = exponent
        .parse::<i32>()
        .map_err(|_| "decimal exponent exceeds 5000")?;
    if !(-5000..=5000).contains(&exponent) {
        return Err("decimal exponent exceeds 5000".into());
    }
    let (whole, fraction) = mantissa.split_once('.').unwrap_or((mantissa, ""));
    if !integer_digits(whole)
        || (mantissa.contains('.')
            && (fraction.is_empty() || !fraction.bytes().all(|b| b.is_ascii_digit())))
    {
        return Err("invalid bounded decimal literal".into());
    }
    let coefficient = format!("{whole}{fraction}")
        .parse::<BigInt>()
        .map_err(|_| "invalid bounded decimal literal")?;
    let coefficient = if negative { -coefficient } else { coefficient };
    let power = exponent - fraction.len() as i32;
    let ten = BigInt::from(10).pow(power.unsigned_abs());
    let value = if power >= 0 {
        BigRational::from_integer(coefficient * ten)
    } else {
        BigRational::new(coefficient, ten)
    };
    Ok(rounded(width, value, negative))
}

pub fn predicate(width: u32, opcode: &str, bits: &str) -> Result<bool, String> {
    let raw = validate_bits(width, bits)?;
    let class = kind(width, raw);
    Ok(match opcode {
        "is-sign-negative" => raw >> (width - 1) != 0,
        "is-finite" => !matches!(class, "nan" | "infinity"),
        "is-nan" => class == "nan",
        "is-infinite" => class == "infinity",
        "is-normal" => class == "normal",
        "is-subnormal" => class == "subnormal",
        "is-zero" => class == "zero",
        _ => return Err("unsupported floating predicate".into()),
    })
}

pub fn convert_width(source: u32, target: u32, bits: &str) -> Result<String, String> {
    format(target)?;
    let raw = validate_bits(source, bits)?;
    let sign = raw >> (source - 1) != 0;
    Ok(match kind(source, raw) {
        "nan" => nan(target),
        "infinity" => special(target, sign, true),
        _ => rounded(target, ratio(source, raw), sign),
    })
}

pub fn from_integer(width: u32, value: &BigInt) -> Result<String, String> {
    format(width)?;
    if value < &-(BigInt::from(1) << 127usize) || value >= &(BigInt::from(1) << 128usize) {
        return Err("expected integer in supported 128-bit range".into());
    }
    Ok(rounded(
        width,
        BigRational::from_integer(value.clone()),
        false,
    ))
}

pub fn to_integer(width: u32, bits: &str, signed: bool, target: u32) -> Result<BigInt, String> {
    if !matches!(target, 8 | 16 | 32 | 64 | 128) {
        return Err("invalid integer target".into());
    }
    let raw = validate_bits(width, bits)?;
    if matches!(kind(width, raw), "nan" | "infinity") {
        return Err("nonfinite integer conversion".into());
    }
    let value = ratio(width, raw).to_integer();
    let lower = if signed {
        -(BigInt::from(1) << (target - 1) as usize)
    } else {
        BigInt::zero()
    };
    let upper = (BigInt::from(1) << (target - u32::from(signed)) as usize) - 1;
    if value < lower || value > upper {
        return Err("integer conversion overflow".into());
    }
    Ok(value)
}

fn format(width: u32) -> Result<(u32, u32, i32), String> {
    match width {
        32 => Ok((23, 8, 127)),
        64 => Ok((52, 11, 1023)),
        _ => Err("width must be 32 or 64".into()),
    }
}
pub fn validate_bits(width: u32, bits: &str) -> Result<u64, String> {
    format(width)?;
    if bits.len() != width as usize / 4
        || !bits
            .bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
    {
        return Err("expected fixed-width lowercase hexadecimal".into());
    }
    u64::from_str_radix(bits, 16).map_err(|e| e.to_string())
}
fn hex(width: u32, raw: u64) -> String {
    format!("{:0digits$x}", raw, digits = width as usize / 4)
}
fn kind(width: u32, raw: u64) -> &'static str {
    let (f, e, _) = format(width).unwrap();
    let fraction = raw & ((1u64 << f) - 1);
    let exponent = (raw >> f) & ((1u64 << e) - 1);
    if exponent == (1u64 << e) - 1 {
        if fraction == 0 { "infinity" } else { "nan" }
    } else if exponent == 0 {
        if fraction == 0 { "zero" } else { "subnormal" }
    } else {
        "normal"
    }
}
pub fn classify(width: u32, bits: &str) -> Result<&'static str, String> {
    Ok(kind(width, validate_bits(width, bits)?))
}
fn nan(width: u32) -> String {
    if width == 32 {
        "7fc00000"
    } else {
        "7ff8000000000000"
    }
    .into()
}
pub fn normalize_nan(width: u32, bits: &str) -> Result<String, String> {
    Ok(if classify(width, bits)? == "nan" {
        nan(width)
    } else {
        bits.into()
    })
}
fn special(width: u32, sign: bool, infinite: bool) -> String {
    let (f, e, _) = format(width).unwrap();
    hex(
        width,
        ((sign as u64) << (width - 1)) | if infinite { ((1u64 << e) - 1) << f } else { 0 },
    )
}
pub fn unary(width: u32, op: &str, bits: &str) -> Result<String, String> {
    let raw = validate_bits(width, bits)?;
    if !matches!(op, "neg" | "abs") {
        return Err("unsupported unary operation".into());
    }
    if kind(width, raw) == "nan" {
        return Ok(nan(width));
    }
    let sign = 1u64 << (width - 1);
    Ok(hex(
        width,
        if op == "neg" { raw ^ sign } else { raw & !sign },
    ))
}
fn ratio(width: u32, raw: u64) -> BigRational {
    let (f, e, b) = format(width).unwrap();
    let exponent = ((raw >> f) & ((1u64 << e) - 1)) as i32;
    let fraction = raw & ((1u64 << f) - 1);
    let significand = if exponent == 0 {
        fraction
    } else {
        fraction | (1u64 << f)
    };
    let power = (if exponent == 0 { 1 - b } else { exponent - b }) - f as i32;
    let n = BigInt::from(significand);
    let one = BigInt::from(1);
    let result = if power >= 0 {
        BigRational::new(n << (power as usize), one)
    } else {
        BigRational::new(n, one << ((-power) as usize))
    };
    if raw >> (width - 1) != 0 {
        -result
    } else {
        result
    }
}
fn rounded_integer(mut n: BigInt, mut d: BigInt, power: i32) -> BigInt {
    if power < 0 {
        n <<= (-power) as usize
    } else {
        d <<= power as usize
    };
    let q = &n / &d;
    let r = &n % &d;
    let twice = r * 2;
    if twice > d || (twice == d && (&q % 2u32) != BigInt::zero()) {
        q + 1
    } else {
        q
    }
}
fn rounded(width: u32, value: BigRational, negative_zero: bool) -> String {
    if value.is_zero() {
        return special(width, negative_zero, false);
    }
    let sign = value.is_negative();
    let n = value.numer().abs();
    let d = value.denom().clone();
    let (f, _, bias) = format(width).unwrap();
    let mut exponent = n.bits() as i32 - d.bits() as i32;
    let less = if exponent >= 0 {
        n < (&d << (exponent as usize))
    } else {
        (&n << ((-exponent) as usize)) < d
    };
    if less {
        exponent -= 1;
    }
    if exponent > bias {
        return special(width, sign, true);
    }
    let raw = if exponent < 1 - bias {
        rounded_integer(n, d, 1 - bias - f as i32).to_u64().unwrap()
    } else {
        let mut significand = rounded_integer(n, d, exponent - f as i32).to_u64().unwrap();
        if significand == 1u64 << (f + 1) {
            significand >>= 1;
            exponent += 1;
        }
        if exponent > bias {
            return special(width, sign, true);
        }
        (((exponent + bias) as u64) << f) | (significand - (1u64 << f))
    };
    hex(width, raw | ((sign as u64) << (width - 1)))
}
pub fn binary(width: u32, op: &str, left: &str, right: &str) -> Result<String, String> {
    let l = validate_bits(width, left)?;
    let r = validate_bits(width, right)?;
    if !matches!(op, "add" | "sub" | "mul" | "div") {
        return Err("unsupported binary operation".into());
    }
    let lk = kind(width, l);
    let rk = kind(width, r);
    if lk == "nan" || rk == "nan" {
        return Ok(nan(width));
    }
    if op == "sub" {
        return binary(width, "add", left, &hex(width, r ^ (1u64 << (width - 1))));
    }
    let ls = l >> (width - 1) != 0;
    let rs = r >> (width - 1) != 0;
    let sign = ls != rs;
    let result = match op {
        "add" => {
            if lk == "infinity" && rk == "infinity" {
                if sign {
                    nan(width)
                } else {
                    special(width, ls, true)
                }
            } else if lk == "infinity" || rk == "infinity" {
                special(width, if lk == "infinity" { ls } else { rs }, true)
            } else {
                rounded(width, ratio(width, l) + ratio(width, r), ls && rs)
            }
        }
        "mul" => {
            if lk == "infinity" || rk == "infinity" {
                if lk == "zero" || rk == "zero" {
                    nan(width)
                } else {
                    special(width, sign, true)
                }
            } else {
                rounded(width, ratio(width, l) * ratio(width, r), sign)
            }
        }
        _ => {
            if (lk == "infinity" && rk == "infinity") || (lk == "zero" && rk == "zero") {
                nan(width)
            } else if lk == "infinity" || rk == "zero" {
                special(width, sign, true)
            } else if rk == "infinity" || lk == "zero" {
                special(width, sign, false)
            } else {
                rounded(width, ratio(width, l) / ratio(width, r), sign)
            }
        }
    };
    Ok(result)
}
pub fn compare(width: u32, op: &str, left: &str, right: &str) -> Result<bool, String> {
    let l = validate_bits(width, left)?;
    let r = validate_bits(width, right)?;
    if !matches!(op, "eq" | "ne" | "lt" | "le" | "gt" | "ge") {
        return Err("unsupported comparison".into());
    }
    let lk = kind(width, l);
    let rk = kind(width, r);
    if lk == "nan" || rk == "nan" {
        return Ok(op == "ne");
    }
    let ls = l >> (width - 1) != 0;
    let rs = r >> (width - 1) != 0;
    let order = if lk == "zero" && rk == "zero" {
        std::cmp::Ordering::Equal
    } else if ls != rs {
        if ls {
            std::cmp::Ordering::Less
        } else {
            std::cmp::Ordering::Greater
        }
    } else if ls {
        r.cmp(&l)
    } else {
        l.cmp(&r)
    };
    Ok(match op {
        "eq" => order.is_eq(),
        "ne" => !order.is_eq(),
        "lt" => order.is_lt(),
        "le" => !order.is_gt(),
        "gt" => order.is_gt(),
        _ => !order.is_lt(),
    })
}
