use ailig_validator::{
    API_VERSION, ArtifactKind, CompileExecutionError, GFunctionTransactionError,
    build_project_build_0_1, build_project_manifest_0_1, build_project_test_case_0_1,
    compile_and_execute_pure, compile_g, compile_g_0_2, compile_g_bundle, compile_g_dual_bundle,
    compile_g_function_0_2, compile_g_with_source_map, compile_link_execute_g_function_0_2,
    execute_project_build_values_0_1, execute_pure, execute_typed_function_body,
    format_g_function_0_2, run_g_function_transaction_0_2, run_g_function_values_0_2,
    run_project_tests_0_1, validate_artifact, validate_compilation_bundle,
    validate_dual_compilation_bundle, validate_source_map_for_module,
};

#[test]
fn external_consumer_builds_reproducible_project_artifact() {
    let source = "ailig 0.2\nmodule app.calculator\nprofile pure\nexport fn main() -> i64\n  let answer:i64 = 42\n  return answer\nend\n";
    let project = build_project_manifest_0_1("calculator", "src/main.ailig", "main").unwrap();
    let first = build_project_build_0_1(&project, source).unwrap();
    let second = build_project_build_0_1(&project, source).unwrap();
    assert_eq!(first, second);
    assert_eq!(first["source_map"]["source"], "src/main.ailig");
    let outcome = execute_project_build_values_0_1(&first, &[]).unwrap();
    assert_eq!(outcome["receipt"]["result"]["value"], 42);
    assert_eq!(
        validate_artifact(ArtifactKind::ProjectBuild, &first)
            .unwrap()
            .kind,
        ArtifactKind::ProjectBuild
    );
}

#[test]
fn external_consumer_formats_function_source_idempotently() {
    let source = "# comment\nailig 0.2\nmodule app.format\nprofile pure\nexport fn main() -> i64\n    let answer:i64 = 42\n    return answer\nend\n";
    let formatted = format_g_function_0_2(source).unwrap();
    assert_eq!(format_g_function_0_2(&formatted).unwrap(), formatted);
    assert_eq!(
        compile_g_function_0_2(source).unwrap(),
        compile_g_function_0_2(&formatted).unwrap()
    );
}

#[test]
fn external_consumer_builds_canonical_project_manifest() {
    let project = build_project_manifest_0_1("calculator", "src/main.ailig", "main")
        .expect("canonical project");
    assert_eq!(
        project["project_sha256"],
        "a84241e5ced231592ec5efe2b64b7dcb0265ff3a21b7468a6dd3cb09f67bb4c3"
    );
    assert_eq!(
        validate_artifact(ArtifactKind::Project, &project)
            .expect("registered project")
            .kind,
        ArtifactKind::Project,
    );
}

#[test]
fn external_consumer_runs_canonical_project_tests() {
    let source = "ailig 0.2\nmodule app.calculator\nprofile pure\nexport fn main() -> i64\n  let answer:i64 = 42\n  return answer\nend\n";
    let project = build_project_manifest_0_1("calculator", "src/main.ailig", "main").unwrap();
    let test =
        build_project_test_case_0_1("returns_42", "main", &[], serde_json::json!(42)).unwrap();
    let report = run_project_tests_0_1(
        source,
        "src/main.ailig",
        project["project_sha256"].as_str().unwrap(),
        std::slice::from_ref(&test),
    )
    .unwrap();
    assert_eq!(
        (report["status"].as_str(), report["passed"].as_u64()),
        (Some("passed"), Some(1))
    );
    assert_eq!(
        validate_artifact(ArtifactKind::TestCase, &test)
            .unwrap()
            .kind,
        ArtifactKind::TestCase
    );
    assert_eq!(
        validate_artifact(ArtifactKind::TestReport, &report)
            .unwrap()
            .kind,
        ArtifactKind::TestReport
    );
}

