use ailig_validator::soft_float_0_4 as fp;
use num_bigint::BigInt;

#[test]
fn bounded_decimal_parsing() {
    for (width, text, bits) in [
        (32, "0.1", "3dcccccd"),
        (64, "0.1", "3fb999999999999a"),
        (32, "-0", "80000000"),
        (64, "-1e-5000", "8000000000000000"),
        (32, "1e5000", "7f800000"),
        (32, "1.000000059604644775390625", "3f800000"),
    ] {
        assert_eq!(fp::from_decimal(width, text).unwrap(), bits);
    }
    for text in [
        "01", "+1", "1.", ".5", "NaN", "Infinity", "1e5001", "1e01", "1_000", "1e", "١",
    ] {
        assert!(fp::from_decimal(32, text).is_err(), "{text}");
    }
    assert!(fp::from_decimal(32, &"1".repeat(129)).is_err());
}

#[test]
fn integer_rounding_and_checked_limits() {
    for (integer, bits) in [
        ("16777217", "4b800000"),
        ("16777219", "4b800002"),
        ("340282366920938463463374607431768211455", "7f800000"),
        ("-170141183460469231731687303715884105728", "ff000000"),
    ] {
        assert_eq!(
            fp::from_integer(32, &integer.parse::<BigInt>().unwrap()).unwrap(),
            bits
        );
    }
    assert_eq!(
        fp::to_integer(32, "bf400000", false, 8).unwrap(),
        BigInt::from(0)
    );
    assert_eq!(
        fp::to_integer(32, "c22a0000", true, 8).unwrap(),
        BigInt::from(-42)
    );
    for bits in ["7fc00000", "7f800000", "ff800000", "43800000", "bf800000"] {
        assert!(fp::to_integer(32, bits, false, 8).is_err());
    }
    for (value, signed, width) in [
        ("5f000000", true, 64),
        ("5f800000", false, 64),
        ("7f000000", true, 128),
    ] {
        assert!(fp::to_integer(32, value, signed, width).is_err());
    }
    assert!(fp::from_integer(64, &(BigInt::from(1) << 128usize)).is_err());
}

#[test]
fn classification_and_width_rounding() {
    for (bits, predicate) in [
        ("80000000", "is-sign-negative"),
        ("00000000", "is-zero"),
        ("00000001", "is-subnormal"),
        ("3f800000", "is-normal"),
        ("7f800000", "is-infinite"),
        ("7fc00000", "is-nan"),
    ] {
        assert!(fp::predicate(32, predicate, bits).unwrap());
    }
    assert!(!fp::predicate(64, "is-finite", "7ff8000000000000").unwrap());
    assert!(!fp::predicate(64, "is-sign-negative", "7ff8000000000000").unwrap());
    assert!(fp::predicate(32, "unknown", "00000000").is_err());
    for (bits, expected) in [
        ("3ff0000010000000", "3f800000"),
        ("3ff0000030000000", "3f800002"),
        ("8000000000000001", "80000000"),
        ("7fefffffffffffff", "7f800000"),
        ("7ff8000000000000", "7fc00000"),
    ] {
        assert_eq!(fp::convert_width(64, 32, bits).unwrap(), expected);
    }
    assert_eq!(
        fp::convert_width(32, 64, "00000001").unwrap(),
        "36a0000000000000"
    );
    assert_eq!(
        fp::convert_width(32, 64, "ff800000").unwrap(),
        "fff0000000000000"
    );
}
