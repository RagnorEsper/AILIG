use ailig_validator::soft_float_0_4 as fp;
#[test]
fn expected_rounding_and_special_vectors() {
    let vectors: serde_json::Value = serde_json::from_str(include_str!(
        "../../conformance/soft_float_candidate_0_4.json"
    ))
    .unwrap();
    for v in vectors.as_array().unwrap() {
        assert_eq!(
            fp::binary(
                v["width"].as_u64().unwrap() as u32,
                v["op"].as_str().unwrap(),
                v["left"].as_str().unwrap(),
                v["right"].as_str().unwrap()
            )
            .unwrap(),
            v["expected"].as_str().unwrap(),
            "{v}"
        );
    }
}
#[test]
fn transport_unary_and_nan_rules() {
    assert!(fp::compare(32, "eq", "00000000", "80000000").unwrap());
    for op in ["eq", "lt", "le", "gt", "ge"] {
        assert!(!fp::compare(32, op, "7fc00000", "3f800000").unwrap());
    }
    assert!(fp::compare(32, "ne", "7fc00000", "7fc00000").unwrap());
    assert_eq!(fp::unary(32, "neg", "00000000").unwrap(), "80000000");
    assert_eq!(fp::normalize_nan(32, "ffffffff").unwrap(), "7fc00000");
    assert_eq!(fp::classify(64, "0000000000000001").unwrap(), "subnormal");
    for (width, bits) in [
        (16, "0000"),
        (32, "ABCDEF00"),
        (32, "0"),
        (64, "00000000000000000"),
    ] {
        assert!(fp::validate_bits(width, bits).is_err());
    }
    assert!(fp::binary(32, "sqrt", "00000000", "00000000").is_err());
}