#[test]
fn external_consumer_runs_function_source_transaction() {
    let source = "ailig 0.2\nmodule tests.function-transaction\nprofile pure\nexport fn main(left:i64, right:i64) -> i64\n  let answer:i64 = arith.add left right\n  return answer\nend\n";
    let (_, bodies) = compile_g_function_0_2(source).expect("functional compilation");
    let parameters = bodies["main"]["parameters"].as_array().unwrap();
    let arguments = parameters
        .iter()
        .zip([20, 22])
        .map(|(parameter, value)| {
            serde_json::json!({
                "name": parameter["name"],
                "type_sha256": parameter["type_sha256"],
                "value": value,
            })
        })
        .collect::<Vec<_>>();
    let transaction = compile_link_execute_g_function_0_2(
        source,
        "function-transaction.ailig",
        "main",
        &arguments,
    )
    .expect("functional source transaction");
    assert_eq!(transaction["outcome"]["status"], "succeeded");
    assert_eq!(transaction["outcome"]["receipt"]["result"]["value"], 42);
    assert_eq!(
        transaction["transaction_sha256"].as_str().unwrap().len(),
        64
    );
    assert_eq!(
        validate_artifact(ArtifactKind::GFunctionTransaction, &transaction)
            .expect("registered function transaction")
            .kind,
        ArtifactKind::GFunctionTransaction,
    );
    let error = compile_link_execute_g_function_0_2(
        source,
        "function-transaction.ailig",
        "missing",
        &arguments,
    )
    .expect_err("unknown entrypoint");
    let GFunctionTransactionError::Pipeline { phase, code, .. } = error else {
        panic!("expected typed pipeline error")
    };
    assert_eq!((phase, code), ("entrypoint", "entrypoint_not_exported"));

    let error = compile_link_execute_g_function_0_2(
        source,
        "function-transaction.ailig",
        "missing",
        &arguments,
    )
    .expect_err("unknown entrypoint");
    let envelope = error.as_value().expect("serializable transaction error");
    assert_eq!(
        validate_artifact(ArtifactKind::GFunctionTransactionError, &envelope)
            .expect("registered function transaction error")
            .kind,
        ArtifactKind::GFunctionTransactionError,
    );
    let result =
        run_g_function_transaction_0_2(source, "function-transaction.ailig", "main", &arguments)
            .expect("total transaction result");
    assert_eq!(
        validate_artifact(ArtifactKind::GFunctionTransactionResult, &result)
            .expect("registered total result")
            .kind,
        ArtifactKind::GFunctionTransactionResult,
    );
    let scalar_result = run_g_function_values_0_2(
        source,
        "function-transaction.ailig",
        "main",
        &[serde_json::json!(20), serde_json::json!(22)],
    )
    .expect("scalar transaction result");
    assert_eq!(scalar_result["status"], "succeeded");
    assert_eq!(
        scalar_result["transaction"]["outcome"]["receipt"]["result"]["value"],
        42
    );
}

#[test]
fn external_consumer_compiles_ailig_g() {
    let source =
        "ailig 0.1\nmodule tests.external\nprofile pure\nlet answer:i32 = 42\nreturn answer\n";
    let module = compile_g(source, "external-test").expect("valid AILIG-G");
    assert_eq!(module["module"], "tests.external");
    assert_eq!(module["operations"][0]["op"], "const.int");
}

#[test]
fn external_consumer_compiles_and_executes_cir_0_2() {
    let source = "ailig 0.1\nmodule tests.external-typed\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";
    let (interface, body) = compile_g_0_2(source).expect("valid typed compilation");

    assert_eq!(interface["schema"], "ailig.typed-module-interface/0.2");
    assert_eq!(body["schema"], "ailig.typed-function-body/0.2");
    assert_eq!(
        execute_typed_function_body(&body, &[]).expect("typed execution")["result"]["value"],
        42
    );
}

#[test]
fn external_consumer_receives_structured_diagnostic() {
    let source = "ailig 0.1\nmodule tests.external\nprofile pure\nreturn missing\n";
    let diagnostic = compile_g(source, "external-test").expect_err("invalid AILIG-G");
    assert_eq!(diagnostic.schema, "ailig.diagnostic/0.1");
    assert_eq!(diagnostic.code, "unknown_value");
    assert_eq!(diagnostic.line, 4);
    assert_eq!(diagnostic.column, Some(1));
    assert_eq!(diagnostic.end_column, Some(15));
}

#[test]
fn external_consumer_validates_and_executes_without_cli() {
    let source = "ailig 0.1\nmodule tests.api\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";
    let module = compile_g(source, "external-test").expect("valid AILIG-G");
    let validation =
        validate_artifact(ArtifactKind::Module, &module).expect("valid canonical module");
    assert_eq!(validation.api, API_VERSION);
    assert_eq!(validation.canonical_sha256.len(), 64);

    let execution = execute_pure(&module, None).expect("pure execution");
    assert_eq!(execution.api, API_VERSION);
    assert_eq!(execution.document["result"]["value"], 42);
}

#[test]
fn external_consumer_gets_typed_api_error() {
    let invalid = serde_json::json!({"schema": "ailig.module/0.1"});
    let error = validate_artifact(ArtifactKind::Module, &invalid).expect_err("invalid module");
    assert_eq!(error.api, API_VERSION);
    assert_eq!(error.phase, "validation");
}

#[test]
fn external_consumer_compiles_and_executes_one_transaction() {
    let source = "ailig 0.1\nmodule tests.transaction\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";
    let receipt = compile_and_execute_pure(source, "transaction-test", None)
        .expect("valid compile-and-execute transaction");

    assert_eq!(receipt.api, API_VERSION);
    assert_eq!(receipt.module["module"], "tests.transaction");
    assert_eq!(receipt.execution.document["result"]["value"], 42);
    assert_eq!(
        receipt.execution.document["module_hash"],
        receipt.validation.canonical_sha256
    );
    let legacy_module = compile_g(source, "transaction-test").expect("legacy compilation");
    let legacy_execution = execute_pure(&legacy_module, None).expect("legacy execution");
    assert_eq!(receipt.module, legacy_module);
    assert_eq!(receipt.execution.document, legacy_execution.document);
}

#[test]
fn transaction_preserves_structured_compile_diagnostic() {
    let source = "ailig 0.1\nmodule tests.transaction\nprofile pure\nreturn missing\n";
    let error = compile_and_execute_pure(source, "transaction-test", None)
        .expect_err("invalid source must retain compile diagnostic");

    let CompileExecutionError::Compile(diagnostic) = error else {
        panic!("expected compile diagnostic");
    };
    assert_eq!(diagnostic.code, "unknown_value");
    assert_eq!(diagnostic.line, 4);
}

#[test]
fn source_map_is_separate_ordered_and_hash_bound() {
    let source = "ailig 0.1\nmodule tests.map\nprofile pure\n  let left:i32 = 20\n  let right:i32 = 22\n  let answer:i32 = arith.add left right\n  return answer\n";
    let receipt = compile_g_with_source_map(source, "mapped.ailig").expect("source map");

    assert_eq!(receipt.source_map.schema, "ailig.source-map/0.1");
    assert_eq!(receipt.source_map.source, "mapped.ailig");
    assert_eq!(
        receipt.source_map.module_sha256,
        receipt.validation.canonical_sha256
    );
    assert_eq!(
        receipt
            .source_map
            .operations
            .iter()
            .map(|entry| entry.operation_id.as_str())
            .collect::<Vec<_>>(),
        ["left", "right", "answer", "return"]
    );
    assert_eq!(receipt.source_map.operations[2].statement.column, 3);
    assert_eq!(
        receipt.source_map.operations[2].expression.unwrap().column,
        20
    );
    assert!(receipt.source_map.operations[3].expression.is_none());
    assert!(receipt.module.get("source_map").is_none());

    let map = receipt.source_map.as_value();
    assert_eq!(
        validate_artifact(ArtifactKind::SourceMap, &map)
            .expect("structurally valid source map")
            .kind,
        ArtifactKind::SourceMap
    );
    validate_source_map_for_module(&map, &receipt.module).expect("valid map binding");

    let mut wrong_hash = map.clone();
    wrong_hash["module_sha256"] = serde_json::json!("0".repeat(64));
    assert_eq!(
        validate_source_map_for_module(&wrong_hash, &receipt.module)
            .expect_err("wrong module hash")
            .phase,
        "source-map-binding"
    );

    let mut wrong_order = map;
    wrong_order["operations"]
        .as_array_mut()
        .expect("operations array")
        .swap(0, 1);
    assert!(validate_source_map_for_module(&wrong_order, &receipt.module).is_err());
}

#[test]
fn compilation_bundle_has_composed_content_identity() {
    let source = "ailig 0.1\nmodule tests.bundle\nprofile pure\nlet value:i32 = 42\nreturn value\n";
    let bundle = compile_g_bundle(source, "bundle.ailig").expect("bundle");

    assert_eq!(bundle.schema, "ailig.compilation-bundle/0.1");
    assert_eq!(bundle.manifest.schema, "ailig.bundle-manifest/0.1");
    assert_eq!(
        bundle.manifest.module_sha256,
        bundle.source_map.module_sha256
    );
    assert_eq!(
        bundle.manifest.source_map_sha256,
        validate_artifact(ArtifactKind::SourceMap, &bundle.source_map.as_value())
            .expect("source map hash")
            .canonical_sha256
    );
    assert_eq!(bundle.bundle_sha256.len(), 64);
    validate_source_map_for_module(&bundle.source_map.as_value(), &bundle.module)
        .expect("atomic bundle binding");
    validate_compilation_bundle(
        &bundle.module,
        &bundle.source_map.as_value(),
        &bundle.manifest.as_value(),
        &bundle.bundle_sha256,
    )
    .expect("valid persisted bundle");

    let mut altered_manifest = bundle.manifest.as_value();
    altered_manifest["source_map_sha256"] = serde_json::json!("0".repeat(64));
    assert!(
        validate_compilation_bundle(
            &bundle.module,
            &bundle.source_map.as_value(),
            &altered_manifest,
            &bundle.bundle_sha256,
        )
        .is_err()
    );

    let relocated = compile_g_bundle(source, "relocated.ailig").expect("relocated bundle");
    assert_ne!(
        bundle.manifest.module_sha256,
        relocated.manifest.module_sha256
    );
    assert_ne!(bundle.bundle_sha256, relocated.bundle_sha256);
}

#[test]
fn dual_bundle_binds_legacy_typed_and_source_artifacts() {
    let source =
        "ailig 0.1\nmodule tests.dual-bundle\nprofile pure\nlet value:i32 = 42\nreturn value\n";
    let bundle = compile_g_dual_bundle(source, "dual-bundle.ailig").expect("dual bundle");

    assert_eq!(bundle["schema"], "ailig.dual-compilation-bundle/0.2");
    assert_eq!(
        validate_dual_compilation_bundle(&bundle).expect("valid bindings"),
        bundle["bundle_sha256"].as_str().expect("bundle identity")
    );
    let mut altered = bundle;
    altered["manifest"]["typed_body_sha256"] = serde_json::json!("0".repeat(64));
    assert!(validate_dual_compilation_bundle(&altered).is_err());
}
