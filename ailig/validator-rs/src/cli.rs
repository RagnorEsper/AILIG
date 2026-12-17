//! Command-line adapter and batch filesystem orchestration.

use serde_json::{Value, json};
use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::path::{Component, Path, PathBuf};

use crate::{
    AuthorizationJournal, ContentStore, IdempotencyJournal, MutationCommitJournal,
    MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal,
    MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal,
    MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal,
    MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal,
    MutationRecoveryAuditTrustEvaluationCheckpointJournal,
    MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal,
    MutationRecoveryAuditTrustEvaluationJournal, MutationRecoveryAuditTrustSession,
    MutationRecoveryAuditTrustSessionJournal, MutationRecoveryScanJournal,
    MutationRecoverySimulationAuditJournal, MutationRecoverySimulationPlanJournal,
    MutationRecoverySimulationReceiptJournal, MutationTranscriptReceiptJournal, PrincipalAcceptor,
    Result, RootResolver, SimulatedMutationArtifacts, StructuredPackageStore03,
    TaskQueueClaimJournal, TaskQueueJournal, TaskRunningJournals, TrustedReleaseRegistryStore04,
    audit_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification,
    audit_mutation_recovery_simulation_receipts, build_async_task, build_bounded_project_0_3,
    build_bounded_runtime_artifact_0_3, build_cir_promotion_evaluation, build_executor_capacity,
    build_g_structured_source_map_0_3, build_language_type_descriptor,
    build_linked_execution_requirements_0_2, build_linked_module_0_2,
    build_locked_structured_project_0_3,
    build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,
    build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request,
    build_mutation_recovery_audit_trust_evaluation_checkpoint_transition, build_project_build_0_1,
    build_project_build_0_2, build_project_build_0_3, build_project_build_0_4,
    build_project_lock_0_1, build_project_manifest_0_2, build_project_test_case_0_1,
    build_resolved_structured_project_0_4, build_resource_budget,
    build_simulated_mutation_transcript, build_structured_execution_requirements_0_3,
    build_structured_linked_execution_requirements_0_3, build_structured_project_0_3,
    build_structured_release_attestation_0_4, build_structured_release_trust_policy_0_4,
    build_structured_release_trust_transition_0_4, build_structured_runtime_artifact_0_3,
    build_task_adopted_control_receipt, build_task_adopted_termination_intent,
    build_task_adopted_termination_receipt, build_task_adopted_termination_reconciliation,
    build_task_adopted_termination_resolution, build_task_backend_start_attestation,
    build_task_backend_start_evidence, build_task_backend_trust_policy,
    build_task_process_adoption_attestation, build_task_process_adoption_inventory,
    build_task_process_adoption_inventory_diff, build_task_process_adoption_request,
    build_task_process_adoption_watchdog_acknowledgement,
    build_task_process_adoption_watchdog_backlog, build_task_process_adoption_watchdog_evaluation,
    build_task_process_outcome, build_task_queue_claim, build_task_queue_claim_inventory,
    build_task_queue_entry, build_task_queue_inventory, build_task_running_receipt,
    build_task_schedule, build_task_start_request, build_trusted_resolved_structured_project_0_4,
    build_trusted_structured_release_registry_0_4, build_trusted_task_running_receipt,
    build_typed_function_body, build_typed_module_interface, canonical_hash,
    checkpoint_mutation_recovery_audit_trust_evaluations, compile_g, compile_g_0_2,
    compile_g_bounded_0_3, compile_g_bundle, compile_g_dual_bundle, compile_g_function_0_2,
    compile_g_function_with_source_map_0_2, compile_g_module_set_0_2, compile_g_structured_0_3,
    compile_g_with_source_map, compile_link_execute_g_function_0_2, decide_mutation_recovery,
    decide_scheduled_task_admission, decide_task_admission, decode_semantic_function_module,
    derive_idempotency_key, derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain,
    encode_function_module_0_2, evaluate_mutation_recovery_audit_trust,
    evaluate_structured_release_trust_0_4, evaluate_task_backend_attestation,
    evaluate_task_process_adoption_attestation, execute_bounded_runtime_artifact_0_3,
    execute_linked_module_0_2, execute_linked_module_outcome_0_2, execute_memory_program_0_3,
    execute_memory_stateful_program_0_4, execute_memory_value_program_0_3, execute_module,
    execute_project_build_values_0_1, execute_project_build_values_0_2,
    execute_project_build_values_0_3, execute_project_build_values_0_4,
    execute_structured_conditional_loop_plan_0_4, execute_structured_counted_loop_plan_0_4,
    execute_structured_function_body_0_3, execute_structured_function_body_bounded_0_3,
    execute_structured_function_body_outcome_0_3, execute_structured_linked_module_bounded_0_3,
    execute_structured_linked_module_outcome_0_3,
    execute_structured_memory_conditional_loop_plan_0_4, execute_structured_memory_plan_0_3,
    execute_structured_memory_schedule_0_4, execute_structured_memory_ssa_plan_0_4,
    execute_structured_memory_unified_plan_0_4, execute_structured_runtime_artifact_0_3,
    execute_typed_function_body, execute_typed_function_body_0_3,
    execute_typed_function_body_outcome, execute_typed_function_body_outcome_0_3,
    flatten_structured_package_lock_0_4, format_g_bounded_0_3, format_g_module_source_0_2,
    format_g_structured_0_3, inspect_mutation_recovery, inspect_mutation_recovery_inventory,
    link_g_structured_packages_0_3, link_g_structured_packages_outcome_0_3,
    persist_mutation_recovery_scan_session, persist_mutation_recovery_simulation_audit,
    persist_mutation_recovery_simulation_plan, persist_mutation_recovery_simulation_with_receipt,
    persist_simulated_mutation_transcript_from_journals, plan_mutation_recovery_simulation,
    plan_namespace_bind, plan_pending_action, plan_retry, prepare_commit_intent,
    prove_structured_memory_joins_0_4, prove_structured_memory_loop_invariant_0_4, read_namespace,
    read_namespace_outcome, resolve_commit_intent, resolve_structured_package_lock_0_3,
    run_bounded_project_tests_0_3, run_g_bounded_transaction_0_3, run_g_function_transaction_0_2,
    run_g_function_values_0_2, run_g_structured_transaction_0_3,
    run_locked_structured_project_tests_0_3, run_project_tests_0_1, run_project_tests_0_2,
    run_project_tests_0_3, run_project_tests_0_4, run_resolved_structured_project_tests_0_4,
    run_structured_project_tests_0_3, scan_mutation_recovery, scan_mutation_recovery_with_retry,
    select_task_queue_entry, solve_structured_package_lock_0_4, validate,
    validate_memory_access_plan_0_3, validate_memory_model_0_3, validate_project_build_0_1,
    validate_project_build_0_2, validate_project_build_0_3, validate_project_build_0_4,
    validate_project_manifest_0_1, validate_project_manifest_0_2, validate_project_manifest_0_3,
    validate_source_map, validate_structured_memory_binding_0_3,
    verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection,
};

fn read_json(path: &Path) -> Result<Value> {
    let text = fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))?;
    serde_json::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))
}

fn read_json_path_or_inline(input: &str) -> Result<Value> {
    let path = Path::new(input);
    if path.is_file() {
        read_json(path)
    } else {
        serde_json::from_str(input).map_err(|error| format!("inline JSON: {error}"))
    }
}

fn summarize_g_function_result(result: &Value) -> Result<Value> {
    let status = result["status"]
        .as_str()
        .ok_or("function result is missing status")?;
    let result_sha256 = result["result_sha256"]
        .as_str()
        .ok_or("function result is missing identity")?;
    if let Some(transaction) = result["transaction"].as_object() {
        let transaction = Value::Object(transaction.clone());
        let outcome = &transaction["outcome"];
        let mut summary = json!({
            "status": outcome["status"],
            "result_sha256": result_sha256,
            "transaction_sha256": transaction["transaction_sha256"],
        });
        let object = summary.as_object_mut().expect("summary object");
        if outcome["status"] == "succeeded" {
            object.insert(
                "value".to_owned(),
                outcome["receipt"]["result"]["value"].clone(),
            );
            object.insert(
                "type_sha256".to_owned(),
                outcome["receipt"]["result"]["type_sha256"].clone(),
            );
        } else {
            object.insert("failure".to_owned(), outcome["failure"].clone());
        }
        Ok(summary)
    } else if status == "failed" {
        Ok(json!({
            "status": "failed",
            "error": result["error"],
            "result_sha256": result_sha256,
            "transaction_sha256": null,
        }))
    } else {
        Err("function result has no transaction or error".into())
    }
}

fn read_project_manifest(root: &Path) -> Result<Value> {
    let path = root.join("ailig-project.json");
    let manifest = read_json(&path)?;
    match manifest["schema"].as_str() {
        Some("ailig.project/0.1") => validate_project_manifest_0_1(&manifest)?,
        Some("ailig.project/0.2") => validate_project_manifest_0_2(&manifest)?,
        Some("ailig.project/0.3") => validate_project_manifest_0_3(&manifest)?,
        _ => return Err("unsupported AILIG project manifest".into()),
    }
    Ok(manifest)
}

fn validate_any_project_build(build: &Value) -> Result<()> {
    match build["schema"].as_str() {
        Some("ailig.project-build/0.1") => validate_project_build_0_1(build),
        Some("ailig.project-build/0.2") => validate_project_build_0_2(build),
        Some("ailig.project-build/0.3") => validate_project_build_0_3(build),
        Some("ailig.project-build/0.4") => validate_project_build_0_4(build),
        _ => Err("unsupported AILIG project build".into()),
    }
}

fn read_project_sources_0_2(root: &Path, manifest: &Value) -> Result<BTreeMap<String, String>> {
    manifest["sources"]
        .as_array()
        .ok_or("project sources invalid")?
        .iter()
        .map(|value| {
            let relative = value.as_str().ok_or("project source path invalid")?;
            let source_path = root.join(relative);
            let source = fs::read_to_string(&source_path)
                .map_err(|error| format!("{}: {error}", source_path.display()))?;
            Ok((relative.to_owned(), source))
        })
        .collect()
}

fn resolve_project_source(input: &str) -> Result<(PathBuf, String)> {
    let root = Path::new(input);
    if !root.is_dir() {
        return Ok((root.to_path_buf(), "main".to_owned()));
    }
    let manifest = read_project_manifest(root)?;
    let entry = manifest["entry"]
        .as_str()
        .ok_or("project entry must be a string")?;
    let relative = Path::new(entry);
    if relative.is_absolute()
        || relative
            .components()
            .any(|part| !matches!(part, Component::Normal(_)))
    {
        return Err("project entry must be a safe relative path".into());
    }
    let entrypoint = manifest["entrypoint"]
        .as_str()
        .ok_or("project entrypoint must be a string")?;
    if entrypoint.is_empty()
        || !entrypoint.chars().all(|character| {
            character.is_ascii_alphanumeric() || character == '-' || character == '_'
        })
    {
        return Err("project entrypoint is invalid".into());
    }
    Ok((root.join(relative), entrypoint.to_owned()))
}

fn create_ailig_project(path: &str) -> Result<i32> {
    let root = Path::new(path);
    if root.exists() {
        return Err(format!("{} already exists", root.display()));
    }
    let raw_name = root
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or("project path must have a UTF-8 directory name")?;
    let name = raw_name
        .chars()
        .map(|character| {
            if character.is_ascii_alphanumeric() {
                character.to_ascii_lowercase()
            } else {
                '-'
            }
        })
        .collect::<String>()
        .trim_matches('-')
        .to_owned();
    if name.is_empty() {
        return Err("project name must contain an ASCII letter or digit".into());
    }
    let main_source = format!(
        "ailig 0.2\nmodule app.{name}\nimport library.answer::answer as answer\nprofile pure\nexport fn main() -> i64\n  let value:i64 = call answer\n  return value\nend\n"
    );
    let answer_source = "ailig 0.2\nmodule library.answer\nprofile pure\nexport fn answer() -> i64\n  let value:i64 = 42\n  return value\nend\n";
    let sources = vec!["src/answer.ailig".to_owned(), "src/main.ailig".to_owned()];
    let manifest =
        build_project_manifest_0_2(&name, "0.1.0", &sources, &format!("app.{name}"), "main")?;
    let test = build_project_test_case_0_1("returns_42", "main", &[], json!(42))?;
    fs::create_dir_all(root.join("src"))
        .and_then(|_| fs::create_dir_all(root.join("tests")))
        .map_err(|error| error.to_string())?;
    let write_result = fs::write(root.join("src/main.ailig"), main_source).and_then(|_| {
        fs::write(root.join("src/answer.ailig"), answer_source)?;
        let text = serde_json::to_string_pretty(&manifest).map_err(std::io::Error::other)?;
        fs::write(root.join("ailig-project.json"), format!("{text}\n"))?;
        let text = serde_json::to_string_pretty(&test).map_err(std::io::Error::other)?;
        fs::write(root.join("tests/returns_42.json"), format!("{text}\n"))
    });
    if let Err(error) = write_result {
        let _ = fs::remove_dir_all(root);
        return Err(format!("failed to create project: {error}"));
    }
    println!("{}", json!({"created": true, "name": name, "path": path}));
    Ok(0)
}

fn test_ailig_project(path: &str) -> Result<i32> {
    let root = Path::new(path);
    if !root.is_dir() {
        return Err("ailig test requires a project directory".into());
    }
    let manifest = read_project_manifest(root)?;
    let tests_root = root.join("tests");
    let mut paths = fs::read_dir(&tests_root)
        .map_err(|error| format!("{}: {error}", tests_root.display()))?
        .map(|entry| {
            entry
                .map(|item| item.path())
                .map_err(|error| error.to_string())
        })
        .collect::<Result<Vec<_>>>()?;
    paths.retain(|item| {
        item.extension()
            .is_some_and(|extension| extension == "json")
    });
    paths.sort();
    let tests = paths
        .iter()
        .map(|item| read_json(item))
        .collect::<Result<Vec<_>>>()?;
    let report = if manifest["schema"] == "ailig.project/0.3" {
        return Err("project 0.3 test requires: ailig test PROJECT --store STORE".into());
    } else if manifest["schema"] == "ailig.project/0.2" {
        let sources = read_project_sources_0_2(root, &manifest)?;
        let build = build_project_build_0_2(&manifest, &sources)?;
        run_project_tests_0_2(&build, &tests)?
    } else {
        let (source_path, _) = resolve_project_source(path)?;
        let source = fs::read_to_string(&source_path)
            .map_err(|error| format!("{}: {error}", source_path.display()))?;
        let source_name = source_path.to_string_lossy().replace('\\', "/");
        run_project_tests_0_1(
            &source,
            &source_name,
            manifest["project_sha256"].as_str().unwrap_or(""),
            &tests,
        )?
    };
    println!("{report}");
    Ok(if report["status"] == "passed" { 0 } else { 1 })
}

fn read_project_tests(root: &Path) -> Result<Vec<Value>> {
    let tests_root = root.join("tests");
    let mut paths = fs::read_dir(&tests_root)
        .map_err(|error| format!("{}: {error}", tests_root.display()))?
        .map(|entry| {
            entry
                .map(|item| item.path())
                .map_err(|error| error.to_string())
        })
        .collect::<Result<Vec<_>>>()?;
    paths.retain(|item| {
        item.extension()
            .is_some_and(|extension| extension == "json")
    });
    paths.sort();
    paths.iter().map(|item| read_json(item)).collect()
}

fn test_locked_ailig_project(path: &str, store: &str) -> Result<i32> {
    let root = Path::new(path);
    let build = compile_locked_ailig_project(root, Path::new(store))?;
    let tests = read_project_tests(root)?;
    let report = match build["schema"].as_str() {
        Some("ailig.project-build/0.3") => run_project_tests_0_3(&build, &tests)?,
        Some("ailig.project-build/0.4") => run_project_tests_0_4(&build, &tests)?,
        _ => return Err("unsupported locked project build".into()),
    };
    println!("{report}");
    Ok(if report["status"] == "passed" { 0 } else { 1 })
}

fn format_ailig_path(path: &str, check: bool) -> Result<i32> {
    let input = Path::new(path);
    let files = if input.is_dir() {
        let manifest = read_project_manifest(input)?;
        if manifest["schema"] == "ailig.project/0.2" || manifest["schema"] == "ailig.project/0.3" {
            manifest["sources"]
                .as_array()
                .ok_or("project sources invalid")?
                .iter()
                .map(|item| {
                    item.as_str()
                        .map(|relative| input.join(relative))
                        .ok_or_else(|| "project source path invalid".to_owned())
                })
                .collect::<Result<Vec<_>>>()?
        } else {
            vec![resolve_project_source(path)?.0]
        }
    } else {
        vec![input.to_path_buf()]
    };
    let mut formatted_files = Vec::new();
    for source_path in &files {
        let source = fs::read_to_string(source_path)
            .map_err(|error| format!("{}: {error}", source_path.display()))?;
        let formatted = format_g_module_source_0_2(&source)
            .map_err(|diagnostic| diagnostic.as_value().to_string())?;
        if source != formatted {
            formatted_files.push((source_path.clone(), source, formatted));
        }
    }
    if !check {
        let mut written: Vec<(PathBuf, Vec<u8>)> = Vec::new();
        for (source_path, original, formatted) in &formatted_files {
            if let Err(error) =
                crate::content_store::atomic_write(source_path, formatted.as_bytes())
            {
                for (written_path, written_original) in written.iter().rev() {
                    let _ = crate::content_store::atomic_write(written_path, written_original);
                }
                return Err(format!(
                    "format transaction rolled back after {}: {error}",
                    source_path.display()
                ));
            }
            written.push((source_path.clone(), original.as_bytes().to_vec()));
        }
    }
    let changed = !formatted_files.is_empty();
    let paths = files
        .iter()
        .map(|item| item.to_string_lossy().replace('\\', "/"))
        .collect::<Vec<_>>();
    println!(
        "{}",
        json!({"paths": paths, "checked": check, "changed": changed, "changed_count": formatted_files.len()})
    );
    Ok(if check && changed { 1 } else { 0 })
}

fn build_ailig_project(path: &str) -> Result<i32> {
    let root = Path::new(path);
    if !root.is_dir() {
        return Err("ailig build requires a project directory".into());
    }
    let manifest = read_project_manifest(root)?;
    let build = if manifest["schema"] == "ailig.project/0.3" {
        return Err("project 0.3 build requires: ailig build PROJECT --store STORE".into());
    } else if manifest["schema"] == "ailig.project/0.1" {
        let (source_path, _) = resolve_project_source(path)?;
        let source = fs::read_to_string(&source_path)
            .map_err(|error| format!("{}: {error}", source_path.display()))?;
        build_project_build_0_1(&manifest, &source)?
    } else {
        let sources = read_project_sources_0_2(root, &manifest)?;
        build_project_build_0_2(&manifest, &sources)?
    };
    let output = root.join("build/ailig-build.json");
    let bytes = serde_json::to_vec_pretty(&build).map_err(|error| error.to_string())?;
    crate::content_store::atomic_write(&output, &[bytes, b"\n".to_vec()].concat())
        .map_err(|error| error.to_string())?;
    println!(
        "{}",
        json!({
            "built": true,
            "path": output.to_string_lossy().replace('\\', "/"),
            "project_sha256": manifest["project_sha256"],
            "module_sha256": build["interface"]["module_sha256"],
            "build_sha256": build["build_sha256"],
        })
    );
    Ok(0)
}

fn compile_locked_ailig_project(root: &Path, store: &Path) -> Result<Value> {
    if !root.is_dir() {
        return Err("ailig build --store requires a project directory".into());
    }
    let manifest = read_json(&root.join("ailig-project.json"))?;
    validate_project_manifest_0_3(&manifest)?;
    let lock = read_json(&root.join("ailig-lock.json"))?;
    let sources = read_project_sources_0_2(root, &manifest)?;
    let mut dependencies = Vec::new();
    for dependency in lock["dependencies"]
        .as_array()
        .ok_or("lock dependencies invalid")?
    {
        let (_, build) = load_installed_build(
            store,
            dependency["name"]
                .as_str()
                .ok_or("locked dependency name invalid")?,
            dependency["build_sha256"]
                .as_str()
                .ok_or("locked dependency hash invalid")?,
        )?;
        dependencies.push(build);
    }
    if dependencies
        .iter()
        .all(|build| build["schema"] == "ailig.project-build/0.2")
    {
        build_project_build_0_3(&manifest, &lock, &sources, &dependencies)
    } else {
        build_project_build_0_4(&manifest, &lock, &sources, &dependencies)
    }
}

fn build_locked_ailig_project(path: &str, store: &str) -> Result<i32> {
    let root = Path::new(path);
    let build = compile_locked_ailig_project(root, Path::new(store))?;
    let manifest = &build["project"];
    let lock = &build["lock"];
    let dependencies = build["dependencies"].as_array().map_or(0, Vec::len);
    let output = root.join("build/ailig-build.json");
    let bytes = serde_json::to_vec_pretty(&build).map_err(|error| error.to_string())?;
    crate::content_store::atomic_write(&output, &[bytes, b"\n".to_vec()].concat())
        .map_err(|error| error.to_string())?;
    println!(
        "{}",
        json!({"built":true, "path":output.to_string_lossy().replace('\\', "/"), "project_sha256":manifest["project_sha256"], "lock_sha256":lock["lock_sha256"], "module_sha256":build["interface"]["module_sha256"], "build_sha256":build["build_sha256"], "dependencies":dependencies})
    );
    Ok(0)
}

fn check_locked_ailig_project(path: &str, store: &str) -> Result<i32> {
    let build = compile_locked_ailig_project(Path::new(path), Path::new(store))?;
    println!(
        "{}",
        json!({
            "valid":true, "project_sha256":build["project"]["project_sha256"],
            "lock_sha256":build["lock"]["lock_sha256"], "build_sha256":build["build_sha256"],
            "sources":build["source_map"]["sources"].as_array().map_or(0, Vec::len),
            "dependencies":build["dependencies"].as_array().map_or(0, Vec::len),
            "functions":build["bodies"].as_object().map_or(0, serde_json::Map::len),
            "module_sha256":build["interface"]["module_sha256"],
        })
    );
    Ok(0)
}

fn run_locked_ailig_project(path: &str, values: &str, store: &str) -> Result<i32> {
    let build = compile_locked_ailig_project(Path::new(path), Path::new(store))?;
    let values = read_json_path_or_inline(values)?;
    let values = values.as_array().ok_or("values must be an array")?;
    let outcome = match build["schema"].as_str() {
        Some("ailig.project-build/0.3") => execute_project_build_values_0_3(&build, values)?,
        Some("ailig.project-build/0.4") => execute_project_build_values_0_4(&build, values)?,
        _ => return Err("unsupported locked project build".into()),
    };
    let mut summary = json!({
        "status":outcome["status"], "build_sha256":build["build_sha256"],
        "lock_sha256":build["lock"]["lock_sha256"],
        "linked_sha256":outcome["linked_sha256"], "outcome_sha256":outcome["outcome_sha256"],
    });
    let object = summary.as_object_mut().expect("summary");
    if outcome["status"] == "succeeded" {
        object.insert(
            "value".into(),
            outcome["receipt"]["result"]["value"].clone(),
        );
        object.insert(
            "type_sha256".into(),
            outcome["receipt"]["result"]["type_sha256"].clone(),
        );
    } else {
        object.insert("failure".into(), outcome["failure"].clone());
    }
    println!("{summary}");
    Ok(0)
}

fn clean_ailig_project(path: &str) -> Result<i32> {
    let root = Path::new(path);
    if !root.is_dir() {
        return Err("ailig clean requires a project directory".into());
    }
    read_project_manifest(root)?;
    let build_root = root.join("build");
    let output = build_root.join("ailig-build.json");
    let removed = match fs::symlink_metadata(&output) {
        Ok(metadata) => {
            if !metadata.file_type().is_file() {
                return Err(format!(
                    "refusing to clean non-file artifact {}",
                    output.display()
                ));
            }
            fs::remove_file(&output).map_err(|error| format!("{}: {error}", output.display()))?;
            true
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => false,
        Err(error) => return Err(format!("{}: {error}", output.display())),
    };
    let removed_build_directory = if build_root.is_dir()
        && fs::read_dir(&build_root)
            .map_err(|error| format!("{}: {error}", build_root.display()))?
            .next()
            .is_none()
    {
        fs::remove_dir(&build_root)
            .map_err(|error| format!("{}: {error}", build_root.display()))?;
        true
    } else {
        false
    };
    println!(
        "{}",
        json!({
            "cleaned": true,
            "removed": removed,
            "removed_build_directory": removed_build_directory,
            "path": output.to_string_lossy().replace('\\', "/"),
        })
    );
    Ok(0)
}

fn execute_ailig_build(path: &str, values: &str, full: bool) -> Result<i32> {
    let input = Path::new(path);
    let build_path = if input.is_dir() {
        input.join("build/ailig-build.json")
    } else {
        input.to_path_buf()
    };
    let build = read_json(&build_path)?;
    let values = read_json_path_or_inline(values)?;
    let values = values.as_array().ok_or("values must be an array")?;
    let outcome = match build["schema"].as_str() {
        Some("ailig.project-build/0.1") => execute_project_build_values_0_1(&build, values)?,
        Some("ailig.project-build/0.2") => execute_project_build_values_0_2(&build, values)?,
        Some("ailig.project-build/0.3") => execute_project_build_values_0_3(&build, values)?,
        Some("ailig.project-build/0.4") => execute_project_build_values_0_4(&build, values)?,
        Some("ailig.structured-runtime-artifact/0.3") if !full => {
            execute_structured_runtime_artifact_0_3(&build, &Value::Array(values.to_vec()))?
        }
        _ => return Err("unsupported AILIG project build".into()),
    };
    if full {
        println!("{outcome}");
    } else {
        let mut summary = json!({
            "status": outcome["status"], "build_sha256": build["build_sha256"],
            "linked_sha256": outcome["linked_sha256"], "outcome_sha256": outcome["outcome_sha256"],
        });
        let object = summary.as_object_mut().expect("execution summary");
        if build["schema"] == "ailig.structured-runtime-artifact/0.3" {
            object.remove("build_sha256");
            object.insert("artifact_sha256".into(), build["artifact_sha256"].clone());
        }
        if outcome["status"] == "succeeded" {
            object.insert(
                "value".into(),
                outcome["receipt"]["result"]["value"].clone(),
            );
            object.insert(
                "type_sha256".into(),
                outcome["receipt"]["result"]["type_sha256"].clone(),
            );
        } else {
            object.insert("failure".into(), outcome["failure"].clone());
        }
        println!("{summary}");
    }
    Ok(0)
}

fn validate_store_name(name: &str) -> Result<()> {
    if name.is_empty()
        || name.len() > 64
        || !name
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
    {
        return Err("invalid installed project name".into());
    }
    Ok(())
}

fn validate_build_identity(build_sha256: &str) -> Result<()> {
    if build_sha256.len() != 64
        || !build_sha256
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("invalid installed build identity".into());
    }
    Ok(())
}

fn validate_alias(alias: &str) -> Result<()> {
    if alias.is_empty()
        || alias.len() > 64
        || !alias
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
    {
        return Err("invalid AILIG build alias".into());
    }
    Ok(())
}

fn installed_build_path(store: &Path, name: &str, build_sha256: &str) -> Result<PathBuf> {
    validate_store_name(name)?;
    validate_build_identity(build_sha256)?;
    Ok(store.join(name).join(build_sha256).join("ailig-build.json"))
}

fn alias_path(store: &Path, name: &str, alias: &str) -> Result<PathBuf> {
    validate_store_name(name)?;
    validate_alias(alias)?;
    Ok(store.join(name).join(".refs").join(alias))
}

fn reject_store_redirects(store: &Path, name: &str, build_sha256: &str) -> Result<()> {
    for path in [
        store.to_path_buf(),
        store.join(name),
        store.join(name).join(build_sha256),
    ] {
        match fs::symlink_metadata(&path) {
            Ok(metadata) if !metadata.file_type().is_dir() => {
                return Err(format!(
                    "AILIG build store path is not a real directory: {}",
                    path.display()
                ));
            }
            Ok(_) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(format!("{}: {error}", path.display())),
        }
    }
    Ok(())
}

fn reject_alias_redirects(store: &Path, name: &str) -> Result<()> {
    validate_store_name(name)?;
    for path in [
        store.to_path_buf(),
        store.join(name),
        store.join(name).join(".refs"),
    ] {
        match fs::symlink_metadata(&path) {
            Ok(metadata) if !metadata.file_type().is_dir() => {
                return Err(format!(
                    "AILIG alias store path is not a real directory: {}",
                    path.display()
                ));
            }
            Ok(_) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(format!("{}: {error}", path.display())),
        }
    }
    Ok(())
}

fn load_installed_build(store: &Path, name: &str, build_sha256: &str) -> Result<(PathBuf, Value)> {
    reject_store_redirects(store, name, build_sha256)?;
    let path = installed_build_path(store, name, build_sha256)?;
    let metadata =
        fs::symlink_metadata(&path).map_err(|error| format!("{}: {error}", path.display()))?;
    if !metadata.file_type().is_file() {
        return Err(format!(
            "installed build is not a real file: {}",
            path.display()
        ));
    }
    let build = read_json(&path)?;
    validate_any_project_build(&build)?;
    if build["project"]["name"] != name || build["build_sha256"] != build_sha256 {
        return Err("installed build identity does not match its path".into());
    }
    Ok((path, build))
}

fn read_alias_identity(path: &Path) -> Result<String> {
    let metadata =
        fs::symlink_metadata(path).map_err(|error| format!("{}: {error}", path.display()))?;
    if !metadata.file_type().is_file() {
        return Err(format!(
            "AILIG alias is not a real file: {}",
            path.display()
        ));
    }
    let text = fs::read_to_string(path).map_err(|error| format!("{}: {error}", path.display()))?;
    let identity = text
        .strip_suffix('\n')
        .ok_or("AILIG alias must end with one newline")?;
    if identity.contains(['\r', '\n']) {
        return Err("AILIG alias contains extra data".into());
    }
    validate_build_identity(identity)?;
    Ok(identity.to_owned())
}

fn install_ailig_build(path: &str, store: &str) -> Result<i32> {
    let input = Path::new(path);
    let input = if input.is_dir() {
        input.join("build/ailig-build.json")
    } else {
        input.to_path_buf()
    };
    let build = read_json(&input)?;
    validate_any_project_build(&build)?;
    let name = build["project"]["name"]
        .as_str()
        .ok_or("project build name missing")?;
    let build_sha256 = build["build_sha256"]
        .as_str()
        .ok_or("project build identity missing")?;
    reject_store_redirects(Path::new(store), name, build_sha256)?;
    let output = installed_build_path(Path::new(store), name, build_sha256)?;
    let installed = match fs::symlink_metadata(&output) {
        Ok(metadata) => {
            if !metadata.file_type().is_file() {
                return Err(format!(
                    "installed build path is not a file: {}",
                    output.display()
                ));
            }
            let existing = read_json(&output)?;
            validate_any_project_build(&existing)?;
            if existing != build {
                return Err("installed build conflicts with canonical identity".into());
            }
            false
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            let bytes = serde_json::to_vec_pretty(&build).map_err(|error| error.to_string())?;
            crate::content_store::atomic_write(&output, &[bytes, b"\n".to_vec()].concat())
                .map_err(|error| error.to_string())?;
            true
        }
        Err(error) => return Err(format!("{}: {error}", output.display())),
    };
    println!(
        "{}",
        json!({
            "installed": installed,
            "name": name,
            "build_sha256": build_sha256,
            "path": output.to_string_lossy().replace('\\', "/"),
        })
    );
    Ok(0)
}

fn list_installed_builds(store: &str) -> Result<i32> {
    let root = Path::new(store);
    let mut builds = Vec::new();
    if root.exists() {
        if !fs::symlink_metadata(root)
            .map_err(|error| format!("{}: {error}", root.display()))?
            .file_type()
            .is_dir()
        {
            return Err("AILIG build store must be a real directory".into());
        }
        let mut names = fs::read_dir(root)
            .map_err(|error| format!("{}: {error}", root.display()))?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|error| error.to_string())
            })
            .collect::<Result<Vec<_>>>()?;
        names.sort();
        for name_root in names.into_iter().filter(|path| {
            fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_dir())
        }) {
            let mut versions = fs::read_dir(&name_root)
                .map_err(|error| format!("{}: {error}", name_root.display()))?
                .map(|entry| {
                    entry
                        .map(|item| item.path())
                        .map_err(|error| error.to_string())
                })
                .collect::<Result<Vec<_>>>()?;
            versions.sort();
            for version_root in versions.into_iter().filter(|path| {
                fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_dir())
            }) {
                let path = version_root.join("ailig-build.json");
                if !path.is_file() {
                    continue;
                }
                let build = read_json(&path)?;
                validate_any_project_build(&build)?;
                let expected = installed_build_path(
                    root,
                    build["project"]["name"]
                        .as_str()
                        .ok_or("project name missing")?,
                    build["build_sha256"]
                        .as_str()
                        .ok_or("build identity missing")?,
                )?;
                if path != expected {
                    return Err(format!(
                        "installed build has mismatched path: {}",
                        path.display()
                    ));
                }
                builds.push(json!({
                    "name": build["project"]["name"],
                    "build_sha256": build["build_sha256"],
                    "path": path.to_string_lossy().replace('\\', "/"),
                }));
            }
        }
    }
    println!("{}", json!({"builds": builds}));
    Ok(0)
}

fn collect_installed_builds(store: &Path) -> Result<Vec<Value>> {
    if !store.exists() {
        return Ok(Vec::new());
    }
    if !fs::symlink_metadata(store)
        .map_err(|error| format!("{}: {error}", store.display()))?
        .file_type()
        .is_dir()
    {
        return Err("AILIG build store must be a real directory".into());
    }
    let mut paths = Vec::new();
    for name in fs::read_dir(store).map_err(|error| format!("{}: {error}", store.display()))? {
        let name = name.map_err(|error| error.to_string())?.path();
        if !fs::symlink_metadata(&name).is_ok_and(|metadata| metadata.file_type().is_dir()) {
            continue;
        }
        for version in
            fs::read_dir(&name).map_err(|error| format!("{}: {error}", name.display()))?
        {
            let version = version.map_err(|error| error.to_string())?.path();
            if fs::symlink_metadata(&version).is_ok_and(|metadata| metadata.file_type().is_dir()) {
                let path = version.join("ailig-build.json");
                if path.is_file() {
                    paths.push(path);
                }
            }
        }
    }
    paths.sort();
    let mut builds = Vec::new();
    for path in paths {
        let build = read_json(&path)?;
        validate_any_project_build(&build)?;
        let expected = installed_build_path(
            store,
            build["project"]["name"]
                .as_str()
                .ok_or("installed project name missing")?,
            build["build_sha256"]
                .as_str()
                .ok_or("installed build identity missing")?,
        )?;
        if path != expected {
            return Err(format!(
                "installed build has mismatched path: {}",
                path.display()
            ));
        }
        if matches!(
            build["schema"].as_str(),
            Some("ailig.project-build/0.2" | "ailig.project-build/0.3" | "ailig.project-build/0.4")
        ) {
            builds.push(build);
        }
    }
    Ok(builds)
}

fn lock_ailig_project(path: &str, store: &str) -> Result<i32> {
    let root = Path::new(path);
    if !root.is_dir() {
        return Err("ailig lock requires a project directory".into());
    }
    let manifest_path = root.join("ailig-project.json");
    let manifest = read_json(&manifest_path)?;
    validate_project_manifest_0_3(&manifest)?;
    let builds = collect_installed_builds(Path::new(store))?;
    let lock = build_project_lock_0_1(&manifest, &builds)?;
    let output = root.join("ailig-lock.json");
    let bytes = serde_json::to_vec_pretty(&lock).map_err(|error| error.to_string())?;
    let changed = match fs::read(&output) {
        Ok(existing) => existing != [bytes.clone(), b"\n".to_vec()].concat(),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => true,
        Err(error) => return Err(format!("{}: {error}", output.display())),
    };
    if changed {
        crate::content_store::atomic_write(&output, &[bytes, b"\n".to_vec()].concat())
            .map_err(|error| error.to_string())?;
    }
    println!(
        "{}",
        json!({"locked":true, "changed":changed, "path":output.to_string_lossy().replace('\\', "/"), "lock_sha256":lock["lock_sha256"], "dependencies":lock["dependencies"].as_array().map_or(0, Vec::len)})
    );
    Ok(0)
}

fn pin_installed_build(store: &str, name: &str, alias: &str, build_sha256: &str) -> Result<i32> {
    let root = Path::new(store);
    load_installed_build(root, name, build_sha256)?;
    reject_alias_redirects(root, name)?;
    let path = alias_path(root, name, alias)?;
    let previous = match fs::symlink_metadata(&path) {
        Ok(metadata) => {
            if !metadata.file_type().is_file() {
                return Err(format!(
                    "AILIG alias is not a real file: {}",
                    path.display()
                ));
            }
            Some(read_alias_identity(&path)?)
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => None,
        Err(error) => return Err(format!("{}: {error}", path.display())),
    };
    let changed = previous.as_deref() != Some(build_sha256);
    if changed {
        crate::content_store::atomic_write(&path, format!("{build_sha256}\n").as_bytes())
            .map_err(|error| error.to_string())?;
    }
    println!(
        "{}",
        json!({
            "pinned": true,
            "changed": changed,
            "name": name,
            "alias": alias,
            "build_sha256": build_sha256,
            "previous_build_sha256": previous,
        })
    );
    Ok(0)
}

fn list_build_aliases(store: &str, name: &str) -> Result<i32> {
    let root = Path::new(store);
    reject_alias_redirects(root, name)?;
    let refs = root.join(name).join(".refs");
    let mut aliases = Vec::new();
    if refs.exists() {
        let mut paths = fs::read_dir(&refs)
            .map_err(|error| format!("{}: {error}", refs.display()))?
            .map(|entry| {
                entry
                    .map(|item| item.path())
                    .map_err(|error| error.to_string())
            })
            .collect::<Result<Vec<_>>>()?;
        paths.sort();
        for path in paths {
            let metadata = fs::symlink_metadata(&path)
                .map_err(|error| format!("{}: {error}", path.display()))?;
            if !metadata.file_type().is_file() {
                continue;
            }
            let alias = path
                .file_name()
                .and_then(|part| part.to_str())
                .ok_or("AILIG alias filename is not UTF-8")?;
            validate_alias(alias)?;
            let build_sha256 = read_alias_identity(&path)?;
            load_installed_build(root, name, &build_sha256)?;
            aliases.push(json!({"alias": alias, "build_sha256": build_sha256}));
        }
    }
    println!("{}", json!({"name": name, "aliases": aliases}));
    Ok(0)
}

fn resolve_build_alias(store: &Path, name: &str, alias: &str) -> Result<(String, PathBuf)> {
    reject_alias_redirects(store, name)?;
    let path = alias_path(store, name, alias)?;
    let build_sha256 = read_alias_identity(&path)?;
    let (build_path, _) = load_installed_build(store, name, &build_sha256)?;
    Ok((build_sha256, build_path))
}

fn unpin_installed_build(store: &str, name: &str, alias: &str) -> Result<i32> {
    let root = Path::new(store);
    reject_alias_redirects(root, name)?;
    let path = alias_path(root, name, alias)?;
    let build_sha256 = read_alias_identity(&path)?;
    fs::remove_file(&path).map_err(|error| format!("{}: {error}", path.display()))?;
    let refs = root.join(name).join(".refs");
    let removed_refs_directory = fs::read_dir(&refs)
        .map_err(|error| format!("{}: {error}", refs.display()))?
        .next()
        .is_none();
    if removed_refs_directory {
        fs::remove_dir(&refs).map_err(|error| format!("{}: {error}", refs.display()))?;
    }
    println!(
        "{}",
        json!({
            "unpinned": true,
            "name": name,
            "alias": alias,
            "build_sha256": build_sha256,
            "removed_refs_directory": removed_refs_directory,
        })
    );
    Ok(0)
}

fn uninstall_ailig_build(store: &str, name: &str, build_sha256: &str) -> Result<i32> {
    let root = Path::new(store);
    let (path, _) = load_installed_build(root, name, build_sha256)?;
    reject_alias_redirects(root, name)?;
    let refs = root.join(name).join(".refs");
    if refs.exists() {
        for entry in fs::read_dir(&refs).map_err(|error| format!("{}: {error}", refs.display()))? {
            let alias_path = entry.map_err(|error| error.to_string())?.path();
            if fs::symlink_metadata(&alias_path)
                .is_ok_and(|metadata| metadata.file_type().is_file())
                && read_alias_identity(&alias_path)? == build_sha256
            {
                return Err(format!(
                    "installed build is pinned by alias {}",
                    alias_path
                        .file_name()
                        .and_then(|part| part.to_str())
                        .unwrap_or("<invalid>")
                ));
            }
        }
    }
    fs::remove_file(&path).map_err(|error| format!("{}: {error}", path.display()))?;
    let version_root = path
        .parent()
        .ok_or("installed build has no version directory")?;
    let removed_version_directory = fs::read_dir(version_root)
        .map_err(|error| format!("{}: {error}", version_root.display()))?
        .next()
        .is_none();
    if removed_version_directory {
        fs::remove_dir(version_root)
            .map_err(|error| format!("{}: {error}", version_root.display()))?;
    }
    println!(
        "{}",
        json!({
            "uninstalled": true,
            "name": name,
            "build_sha256": build_sha256,
            "removed_version_directory": removed_version_directory,
        })
    );
    Ok(0)
}

fn check_g_function_path(path: &str) -> Result<i32> {
    let input = Path::new(path);
    if input.is_dir() {
        let manifest = read_project_manifest(input)?;
        if manifest["schema"] == "ailig.project/0.3" {
            return Err("project 0.3 check requires: ailig check PROJECT --store STORE".into());
        }
        if manifest["schema"] == "ailig.project/0.2" {
            let sources = read_project_sources_0_2(input, &manifest)?;
            let (interface, bodies, symbols) = compile_g_module_set_0_2(
                &sources,
                manifest["entry_module"]
                    .as_str()
                    .ok_or("entry module missing")?,
                manifest["entrypoint"]
                    .as_str()
                    .ok_or("entrypoint missing")?,
            )?;
            println!(
                "{}",
                json!({
                    "valid": true, "project_sha256": manifest["project_sha256"],
                    "sources": sources.len(), "functions": bodies.len(),
                    "symbols": symbols, "module_sha256": interface["module_sha256"],
                })
            );
            return Ok(0);
        }
    }
    let (source_path, _) = resolve_project_source(path)?;
    let source_name = source_path.to_string_lossy().replace('\\', "/");
    let source = fs::read_to_string(&source_path)
        .map_err(|error| format!("{}: {error}", source_path.display()))?;
    check_legacy_source(&source, &source_name)
}

fn check_legacy_source(source: &str, source_name: &str) -> Result<i32> {
    match compile_g_function_with_source_map_0_2(source, source_name) {
        Ok((interface, bodies, source_map)) => {
            let exports = interface["functions"]
                .as_array()
                .ok_or("interface functions must be an array")?
                .iter()
                .filter(|function| function["export"] == true)
                .map(|function| function["name"].clone())
                .collect::<Vec<_>>();
            println!(
                "{}",
                json!({
                    "valid": true,
                    "module": interface["module"],
                    "profile": interface["profile"],
                    "functions": bodies.len(),
                    "exports": exports,
                    "module_sha256": interface["module_sha256"],
                    "source_sha256": source_map["source_sha256"],
                    "source_map_sha256": source_map["source_map_sha256"],
                })
            );
            Ok(0)
        }
        Err(diagnostic) => {
            eprintln!("{}", diagnostic.as_value());
            Ok(2)
        }
    }
}

fn eval_g_function_path(path: &str, entrypoint: &str, values: &str) -> Result<i32> {
    let input = Path::new(path);
    if input.is_dir() {
        let manifest = read_project_manifest(input)?;
        if manifest["schema"] == "ailig.project/0.3" {
            return Err("project 0.3 run requires: ailig run PROJECT VALUES --store STORE".into());
        }
        if manifest["schema"] == "ailig.project/0.2" {
            let sources = read_project_sources_0_2(input, &manifest)?;
            let build = build_project_build_0_2(&manifest, &sources)?;
            let values = read_json_path_or_inline(values)?;
            let outcome = execute_project_build_values_0_2(
                &build,
                values.as_array().ok_or("values must be an array")?,
            )?;
            let mut summary = json!({
                "status": outcome["status"], "build_sha256": build["build_sha256"],
                "linked_sha256": outcome["linked_sha256"],
                "outcome_sha256": outcome["outcome_sha256"],
            });
            let object = summary.as_object_mut().expect("execution summary");
            if outcome["status"] == "succeeded" {
                object.insert(
                    "value".into(),
                    outcome["receipt"]["result"]["value"].clone(),
                );
                object.insert(
                    "type_sha256".into(),
                    outcome["receipt"]["result"]["type_sha256"].clone(),
                );
            } else {
                object.insert("failure".into(), outcome["failure"].clone());
            }
            println!("{summary}");
            return Ok(0);
        }
    }
    let (source_path, project_entrypoint) = resolve_project_source(path)?;
    let entrypoint = if Path::new(path).is_dir() {
        &project_entrypoint
    } else {
        entrypoint
    };
    let source_name = source_path.to_string_lossy().replace('\\', "/");
    let source = fs::read_to_string(&source_path)
        .map_err(|error| format!("{}: {error}", source_path.display()))?;
    let values = read_json_path_or_inline(values)?;
    let values = values.as_array().ok_or("values must be an array")?;
    let result = run_g_function_values_0_2(&source, &source_name, entrypoint, values)?;
    println!("{}", summarize_g_function_result(&result)?);
    Ok(0)
}

fn corpus(root: &Path) -> Result<(usize, usize)> {
    let mut count = 0;
    let mut failures = 0;
    for (expected, directory) in [
        (true, root.join("positive")),
        (false, root.join("negative")),
    ] {
        let mut paths = fs::read_dir(&directory)
            .map_err(|e| format!("{}: {e}", directory.display()))?
            .map(|entry| entry.map(|e| e.path()).map_err(|e| e.to_string()))
            .collect::<Result<Vec<PathBuf>>>()?;
        paths.sort();
        for path in paths
            .into_iter()
            .filter(|p| p.extension().is_some_and(|e| e == "json"))
        {
            count += 1;
            let name = path
                .file_name()
                .and_then(|n| n.to_str())
                .ok_or_else(|| "invalid filename".to_string())?;
            let kind = name
                .split('.')
                .rev()
                .nth(1)
                .ok_or_else(|| format!("unknown kind in {name}"))?;
            let outcome = read_json(&path).and_then(|value| validate(kind, &value));
            match (expected, outcome) {
                (true, Ok(())) => println!("OK accepted {}", path.display()),
                (false, Err(error)) => println!("OK rejected {}: {error}", path.display()),
                (true, Err(error)) => {
                    failures += 1;
                    println!("FAIL expected valid {}: {error}", path.display());
                }
                (false, Ok(())) => {
                    failures += 1;
                    println!("FAIL expected rejection {}", path.display());
                }
            }
        }
    }
    Ok((count, failures))
}

fn batch(root: &Path) -> Result<()> {
    let mut paths = fs::read_dir(root)
        .map_err(|e| format!("{}: {e}", root.display()))?
        .map(|entry| entry.map(|e| e.path()).map_err(|e| e.to_string()))
        .collect::<Result<Vec<PathBuf>>>()?;
    paths.sort();
    for path in paths
        .into_iter()
        .filter(|p| p.extension().is_some_and(|e| e == "json"))
    {
        let name = path
            .file_name()
            .and_then(|n| n.to_str())
            .ok_or_else(|| "invalid filename".to_string())?;
        let kind = name
            .split('.')
            .rev()
            .nth(1)
            .ok_or_else(|| format!("unknown kind in {name}"))?;
        let outcome = read_json(&path).and_then(|value| validate(kind, &value));
        println!(
            "{}",
            json!({"file": name, "valid": outcome.is_ok(), "error": outcome.err()})
        );
    }
    Ok(())
}

fn execute_batch(root: &Path) -> Result<()> {
    let mut paths = fs::read_dir(root)
        .map_err(|e| format!("{}: {e}", root.display()))?
        .map(|entry| entry.map(|e| e.path()).map_err(|e| e.to_string()))
        .collect::<Result<Vec<PathBuf>>>()?;
    paths.sort();
    for path in paths
        .into_iter()
        .filter(|p| p.extension().is_some_and(|e| e == "json"))
    {
        let name = path
            .file_name()
            .and_then(|n| n.to_str())
            .ok_or_else(|| "invalid filename".to_string())?;
        let outcome = read_json(&path).and_then(|value| execute_module(&value, None));
        match outcome {
            Ok(result) => println!(
                "{}",
                json!({"file": name, "success": true, "result": result})
            ),
            Err(error) => println!(
                "{}",
                json!({"file": name, "success": false, "error": error})
            ),
        }
    }
    Ok(())
}

fn compile_g_batch(root: &Path) -> Result<()> {
    let mut paths = fs::read_dir(root)
        .map_err(|error| format!("{}: {error}", root.display()))?
        .map(|entry| {
            entry
                .map(|item| item.path())
                .map_err(|error| error.to_string())
        })
        .collect::<Result<Vec<PathBuf>>>()?;
    paths.sort();
    for path in paths.into_iter().filter(|path| {
        path.extension()
            .is_some_and(|extension| extension == "ailig")
    }) {
        let name = path
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or("invalid filename")?;
        let source =
            fs::read_to_string(&path).map_err(|error| format!("{}: {error}", path.display()))?;
        match compile_g(&source, name) {
            Ok(module) => println!(
                "{}",
                json!({"file": name, "success": true, "module": module})
            ),
            Err(error) => println!(
                "{}",
                json!({"file": name, "success": false, "diagnostic": error.as_value()})
            ),
        }
    }
    Ok(())
}

fn compile_g_map_batch(root: &Path) -> Result<()> {
    let mut paths = fs::read_dir(root)
        .map_err(|error| format!("{}: {error}", root.display()))?
        .map(|entry| {
            entry
                .map(|item| item.path())
                .map_err(|error| error.to_string())
        })
        .collect::<Result<Vec<PathBuf>>>()?;
    paths.sort();
    for path in paths
        .into_iter()
        .filter(|path| path.extension().is_some_and(|ext| ext == "ailig"))
    {
        let name = path
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or("invalid filename")?;
        let source =
            fs::read_to_string(&path).map_err(|error| format!("{}: {error}", path.display()))?;
        match compile_g_with_source_map(&source, name) {
            Ok(receipt) => println!(
                "{}",
                json!({"file": name, "success": true, "module": receipt.module, "source_map": receipt.source_map.as_value()})
            ),
            Err(error) => println!(
                "{}",
                json!({"file": name, "success": false, "error": error.to_string()})
            ),
        }
    }
    Ok(())
}

fn source_map_binding_batch(root: &Path) -> Result<()> {
    let mut maps = fs::read_dir(root)
        .map_err(|error| format!("{}: {error}", root.display()))?
        .map(|entry| {
            entry
                .map(|item| item.path())
                .map_err(|error| error.to_string())
        })
        .collect::<Result<Vec<PathBuf>>>()?;
    maps.retain(|path| path.to_string_lossy().ends_with(".source-map.json"));
    maps.sort();
    for map_path in maps {
        let name = map_path
            .file_name()
            .and_then(|name| name.to_str())
            .ok_or("invalid filename")?;
        let prefix = name
            .strip_suffix(".source-map.json")
            .ok_or("invalid source map filename")?;
        let module_path = root.join(format!("{prefix}.module.json"));
        let outcome = read_json(&map_path).and_then(|map| {
            let module = read_json(&module_path)?;
            validate_source_map(&map, Some(&module))
        });
        println!(
            "{}",
            json!({"file": name, "valid": outcome.is_ok(), "error": outcome.err()})
        );
    }
    Ok(())
}

pub fn run() -> Result<i32> {
    let args: Vec<String> = env::args().collect();
    match args.as_slice() {
        [_, command, source, entrypoint, arguments, limits] if command == "run-g-profile-0.4" => {
            let (_,_,linked)=crate::g_profile_0_4::compile(&read_epoch_source(Path::new(source))?)?;
            println!("{}",execute_structured_linked_module_outcome_0_3(&linked,&json!(entrypoint),&read_json_path_or_inline(arguments)?,&read_json_path_or_inline(limits)?)?); Ok(0)
        }
        [_, command, input] if command == "simulate-dma-queues-0.1" => {
            let source = read_epoch_source(Path::new(input))?;
            println!("{}", crate::dma_memory_0_4::execute_queues(&source)?);
            Ok(0)
        }
        [_, command, input] if command == "simulate-dma-irq-0.1" => {
            let source = read_epoch_source(Path::new(input))?;
            println!("{}", crate::dma_memory_0_4::execute_irq(&source)?);
            Ok(0)
        }
        [_, command, input] if command == "simulate-dma-0.1" => {
            let source = read_epoch_source(Path::new(input))?;
            println!("{}", crate::dma_memory_0_4::execute(&source)?);
            Ok(0)
        }
        [_, family, rest @ ..] if family == "flow-0.5" => crate::flow_0_5::cli(rest),
        [_, command, input] if command == "simulate-mmu-0.1" => {
            let source = read_epoch_source(Path::new(input))?;
            println!("{}", crate::mmu_memory_0_4::execute(&source)?);
            Ok(0)
        }
        [_, command, input] if command == "simulate-device-0.1" => {
            let source = read_epoch_source(Path::new(input))?;
            println!("{}", crate::device_memory_0_4::execute(&source)?);
            Ok(0)
        }
        [_, command, input] if command == "encode-physical-value-0.4" || command == "decode-physical-value-0.4" || command == "execute-provenance-memory-trace-0.4" || command == "check-provenance-memory-receipt-0.4" || command == "check-structured-memory-module-0.4" || command == "execute-structured-memory-program-0.4" || command == "check-structured-memory-execution-receipt-0.4" => {
            use std::io::Read;
            let mut bytes=Vec::new();
            let maximum=if command=="check-structured-memory-execution-receipt-0.4" {32*1048576} else if command=="execute-structured-memory-program-0.4" {16*1048576} else if command=="check-provenance-memory-receipt-0.4" {24*1048576} else {8*1048576};
            fs::File::open(input).map_err(|e|e.to_string())?.take(maximum+1).read_to_end(&mut bytes).map_err(|e|e.to_string())?;
            if bytes.len() as u64>maximum {return Err("physical memory input exceeds policy".into());}
            let request: Value=serde_json::from_slice(&bytes).map_err(|e|e.to_string())?;
            if command=="check-structured-memory-execution-receipt-0.4" {
                let o=request.as_object().ok_or("receipt check requires object")?;
                if o.len()!=2||!o.contains_key("program")||!o.contains_key("receipt"){return Err("receipt check members differ".into());}
                if crate::memory_execution_0_4::execute(&request["program"])?!=request["receipt"]{return Err("memory execution receipt differs from replay".into());}
                println!("{}",json!({"valid":true}));return Ok(0);
            }
            if command=="execute-structured-memory-program-0.4" {println!("{}",crate::memory_execution_0_4::execute(&request)?);return Ok(0);}
            if command=="check-structured-memory-module-0.4" {
                crate::memory_cir_0_4::validate(&request)?;
                println!("{}",json!({"valid":true}));return Ok(0);
            }
            if command=="check-provenance-memory-receipt-0.4" {
                let object=request.as_object().ok_or("receipt check requires object")?;
                if object.len()!=2 || !object.contains_key("trace") || !object.contains_key("receipt") {return Err("receipt check members differ".into());}
                let expected=crate::provenance_memory_0_4::execute(&request["trace"])?;
                if expected!=request["receipt"] {return Err("provenance receipt differs from replay".into());}
                println!("{}",json!({"valid":true}));return Ok(0);
            }
            if command=="execute-provenance-memory-trace-0.4" {
                println!("{}",crate::provenance_memory_0_4::execute(&request)?);
                return Ok(0);
            }
            let key=if command=="encode-physical-value-0.4" {"value"} else {"payload"};
            let object=request.as_object().ok_or("codec request must be an object")?;
            if object.len()!=2 || !object.contains_key("layout") || !object.contains_key(key) {return Err("codec request members differ".into());}
            let output=if command=="encode-physical-value-0.4" {
                crate::physical_codec_0_4::encode(&request["layout"],&request[key],None)?
            } else {crate::physical_codec_0_4::decode(&request["layout"],&request[key],None)?};
            println!("{}",output);Ok(0)
        }
        [_, command, input] if command == "build-physical-layout-0.4" || command == "check-physical-layout-0.4" => {
            let value: Value=serde_json::from_str(&read_epoch_source(Path::new(input))?).map_err(|e|e.to_string())?;
            if command == "build-physical-layout-0.4" {
                println!("{}",crate::physical_layout_0_4::build(&value)?);
            } else {
                crate::physical_layout_0_4::validate(&value)?;
                println!("{}",json!({"valid":true}));
            }
            Ok(0)
        }
        [_, command, source] if command == "compile-g-memory-0.4" || command == "format-g-memory-0.4" => {
            let source=read_epoch_source(Path::new(source))?;
            if command=="compile-g-memory-0.4" {println!("{}",crate::g_memory_0_4::compile(&source)?);}else{print!("{}",crate::g_memory_0_4::format(&source)?);}Ok(0)
        }
        [_, command, source, name] if command == "source-map-g-memory-0.4" => {
            println!("{}",crate::g_memory_0_4::source_map(&read_epoch_source(Path::new(source))?,name)?);Ok(0)
        }
        [_, command, source] if command == "compile-g-profile-0.4" => {
            let (interface,bodies,linked)=crate::g_profile_0_4::compile(&read_epoch_source(Path::new(source))?)?;
            println!("{}",json!({"interface":interface,"bodies":bodies,"linked":linked})); Ok(0)
        }
        [_, command, source] if command == "format-g-profile-0.4" => {
            print!("{}",crate::g_profile_0_4::format(&read_epoch_source(Path::new(source))?)?); Ok(0)
        }
        [_, command, source, name] if command == "source-map-g-profile-0.4" => {
            println!("{}",crate::g_profile_0_4::source_map(&read_epoch_source(Path::new(source))?,name)?); Ok(0)
        }
        [_, command, source, arguments, limits] if command == "compile-g-epoch-0.4" => {
            let text=read_epoch_source(Path::new(source))?;
            println!("{}", crate::g_epoch_0_4::compile(&text,&read_json_path_or_inline(arguments)?,&read_json_path_or_inline(limits)?)?); Ok(0)
        }
        [_, command, source] if command == "format-g-epoch-0.4" => {
            print!("{}", crate::g_epoch_0_4::format(&read_epoch_source(Path::new(source))?)?); Ok(0)
        }
        [_, command, source, name] if command == "source-map-g-epoch-0.4" => {
            println!("{}", crate::g_epoch_0_4::source_map(&read_epoch_source(Path::new(source))?,name)?); Ok(0)
        }
        [_, command, program] if command == "start-loop-epochs-0.4" => {
            println!("{}",crate::structured_epoch_0_4::start(&crate::structured_epoch_0_4::read_input(Path::new(program),1048576)?)?);Ok(0)
        }
        [_, command, program, checkpoint, expected] if command == "execute-loop-epoch-0.4" || command == "cancel-loop-epoch-0.4" => {
            println!("{}",crate::structured_epoch_0_4::execute(&crate::structured_epoch_0_4::read_input(Path::new(program),1048576)?,&crate::structured_epoch_0_4::read_input(Path::new(checkpoint),131072)?,expected,command=="cancel-loop-epoch-0.4")?);Ok(0)
        }
        [_, command, path] if command == "systems-integer-cases-0.4" => {
            let result=crate::systems_integer_0_4::evaluate_cases(&read_json(Path::new(path))?)?;
            println!("{}",result);
            Ok(0)
        }
        [_, family, rest @ ..] if family == "hosted-create" => crate::hosted_create_0_4::cli(rest),
        [_, family, rest @ ..] if family == "hosted-files" => crate::hosted_file_0_4::cli(rest),
        [_, family, rest @ ..] if family == "hosted-clock" => crate::hosted_clock_0_4::cli(rest),
        [_, family, rest @ ..] if family == "structured" => crate::structured_project_cli_0_3::run(rest),
        [_, command, path] if command == "corpus" => {
            let (artifacts, failures) = corpus(Path::new(path))?;
            println!(
                "{}",
                json!({"artifacts": artifacts, "failures": failures, "validator": "rust-independent/0.1"})
            );
            Ok(if failures == 0 { 0 } else { 1 })
        }
        [_, command, path] if command == "batch" => {
            batch(Path::new(path))?;
            Ok(0)
        }
        [_, command, path] if command == "execute" => {
            let value = read_json(Path::new(path))?;
            println!("{}", execute_module(&value, None)?);
            Ok(0)
        }
        [_, command, body, arguments, limit] if command == "execute-bounded-body-0.3" => {
            let body = read_json(Path::new(body))?;
            let arguments = read_json_path_or_inline(arguments)?;
            let limit = limit.parse::<u64>().map_err(|_| "limit must be u64")?;
            println!(
                "{}",
                execute_typed_function_body_0_3(
                    &body,
                    arguments.as_array().ok_or("arguments must be an array")?,
                    limit,
                )?
            );
            Ok(0)
        }
        [_, command, body, arguments, limit] if command == "execute-bounded-outcome-0.3" => {
            let body = read_json(Path::new(body))?;
            let arguments = read_json_path_or_inline(arguments)?;
            let limit = read_json_path_or_inline(limit)?;
            println!(
                "{}",
                execute_typed_function_body_outcome_0_3(&body, &arguments, &limit)?
            );
            Ok(0)
        }
        [_, command, path] if command == "execute-batch" => {
            execute_batch(Path::new(path))?;
            Ok(0)
        }
        [_, command, path] if command == "compile-g" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            match compile_g(&source, path) {
                Ok(module) => println!("{module}"),
                Err(diagnostic) => {
                    eprintln!("{}", diagnostic.as_value());
                    return Ok(2);
                }
            }
            Ok(0)
        }
        [_, command, path] if command == "compile-g-bounded-0.3" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            match compile_g_bounded_0_3(&source) {
                Ok((interface, bodies)) => {
                    println!("{}", json!({"interface":interface,"bodies":bodies}))
                }
                Err(diagnostic) => {
                    eprintln!("{}", diagnostic.as_value());
                    return Ok(2);
                }
            }
            Ok(0)
        }
        [_, command, path] if command == "format-g-bounded-0.3" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            match format_g_bounded_0_3(&source) {
                Ok(formatted) => print!("{formatted}"),
                Err(diagnostic) => {
                    eprintln!("{}", diagnostic.as_value());
                    return Ok(2);
                }
            }
            Ok(0)
        }
        [_, command, path] if command == "compile-g-structured-0.3" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            match compile_g_structured_0_3(&source) {
                Ok((interface, bodies, linked)) => println!("{}", json!({"interface":interface,"bodies":bodies,"linked":linked})),
                Err(diagnostic) => { eprintln!("{}", diagnostic.as_value()); return Ok(2); }
            }
            Ok(0)
        }
        [_, command, path] if command == "format-g-structured-0.3" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            match format_g_structured_0_3(&source) {
                Ok(formatted) => print!("{formatted}"),
                Err(diagnostic) => { eprintln!("{}", diagnostic.as_value()); return Ok(2); }
            }
            Ok(0)
        }
        [_, command, path, source_name] if command == "map-g-structured-0.3" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            println!("{}", build_g_structured_source_map_0_3(&source, source_name)?);
            Ok(0)
        }
        [_, command, path, source_name, entrypoint, arguments, limits] if command == "run-g-structured-transaction-0.3" => {
            let source=fs::read_to_string(path).map_err(|error|format!("{path}: {error}"))?;let entrypoint=json!(entrypoint);let arguments=read_json_path_or_inline(arguments)?;let limits=read_json_path_or_inline(limits)?;
            println!("{}",run_g_structured_transaction_0_3(&source,source_name,&entrypoint,&arguments,&limits)?);Ok(0)
        }
        [_, command, manifest, source] if command == "build-structured-project-0.3" => {
            let manifest=read_json(Path::new(manifest))?;let source=fs::read_to_string(source).map_err(|error|format!("{source}: {error}"))?;println!("{}",build_structured_project_0_3(&manifest,&source)?);Ok(0)
        }
        [_, command, build, manifest] if command == "test-structured-project-0.3" => {
            let build=read_json(Path::new(build))?;let manifest=read_json(Path::new(manifest))?;println!("{}",run_structured_project_tests_0_3(&build,&manifest)?);Ok(0)
        }
        [_, command, path, source_name, entrypoint, arguments, limit]
            if command == "run-g-bounded-transaction-0.3" =>
        {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            let arguments = read_json_path_or_inline(arguments)?;
            let limit = read_json_path_or_inline(limit)?;
            println!(
                "{}",
                run_g_bounded_transaction_0_3(
                    &source,
                    source_name,
                    entrypoint,
                    &arguments,
                    &limit,
                )?
            );
            Ok(0)
        }
        [_, command, manifest, source, lock, root] if command == "build-locked-structured-project-0.3" => {
            let manifest=read_json(Path::new(manifest))?;let source=fs::read_to_string(source).map_err(|error|format!("{source}: {error}"))?;let lock=read_json(Path::new(lock))?;let store=StructuredPackageStore03::new(root).map_err(|error|error.to_string())?;let resolved=resolve_structured_package_lock_0_3(&lock,&store)?;println!("{}",build_locked_structured_project_0_3(&manifest,&source,&lock,&resolved)?);Ok(0)
        }
        [_, command, build, manifest] if command == "test-locked-structured-project-0.3" => {
            let build=read_json(Path::new(build))?;let manifest=read_json(Path::new(manifest))?;println!("{}",run_locked_structured_project_tests_0_3(&build,&manifest)?);Ok(0)
        }
        [_, command, project, source] if command == "build-bounded-project-0.3" => {
            let project = read_json(Path::new(project))?;
            let source = fs::read_to_string(source).map_err(|error| format!("{source}: {error}"))?;
            println!("{}", build_bounded_project_0_3(&project, &source)?);
            Ok(0)
        }
        [_, command, build, tests] if command == "test-bounded-project-0.3" => {
            let build = read_json(Path::new(build))?;
            let tests = read_json(Path::new(tests))?;
            println!("{}", run_bounded_project_tests_0_3(&build, &tests)?);
            Ok(0)
        }
        [_, command, build] if command == "build-bounded-runtime-artifact-0.3" => {
            let build = read_json(Path::new(build))?;
            println!("{}", build_bounded_runtime_artifact_0_3(&build)?);
            Ok(0)
        }
        [_, command, build] if command == "build-structured-runtime-artifact-0.3" => {
            let build=read_json(Path::new(build))?;println!("{}",build_structured_runtime_artifact_0_3(&build)?);Ok(0)
        }
        [_, command, artifact, arguments] if command == "execute-structured-runtime-artifact-0.3" => {
            let artifact=read_json(Path::new(artifact))?;let arguments=read_json_path_or_inline(arguments)?;println!("{}",execute_structured_runtime_artifact_0_3(&artifact,&arguments)?);Ok(0)
        }
        [_, command, artifact, arguments] if command == "execute-bounded-runtime-artifact-0.3" => {
            let artifact = read_json(Path::new(artifact))?;
            let arguments = read_json_path_or_inline(arguments)?;
            println!("{}", execute_bounded_runtime_artifact_0_3(&artifact, &arguments)?);
            Ok(0)
        }
        [_, command, path] if command == "compile-g-0.2" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            let (interface, body) = compile_g_0_2(&source)?;
            println!("{}", json!({"interface": interface, "body": body}));
            Ok(0)
        }
        [_, command, path] if command == "compile-g-functions-0.2" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            match compile_g_function_0_2(&source) {
                Ok((interface, bodies)) => println!("{}", json!({"interface": interface, "bodies": bodies})),
                Err(diagnostic) => {
                    eprintln!("{}", diagnostic.as_value());
                    return Ok(2);
                }
            }
            Ok(0)
        }
        [_, command, sources, entry_module, entrypoint]
            if command == "compile-g-module-set-0.2" =>
        {
            let value = read_json_path_or_inline(sources)?;
            let object = value.as_object().ok_or("sources must be an object")?;
            let sources = object
                .iter()
                .map(|(path, source)| {
                    source
                        .as_str()
                        .map(|source| (path.clone(), source.to_owned()))
                        .ok_or_else(|| format!("source {path} must be a string"))
                })
                .collect::<Result<BTreeMap<_, _>>>()?;
            let (interface, bodies, symbols) =
                compile_g_module_set_0_2(&sources, entry_module, entrypoint)?;
            println!(
                "{}",
                json!({"interface": interface, "bodies": bodies, "symbols": symbols})
            );
            Ok(0)
        }
        [_, command, path] if command == "check-g-functions-0.2" => {
            check_g_function_path(path)
        }
        [_, command, path] if command == "compile-g-functions-source-map-0.2" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            let source_name = path.replace('\\', "/");
            match compile_g_function_with_source_map_0_2(&source, &source_name) {
                Ok((interface, bodies, source_map)) => println!(
                    "{}",
                    json!({"interface": interface, "bodies": bodies, "source_map": source_map})
                ),
                Err(diagnostic) => {
                    eprintln!("{}", diagnostic.as_value());
                    return Ok(2);
                }
            }
            Ok(0)
        }
        [_, command, path, entrypoint, arguments]
            if command == "run-g-functions-0.2" =>
        {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            let source_name = path.replace('\\', "/");
            let arguments = read_json(Path::new(arguments))?;
            let arguments = arguments
                .as_array()
                .ok_or("arguments must be an array")?;
            match compile_link_execute_g_function_0_2(
                &source,
                &source_name,
                entrypoint,
                arguments,
            ) {
                Ok(transaction) => println!("{transaction}"),
                Err(error) => {
                    eprintln!("{}", error.as_value()?);
                    return Ok(2);
                }
            }
            Ok(0)
        }
        [_, command, path, entrypoint, arguments]
            if command == "run-g-functions-total-0.2" =>
        {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            let source_name = path.replace('\\', "/");
            let arguments = read_json(Path::new(arguments))?;
            let arguments = arguments.as_array().ok_or("arguments must be an array")?;
            println!(
                "{}",
                run_g_function_transaction_0_2(&source, &source_name, entrypoint, arguments)?
            );
            Ok(0)
        }
        [_, command, path, entrypoint, values]
            if command == "run-g-function-values-0.2" =>
        {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            let source_name = path.replace('\\', "/");
            let values = read_json_path_or_inline(values)?;
            let values = values.as_array().ok_or("values must be an array")?;
            println!("{}", run_g_function_values_0_2(
                &source, &source_name, entrypoint, values,
            )?);
            Ok(0)
        }
        [_, command, path, entrypoint, values]
            if command == "eval-g-function-values-0.2" =>
        {
            eval_g_function_path(path, entrypoint, values)
        }
        [_, command, path, flag, store] if command == "check" && flag == "--store" => {
            check_locked_ailig_project(path, store)
        }
        [_, command, path] if command == "check" => {
            if Path::new(path).is_dir() {
                return check_g_function_path(path);
            }
            let source = read_epoch_source(Path::new(path))?;
            let name = path.replace('\\', "/");
            match crate::check_source::check(&source, &name) {
                Ok(Some(report)) => { println!("{report}"); Ok(0) }
                Ok(None) => check_legacy_source(&source, &name),
                Err(error) => { eprintln!("{error}"); Ok(2) }
            }
        }
        [_, command, path] if command == "new" => create_ailig_project(path),
        [_, command, name, version, sources, entry_module, entrypoint]
            if command == "build-project-manifest-0.2" =>
        {
            let sources = read_json_path_or_inline(sources)?;
            let sources = sources
                .as_array()
                .ok_or("sources must be an array")?
                .iter()
                .map(|source| {
                    source
                        .as_str()
                        .map(str::to_owned)
                        .ok_or_else(|| "source path must be a string".to_owned())
                })
                .collect::<Result<Vec<_>>>()?;
            println!(
                "{}",
                build_project_manifest_0_2(name, version, &sources, entry_module, entrypoint)?
            );
            Ok(0)
        }
        [_, command, path] if command == "validate-project-manifest-0.2" => {
            let manifest = read_json(Path::new(path))?;
            validate_project_manifest_0_2(&manifest)?;
            println!("{manifest}");
            Ok(0)
        }
        [_, command, manifest, sources] if command == "build-project-build-0.2" => {
            let manifest = read_json(Path::new(manifest))?;
            let sources = read_json_path_or_inline(sources)?;
            let sources = sources
                .as_object()
                .ok_or("sources must be an object")?
                .iter()
                .map(|(path, source)| {
                    source
                        .as_str()
                        .map(|source| (path.clone(), source.to_owned()))
                        .ok_or_else(|| format!("source {path} must be a string"))
                })
                .collect::<Result<BTreeMap<_, _>>>()?;
            println!("{}", build_project_build_0_2(&manifest, &sources)?);
            Ok(0)
        }
        [_, command, build, values] if command == "execute-project-build-0.2" => {
            let build = read_json(Path::new(build))?;
            let values = read_json_path_or_inline(values)?;
            println!(
                "{}",
                execute_project_build_values_0_2(
                    &build,
                    values.as_array().ok_or("values must be an array")?
                )?
            );
            Ok(0)
        }
        [_, command, path, flag, store] if command == "test" && flag == "--store" => {
            test_locked_ailig_project(path, store)
        }
        [_, command, path] if command == "test" => test_ailig_project(path),
        [_, command, path] if command == "fmt" => format_ailig_path(path, false),
        [_, command, flag, path] if command == "fmt" && flag == "--check" => {
            format_ailig_path(path, true)
        }
        [_, command, path, flag, store] if command == "build" && flag == "--store" => {
            build_locked_ailig_project(path, store)
        }
        [_, command, path] if command == "build" => build_ailig_project(path),
        [_, command, path] if command == "clean" => clean_ailig_project(path),
        [_, command, path, store] if command == "install" => install_ailig_build(path, store),
        [_, command, path, store] if command == "lock" => lock_ailig_project(path, store),
        [_, command, store] if command == "installed" => list_installed_builds(store),
        [_, command, store, name, alias, build_sha256] if command == "pin" => {
            pin_installed_build(store, name, alias, build_sha256)
        }
        [_, command, store, name] if command == "aliases" => {
            list_build_aliases(store, name)
        }
        [_, command, store, name, alias] if command == "unpin" => {
            unpin_installed_build(store, name, alias)
        }
        [_, command, store, name, build_sha256] if command == "uninstall" => {
            uninstall_ailig_build(store, name, build_sha256)
        }
        [_, command, store, name, alias, values] if command == "exec-alias" => {
            let (_, path) = resolve_build_alias(Path::new(store), name, alias)?;
            execute_ailig_build(path.to_string_lossy().as_ref(), values, false)
        }
        [_, command, store, name, build_sha256, values] if command == "exec-installed" => {
            reject_store_redirects(Path::new(store), name, build_sha256)?;
            let path = installed_build_path(Path::new(store), name, build_sha256)?;
            execute_ailig_build(path.to_string_lossy().as_ref(), values, false)
        }
        [_, command, path, values] if command == "exec" => {
            execute_ailig_build(path, values, false)
        }
        [_, command, path, values] if command == "execute-project-build-0.1" => {
            execute_ailig_build(path, values, true)
        }
        [_, command, path, values, flag, store] if command == "run" && flag == "--store" => {
            run_locked_ailig_project(path, values, store)
        }
        [_, command, path, values] if command == "run" => {
            eval_g_function_path(path, "main", values)
        }
        [_, command, path] if command == "compile-g-dual" => {
            let source = fs::read_to_string(path).map_err(|error| format!("{path}: {error}"))?;
            println!(
                "{}",
                compile_g_dual_bundle(&source, path).map_err(|error| error.to_string())?
            );
            Ok(0)
        }
        [_, command, path] if command == "emit-function-module-0.2" => {
            let module = decode_semantic_function_module(&read_json(Path::new(path))?)?;
            let (interface, bodies) = encode_function_module_0_2(&module)?;
            println!("{}", json!({"interface": interface, "bodies": bodies}));
            Ok(0)
        }
        [_, command, path] if command == "link-function-module-0.2" => {
            let module = decode_semantic_function_module(&read_json(Path::new(path))?)?;
            let (interface, bodies) = encode_function_module_0_2(&module)?;
            println!("{}", build_linked_module_0_2(&interface, &bodies, None)?);
            Ok(0)
        }
        [_, command, path] if command == "derive-linked-requirements-0.2" => {
            let module = decode_semantic_function_module(&read_json(Path::new(path))?)?;
            let (interface, bodies) = encode_function_module_0_2(&module)?;
            let linked = build_linked_module_0_2(&interface, &bodies, None)?;
            println!("{}", build_linked_execution_requirements_0_2(&linked)?);
            Ok(0)
        }
        [_, command, path, entrypoint, arguments]
            if command == "execute-linked-function-module-0.2" =>
        {
            let module = decode_semantic_function_module(&read_json(Path::new(path))?)?;
            let (interface, bodies) = encode_function_module_0_2(&module)?;
            let linked = build_linked_module_0_2(&interface, &bodies, None)?;
            let arguments = read_json(Path::new(arguments))?;
            println!(
                "{}",
                execute_linked_module_0_2(
                    &linked,
                    entrypoint,
                    arguments.as_array().ok_or("arguments must be an array")?
                )?
            );
            Ok(0)
        }
        [_, command, path, entrypoint, arguments, limits]
            if command == "execute-linked-outcome-0.2" =>
        {
            let module = decode_semantic_function_module(&read_json(Path::new(path))?)?;
            let (interface, bodies) = encode_function_module_0_2(&module)?;
            let linked = build_linked_module_0_2(&interface, &bodies, None)?;
            let arguments = read_json(Path::new(arguments))?;
            println!(
                "{}",
                execute_linked_module_outcome_0_2(
                    &linked,
                    entrypoint,
                    arguments.as_array().ok_or("arguments must be an array")?,
                    &read_json(Path::new(limits))?
                )?
            );
            Ok(0)
        }
        [_, command, path] if command == "evaluate-cir-promotion" => {
            println!("{}", build_cir_promotion_evaluation(&read_json(Path::new(path))?)?);
            Ok(0)
        }
        [_, command, body, arguments] if command == "execute-structured-0.3" => {
            let arguments = read_json(Path::new(arguments))?;
            println!(
                "{}",
                execute_structured_function_body_0_3(
                    &read_json(Path::new(body))?,
                    arguments.as_array().ok_or("arguments must be an array")?,
                )?
            );
            Ok(0)
        }
        [_, command, body, arguments, limits]
            if command == "execute-structured-bounded-0.3" =>
        {
            let arguments = read_json(Path::new(arguments))?;
            println!(
                "{}",
                execute_structured_function_body_bounded_0_3(
                    &read_json(Path::new(body))?,
                    arguments.as_array().ok_or("arguments must be an array")?,
                    &read_json(Path::new(limits))?,
                )?
            );
            Ok(0)
        }
        [_, command, body, arguments, limits]
            if command == "execute-structured-outcome-0.3" =>
        {
            let arguments = read_json(Path::new(arguments))?;
            println!(
                "{}",
                execute_structured_function_body_outcome_0_3(
                    &read_json(Path::new(body))?,
                    arguments.as_array().ok_or("arguments must be an array")?,
                    &read_json(Path::new(limits))?,
                )?
            );
            Ok(0)
        }
        [_, command, body] if command == "derive-structured-requirements-0.3" => {
            println!(
                "{}",
                build_structured_execution_requirements_0_3(
                    &read_json(Path::new(body))?
                )?
            );
            Ok(0)
        }
        [_, command, linked]
            if command == "derive-structured-linked-requirements-0.3" =>
        {
            println!(
                "{}",
                build_structured_linked_execution_requirements_0_3(
                    &read_json(Path::new(linked))?
                )?
            );
            Ok(0)
        }
        [_, command, linked, entrypoint, arguments, limits]
            if command == "execute-structured-linked-bounded-0.3" =>
        {
            let arguments = read_json(Path::new(arguments))?;
            println!(
                "{}",
                execute_structured_linked_module_bounded_0_3(
                    &read_json(Path::new(linked))?,
                    entrypoint,
                    arguments.as_array().ok_or("arguments must be an array")?,
                    &read_json(Path::new(limits))?,
                )?
            );
            Ok(0)
        }
        [_, command, linked, entrypoint, arguments, limits]
            if command == "execute-structured-linked-outcome-0.3" =>
        {
            println!("{}",execute_structured_linked_module_outcome_0_3(&read_json(Path::new(linked))?,&json!(entrypoint),&read_json(Path::new(arguments))?,&read_json(Path::new(limits))?)?);
            Ok(0)
        }
        [_, command, memory] if command == "validate-memory-model-0.3" => {
            let memory = read_json(Path::new(memory))?;
            validate_memory_model_0_3(&memory)?;
            println!("{memory}");
            Ok(0)
        }
        [_, command, plan] if command == "validate-memory-access-plan-0.3" => {
            let plan = read_json(Path::new(plan))?;
            validate_memory_access_plan_0_3(&plan)?;
            println!("{plan}");
            Ok(0)
        }
        [_, command, binding] if command == "validate-structured-memory-binding-0.3" => {
            let binding = read_json(Path::new(binding))?;
            validate_structured_memory_binding_0_3(&binding)?;
            println!("{binding}");
            Ok(0)
        }
        [_, command, program] if command == "execute-memory-program-0.3" => {
            println!(
                "{}",
                execute_memory_program_0_3(&read_json(Path::new(program))?)?
            );
            Ok(0)
        }
        [_, command, program] if command == "execute-memory-stateful-program-0.4" => {
            println!("{}",execute_memory_stateful_program_0_4(&read_json(Path::new(program))?)?);Ok(0)
        }
        [_, command, program] if command == "execute-memory-value-program-0.3" => {
            println!(
                "{}",
                execute_memory_value_program_0_3(&read_json(Path::new(program))?)?
            );
            Ok(0)
        }
        [_, command, plan] if command == "execute-structured-memory-plan-0.3" => {
            println!(
                "{}",
                execute_structured_memory_plan_0_3(&read_json(Path::new(plan))?)?
            );
            Ok(0)
        }
        [_, command, path] if command == "compile-g-batch" => {
            compile_g_batch(Path::new(path))?;
            Ok(0)
        }
        [_, command, path] if command == "compile-g-map-batch" => {
            compile_g_map_batch(Path::new(path))?;
            Ok(0)
        }
        [_, command, path] if command == "source-map-binding-batch" => {
            source_map_binding_batch(Path::new(path))?;
            Ok(0)
        }
        [_, command, path, entrypoint] if command == "execute" => {
            let value = read_json(Path::new(path))?;
            println!("{}", execute_module(&value, Some(entrypoint))?);
            Ok(0)
        }
        [_, command, root, identity] if command == "store-load" => {
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            let bundle = store.load(identity).map_err(|error| error.to_string())?;
            println!("{}", bundle.as_value());
            Ok(0)
        }
        [_, command, root, artifact] if command == "structured-store-publish-0.3" => {
            let store=StructuredPackageStore03::new(root).map_err(|error|error.to_string())?;let artifact=read_json(Path::new(artifact))?;println!("{}",json!({"artifact_sha256":store.publish(&artifact).map_err(|error|error.to_string())?}));Ok(0)
        }
        [_, command, root, lock] if command == "structured-store-resolve-0.3" => {
            let store=StructuredPackageStore03::new(root).map_err(|error|error.to_string())?;let lock=read_json(Path::new(lock))?;println!("{}",json!(resolve_structured_package_lock_0_3(&lock,&store)?));Ok(0)
        }
        [_, command, root, source] if command == "store-compile-publish" => {
            let text = fs::read_to_string(source)
                .map_err(|error| format!("{source}: {error}"))?;
            let bundle = compile_g_bundle(&text, source).map_err(|error| error.to_string())?;
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            eprintln!("AILIG_STORE_PUBLISH_READY");
            let identity = store.publish(&bundle).map_err(|error| error.to_string())?;
            println!("{}", json!({"bundle_sha256": identity}));
            Ok(0)
        }
        [_, command, root_manifest, requirements, releases] if command == "solve-structured-package-lock-0.4" => {
            let requirements=read_json_path_or_inline(requirements)?;let releases=read_json_path_or_inline(releases)?;println!("{}",solve_structured_package_lock_0_4(root_manifest,&requirements,&releases)?);Ok(0)
        }
        [_, command, lock, releases] if command == "flatten-structured-package-lock-0.4" => {
            let lock=read_json(Path::new(lock))?;let releases=read_json_path_or_inline(releases)?;println!("{}",flatten_structured_package_lock_0_4(&lock,&releases)?);Ok(0)
        }
        [_, command, policy_id, keys, threshold] if command == "build-structured-release-trust-policy-0.4" => {
            let keys=read_json_path_or_inline(keys)?;let threshold=threshold.parse::<u64>().map_err(|_|"invalid trust threshold")?;println!("{}",build_structured_release_trust_policy_0_4(policy_id,&keys,threshold)?);Ok(0)
        }
        [_, command, release, signatures] if command == "build-structured-release-attestation-0.4" => {
            let release=read_json_path_or_inline(release)?;let signatures=read_json_path_or_inline(signatures)?;println!("{}",build_structured_release_attestation_0_4(&release,&signatures)?);Ok(0)
        }
        [_, command, attestation, policy] if command == "evaluate-structured-release-trust-0.4" => {
            let attestation=read_json_path_or_inline(attestation)?;let policy=read_json_path_or_inline(policy)?;println!("{}",evaluate_structured_release_trust_0_4(&attestation,&policy)?);Ok(0)
        }
        [_, command, attestations, policy] if command == "build-trusted-structured-release-registry-0.4" => {
            let attestations=read_json_path_or_inline(attestations)?;let policy=read_json_path_or_inline(policy)?;println!("{}",build_trusted_structured_release_registry_0_4(&attestations,&policy)?);Ok(0)
        }
        [_, command, previous, next, revoked, signatures] if command == "build-structured-release-trust-transition-0.4" => {
            let previous=read_json_path_or_inline(previous)?;let next=read_json_path_or_inline(next)?;let revoked=read_json_path_or_inline(revoked)?;let signatures=read_json_path_or_inline(signatures)?;println!("{}",build_structured_release_trust_transition_0_4(&previous,&next,&revoked,&signatures)?);Ok(0)
        }
        [_, command, root, registry, policy] if command == "trusted-release-registry-publish-0.4" => {
            let registry=read_json_path_or_inline(registry)?;let policy=read_json_path_or_inline(policy)?;let store=TrustedReleaseRegistryStore04::new(root)?;println!("{}",json!({"registry_sha256":store.publish(&registry,&policy)?}));Ok(0)
        }
        [_, command, root, policy] if command == "trusted-release-registry-current-0.4" => {
            let policy=read_json_path_or_inline(policy)?;println!("{}",TrustedReleaseRegistryStore04::new(root)?.current(&policy)?);Ok(0)
        }
        [_, command, root, identity, policy] if command == "trusted-release-registry-rollback-0.4" => {
            let policy=read_json_path_or_inline(policy)?;println!("{}",TrustedReleaseRegistryStore04::new(root)?.rollback(identity,&policy)?);Ok(0)
        }
        [_, command, manifest, source, requirements, releases, root] if command == "build-resolved-structured-project-0.4" => {
            let manifest=read_json(Path::new(manifest))?;let source=fs::read_to_string(source).map_err(|error|format!("{source}: {error}"))?;let requirements=read_json_path_or_inline(requirements)?;let releases=read_json_path_or_inline(releases)?;let store=StructuredPackageStore03::new(root).map_err(|error|error.to_string())?;println!("{}",build_resolved_structured_project_0_4(&manifest,&source,&requirements,&releases,&store)?);Ok(0)
        }
        [_, command, manifest, source, requirements, registry, policy, root] if command == "build-trusted-resolved-structured-project-0.4" => {
            let manifest=read_json(Path::new(manifest))?;let source=fs::read_to_string(source).map_err(|error|format!("{source}: {error}"))?;let requirements=read_json_path_or_inline(requirements)?;let registry=read_json_path_or_inline(registry)?;let policy=read_json_path_or_inline(policy)?;let store=StructuredPackageStore03::new(root).map_err(|error|error.to_string())?;println!("{}",build_trusted_resolved_structured_project_0_4(&manifest,&source,&requirements,&registry,&policy,&store)?);Ok(0)
        }
        [_, command, build, manifest] if command == "test-resolved-structured-project-0.4" => {
            let build=read_json(Path::new(build))?;let manifest=read_json(Path::new(manifest))?;println!("{}",run_resolved_structured_project_tests_0_4(&build,&manifest)?);Ok(0)
        }
        [_, command, source, lock, root] if command == "link-structured-packages-0.3" => {
            let source=fs::read_to_string(source).map_err(|error|format!("{source}: {error}"))?;let lock=read_json(Path::new(lock))?;let store=StructuredPackageStore03::new(root).map_err(|error|error.to_string())?;let resolved=resolve_structured_package_lock_0_3(&lock,&store)?;println!("{}",link_g_structured_packages_0_3(&source,&lock,&resolved)?);Ok(0)
        }
        [_, command, schedule, entrypoint, arguments, limits] if command == "execute-structured-memory-schedule-0.4" => {
            let schedule=read_json(Path::new(schedule))?;let arguments=read_json_path_or_inline(arguments)?;let limits=read_json_path_or_inline(limits)?;println!("{}",execute_structured_memory_schedule_0_4(&schedule,entrypoint,&arguments,&limits)?);Ok(0)
        }
        [_, command, plan] if command == "execute-structured-memory-unified-0.4" => {
            let plan=read_json(Path::new(plan))?;println!("{}",execute_structured_memory_unified_plan_0_4(&plan)?);Ok(0)
        }
        [_, command, plan] if command == "execute-structured-memory-ssa-0.4" => {
            let plan=read_json(Path::new(plan))?;println!("{}",execute_structured_memory_ssa_plan_0_4(&plan)?);Ok(0)
        }
        [_, command, schedule] if command == "prove-structured-memory-joins-0.4" => {
            let schedule=read_json(Path::new(schedule))?;println!("{}",prove_structured_memory_joins_0_4(&schedule)?);Ok(0)
        }
        [_, command, plan] if command == "prove-structured-memory-loop-invariant-0.4" => {
            let plan=read_json(Path::new(plan))?;println!("{}",prove_structured_memory_loop_invariant_0_4(&plan)?);Ok(0)
        }
        [_, command, plan] if command == "execute-structured-counted-loop-0.4" => {
            let plan=read_json(Path::new(plan))?;println!("{}",execute_structured_counted_loop_plan_0_4(&plan)?);Ok(0)
        }
        [_, command, plan] if command == "execute-structured-conditional-loop-0.4" => {
            let plan=read_json(Path::new(plan))?;println!("{}",execute_structured_conditional_loop_plan_0_4(&plan)?);Ok(0)
        }
        [_, command, plan] if command == "execute-structured-memory-conditional-loop-0.4" => {
            let plan=read_json(Path::new(plan))?;println!("{}",execute_structured_memory_conditional_loop_plan_0_4(&plan)?);Ok(0)
        }
        [_, command, root] if command == "store-recover" => {
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            let report = store.recover().map_err(|error| error.to_string())?;
            println!(
                "{}",
                json!({
                    "generations_preserved": report.generations_preserved,
                    "temporary_files_removed": report.temporary_files_removed,
                    "orphan_objects_removed": report.orphan_objects_removed,
                })
            );
            Ok(0)
        }
        [_, command, source, lock, root] if command == "link-structured-packages-outcome-0.3" => {
            let source=fs::read_to_string(source).map_err(|error|format!("{source}: {error}"))?;let lock=read_json(Path::new(lock))?;let store=StructuredPackageStore03::new(root).map_err(|error|error.to_string())?;let resolved=resolve_structured_package_lock_0_3(&lock,&store)?;println!("{}",link_g_structured_packages_outcome_0_3(&json!(source),&lock,&json!(resolved))?);Ok(0)
        }
        [_, command, root] if command == "store-audit" => {
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            let plan = store.audit().map_err(|error| error.to_string())?;
            println!("{}", plan.as_value());
            Ok(0)
        }
        [_, command, root] if command == "store-account" => {
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            let usage = store.account().map_err(|error| error.to_string())?;
            println!("{}", usage.as_value());
            Ok(0)
        }
        [_, command, root, generations, objects, bytes] if command == "store-evaluate-quota" => {
            let parse = |value: &str| value.parse::<u64>().map_err(|error| error.to_string());
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            let evaluation = store
                .evaluate_quota(parse(generations)?, parse(objects)?, parse(bytes)?)
                .map_err(|error| error.to_string())?;
            println!("{evaluation}");
            Ok(0)
        }
        [_, command, root, scope, generations, objects, bytes] if command == "store-evaluate-quota" => {
            let parse = |value: &str| value.parse::<u64>().map_err(|error| error.to_string());
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            let evaluation = store.evaluate_quota_scope(scope, parse(generations)?, parse(objects)?, parse(bytes)?).map_err(|error| error.to_string())?;
            println!("{evaluation}");
            Ok(0)
        }
        [_, command, root, name, identity] if command == "store-bind-namespace" => {
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            store.bind_namespace(name, identity).map_err(|error| error.to_string())?;
            println!("{}", json!(store.namespaces().map_err(|error| error.to_string())?));
            Ok(0)
        }
        [_, command, root, policy_path] if command == "store-set-namespace-policy" => {
            let store = ContentStore::new(root).map_err(|error| error.to_string())?;
            let policy = read_json(Path::new(policy_path))?;
            store.set_namespace_policy(&policy).map_err(|error| error.to_string())?;
            println!("{}", json!(store.namespace_policies().map_err(|error| error.to_string())?));
            Ok(0)
        }
        [_, command, root, proof_path, now, audience, action] if command == "principal-accept" => {
            let proof = read_json(Path::new(proof_path))?;
            let now = now.parse::<u64>().map_err(|error| error.to_string())?;
            let acceptor = PrincipalAcceptor::new(root).map_err(|error| error.to_string())?;
            println!("{}", acceptor.accept(&proof, now, audience, action).map_err(|error| error.to_string())?);
            Ok(0)
        }
        [_, command, root, decision_path, now, ttl] if command == "authorization-record" => {
            let decision = read_json(Path::new(decision_path))?;
            let now = now.parse::<u64>().map_err(|error| error.to_string())?;
            let ttl = ttl.parse::<u64>().map_err(|error| error.to_string())?;
            let journal = AuthorizationJournal::new(root)?;
            println!("{}", journal.record(&decision, now, ttl)?);
            Ok(0)
        }
        [_, command, root, consumption_path] if command == "namespace-read" => {
            let consumption = read_json(Path::new(consumption_path))?;
            println!("{}", read_namespace(root, &consumption)?);
            Ok(0)
        }
        [_, command, store_root, authorization_root, context_path, consumption_path]
            if command == "namespace-read-outcome" =>
        {
            let context = read_json(Path::new(context_path))?;
            let consumption = read_json(Path::new(consumption_path))?;
            let resolver = RootResolver::new(BTreeMap::from([
                ("store.main".into(), PathBuf::from(store_root)),
                ("auth.main".into(), PathBuf::from(authorization_root)),
            ]))?;
            println!("{}", read_namespace_outcome(&context, &resolver, &consumption)?);
            Ok(0)
        }
        [_, command, policy_path, outcome_path] if command == "retry-plan" => {
            println!("{}", plan_retry(&read_json(Path::new(policy_path))?, &read_json(Path::new(outcome_path))?)?);
            Ok(0)
        }
        [_, command, principal, operation, target, request_path]
            if command == "derive-idempotency-key" =>
        {
            println!("{}", derive_idempotency_key(principal, operation, target, &read_json(Path::new(request_path))?)?);
            Ok(0)
        }
        [_, command, root, key_path, now] if command == "idempotency-reserve" => {
            let (receipt,created)=IdempotencyJournal::new(root)?.reserve(&read_json(Path::new(key_path))?,now.parse::<u64>().map_err(|e|e.to_string())?)?;
            println!("{}",json!({"created":created,"receipt":receipt}));Ok(0)
        }
        [_, command, reservation_path, current_generation, request_path]
            if command == "plan-namespace-bind" =>
        {
            let current_generation = match current_generation.as_str() {
                "null" => None,
                value => Some(value),
            };
            println!(
                "{}",
                plan_namespace_bind(
                    &read_json(Path::new(reservation_path))?,
                    current_generation,
                    &read_json(Path::new(request_path))?,
                )?
            );
            Ok(0)
        }
        [_,command,plan_path,state_path,evidence_path,issued_at,ttl] if command=="prepare-commit-intent"=>{
            println!("{}",prepare_commit_intent(&read_json(Path::new(plan_path))?,&read_json(Path::new(state_path))?,&read_json(Path::new(evidence_path))?,issued_at.parse::<u64>().map_err(|e|e.to_string())?,ttl.parse::<u64>().map_err(|e|e.to_string())?)?);Ok(0)
        }
        [_,command,intent_path,observed_generation,completed_at] if command=="resolve-commit-intent"=>{
            let observed=if observed_generation=="null"{None}else{Some(observed_generation.as_str())};println!("{}",resolve_commit_intent(&read_json(Path::new(intent_path))?,observed,completed_at.parse::<u64>().map_err(|e|e.to_string())?)?);Ok(0)
        }
        [_,command,intent_path,requested_action,observed_at] if command=="plan-pending-action"=>{
            println!("{}",plan_pending_action(&read_json(Path::new(intent_path))?,requested_action,observed_at.parse::<u64>().map_err(|e|e.to_string())?)?);Ok(0)
        }
        [_,command,root,observed_at,status_filter] if command=="inspect-pending"=>{
            println!("{}",MutationCommitJournal::new(root)?.inspect_pending(observed_at.parse::<u64>().map_err(|e|e.to_string())?,status_filter)?);Ok(0)
        }
        [_,command,plan,planned,approved,read_effect,evidence,ready,intent,outcome] if command=="build-simulated-mutation-transcript"=>{
            let values=[plan,planned,approved,read_effect,evidence,ready,intent,outcome].map(|path|read_json(Path::new(path))).into_iter().collect::<Result<Vec<_>>>()?;
            println!("{}",build_simulated_mutation_transcript(SimulatedMutationArtifacts{plan:&values[0],planned:&values[1],approved:&values[2],read_effect:&values[3],evidence:&values[4],ready:&values[5],intent:&values[6],outcome:&values[7]})?);Ok(0)
        }
        [_,command,root,plan,read_effect,evidence,recorded_at] if command=="persist-simulated-mutation-transcript"=>{
            println!("{}",persist_simulated_mutation_transcript_from_journals(root,&read_json(Path::new(plan))?,&read_json(Path::new(read_effect))?,&read_json(Path::new(evidence))?,recorded_at.parse::<u64>().map_err(|e|e.to_string())?)?);Ok(0)
        }
        [_,command,root,plan_sha256] if command=="recover-transcript-receipts"=>{
            let plan=if plan_sha256=="all"{None}else{Some(plan_sha256.as_str())};println!("{}",json!(MutationTranscriptReceiptJournal::new(root)?.recover(plan)?));Ok(0)
        }
        [_,command,root,plan_sha256] if command=="inspect-mutation-recovery"=>{
            println!("{}",inspect_mutation_recovery(root,plan_sha256)?);Ok(0)
        }
        [_,command,root] if command=="inspect-mutation-recovery-inventory"=>{
            println!("{}",inspect_mutation_recovery_inventory(root)?);Ok(0)
        }
        [_,command,root] if command=="scan-mutation-recovery"=>{
            println!("{}",scan_mutation_recovery(root)?);Ok(0)
        }
        [_,command,root,max_attempts] if command=="scan-mutation-recovery-with-retry"=>{
            println!("{}",scan_mutation_recovery_with_retry(root,max_attempts.parse::<u64>().map_err(|e|e.to_string())?)?);Ok(0)
        }
        [_,command,root,max_attempts] if command=="persist-mutation-recovery-scan-session"=>{
            println!("{}",persist_mutation_recovery_scan_session(root,max_attempts.parse::<u64>().map_err(|e|e.to_string())?)?);Ok(0)
        }
        [_,command,root] if command=="recover-mutation-recovery-scan-sessions"=>{
            println!("{}",json!(MutationRecoveryScanJournal::new(root)?.recover()?));Ok(0)
        }
        [_,command,root,context,epoch] if command=="select-mutation-recovery-scan-sessions"=>{
            println!("{}",MutationRecoveryScanJournal::new(root)?.select(context,epoch)?);Ok(0)
        }
        [_,command,selection] if command=="decide-mutation-recovery"=>{
            println!("{}",decide_mutation_recovery(&read_json(Path::new(selection))?)?);Ok(0)
        }
        [_,command,decision] if command=="plan-mutation-recovery-simulation"=>{
            println!("{}",plan_mutation_recovery_simulation(&read_json(Path::new(decision))?)?);Ok(0)
        }
        [_,command,root,decision] if command=="persist-mutation-recovery-simulation-plan"=>{
            println!("{}",persist_mutation_recovery_simulation_plan(root,&read_json(Path::new(decision))?)?);Ok(0)
        }
        [_,command,root,decision] if command=="persist-mutation-recovery-simulation-receipt"=>{
            println!("{}",persist_mutation_recovery_simulation_with_receipt(root,&read_json(Path::new(decision))?)?);Ok(0)
        }
        [_,command,root] if command=="recover-mutation-recovery-simulation-receipts"=>{
            println!("{}",json!(MutationRecoverySimulationReceiptJournal::new(root)?.recover()?));Ok(0)
        }
        [_,command,root,plan_sha256] if command=="audit-mutation-recovery-simulation-receipts"=>{
            let receipts=MutationRecoverySimulationReceiptJournal::new(root)?.recover()?;println!("{}",audit_mutation_recovery_simulation_receipts(plan_sha256,&receipts)?);Ok(0)
        }
        [_,command,root,plan_sha256] if command=="persist-mutation-recovery-simulation-audit"=>{
            println!("{}",persist_mutation_recovery_simulation_audit(root,plan_sha256)?);Ok(0)
        }
        [_,command,root] if command=="recover-mutation-recovery-simulation-audits"=>{
            println!("{}",json!(MutationRecoverySimulationAuditJournal::new(root)?.recover()?));Ok(0)
        }
        [_,command,policy,attestation] if command=="evaluate-mutation-recovery-audit-trust"=>{
            println!("{}",evaluate_mutation_recovery_audit_trust(&read_json(Path::new(policy))?,&read_json(Path::new(attestation))?)?);Ok(0)
        }
        [_,command,policy,expected,attestation] if command=="load-evaluate-mutation-recovery-audit-trust"=>{
            println!("{}",MutationRecoveryAuditTrustSession::load(policy,expected)?.evaluate(&read_json(Path::new(attestation))?)?);Ok(0)
        }
        [_,command,policy,expected,attestation] if command=="load-evaluate-bound-mutation-recovery-audit-trust"=>{
            println!("{}",MutationRecoveryAuditTrustSession::load(policy,expected)?.evaluate_bound(&read_json(Path::new(attestation))?)?);Ok(0)
        }
        [_,command,policy,expected,attestation,journal_root] if command=="record-bound-mutation-recovery-audit-trust"=>{
            let evaluation=MutationRecoveryAuditTrustSession::load(policy,expected)?.evaluate_bound(&read_json(Path::new(attestation))?)?;let created=MutationRecoveryAuditTrustEvaluationJournal::new(journal_root)?.record(&evaluation)?;println!("{}",json!({"created":created,"evaluation":evaluation}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-bound-mutation-recovery-audit-trust"=>{
            println!("{}",json!(MutationRecoveryAuditTrustEvaluationJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,journal_root,policy,status] if command=="inventory-bound-mutation-recovery-audit-trust"=>{
            println!("{}",MutationRecoveryAuditTrustEvaluationJournal::new(journal_root)?.inventory(if policy=="all"{None}else{Some(policy)},if status=="all"{None}else{Some(status)})?);Ok(0)
        }
        [_,command,journal_root] if command=="checkpoint-bound-mutation-recovery-audit-trust"=>{
            println!("{}",checkpoint_mutation_recovery_audit_trust_evaluations(journal_root)?);Ok(0)
        }
        [_,command,journal_root] if command=="persist-bound-mutation-recovery-audit-trust-checkpoint"=>{
            let checkpoint=checkpoint_mutation_recovery_audit_trust_evaluations(journal_root)?;let created=MutationRecoveryAuditTrustEvaluationCheckpointJournal::new(journal_root)?.record(&checkpoint)?;println!("{}",json!({"created":created,"checkpoint":checkpoint}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-bound-mutation-recovery-audit-trust-checkpoints"=>{
            println!("{}",json!(MutationRecoveryAuditTrustEvaluationCheckpointJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,previous,current] if command=="transition-bound-mutation-recovery-audit-trust-checkpoints"=>{
            println!("{}",build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(&read_json(Path::new(previous))?,&read_json(Path::new(current))?)?);Ok(0)
        }
        [_,command,previous,current,journal_root] if command=="record-bound-mutation-recovery-audit-trust-transition"=>{
            let transition=build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(&read_json(Path::new(previous))?,&read_json(Path::new(current))?)?;let created=MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal::new(journal_root)?.record(&transition)?;println!("{}",json!({"created":created,"transition":transition}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-bound-mutation-recovery-audit-trust-transitions"=>{
            println!("{}",json!(MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,journal_root,genesis,target] if command=="derive-bound-mutation-recovery-audit-trust-chain"=>{
            println!("{}",derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(journal_root,genesis,target)?);Ok(0)
        }
        [_,command,chain] if command=="receipt-bound-mutation-recovery-audit-trust-chain"=>{
            println!("{}",build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(&read_json(Path::new(chain))?)?);Ok(0)
        }
        [_,command,chain,journal_root] if command=="record-bound-mutation-recovery-audit-trust-chain-receipt"=>{
            let receipt=build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(&read_json(Path::new(chain))?)?;let created=MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal::new(journal_root)?.record(&receipt)?;println!("{}",json!({"created":created,"receipt":receipt}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-bound-mutation-recovery-audit-trust-chain-receipts"=>{
            println!("{}",json!(MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,journal_root,genesis,target] if command=="inventory-bound-mutation-recovery-audit-trust-chain-receipts"=>{
            println!("{}",MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal::new(journal_root)?.inventory(if genesis=="all"{None}else{Some(genesis)},if target=="all"{None}else{Some(target)})?);Ok(0)
        }
        [_,command,journal_root,receipt_sha256] if command=="select-bound-mutation-recovery-audit-trust-chain-receipt"=>{
            println!("{}",MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal::new(journal_root)?.select(receipt_sha256)?);Ok(0)
        }
        [_,command,selection,chain] if command=="verify-bound-mutation-recovery-audit-trust-chain-selection"=>{
            println!("{}",verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection(&read_json(Path::new(selection))?,&read_json(Path::new(chain))?)?);Ok(0)
        }
        [_,command,selection,chain,journal_root] if command=="record-bound-mutation-recovery-audit-trust-chain-verification"=>{
            let verification=verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection(&read_json(Path::new(selection))?,&read_json(Path::new(chain))?)?;let created=MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal::new(journal_root)?.record(&verification)?;println!("{}",json!({"created":created,"verification":verification}));Ok(0)
        }
        [_,command,verification,journal_root] if command=="record-bound-mutation-recovery-audit-trust-chain-verification-artifact"=>{
            let verification=read_json(Path::new(verification))?;let created=MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal::new(journal_root)?.record(&verification)?;println!("{}",json!({"created":created,"verification":verification}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-bound-mutation-recovery-audit-trust-chain-verifications"=>{
            println!("{}",json!(MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,journal_root,chain,receipt] if command=="inventory-bound-mutation-recovery-audit-trust-chain-verifications"=>{
            println!("{}",MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal::new(journal_root)?.inventory(if chain=="all"{None}else{Some(chain)},if receipt=="all"{None}else{Some(receipt)})?);Ok(0)
        }
        [_,command,journal_root,verification_sha256] if command=="select-bound-mutation-recovery-audit-trust-chain-verification"=>{
            println!("{}",MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal::new(journal_root)?.select(verification_sha256)?);Ok(0)
        }
        [_,command,selection] if command=="request-bound-mutation-recovery-audit-trust-chain-verification-audit"=>{
            println!("{}",build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(&read_json(Path::new(selection))?)?);Ok(0)
        }
        [_,command,request] if command=="audit-bound-mutation-recovery-audit-trust-chain-verification"=>{
            println!("{}",audit_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification(&read_json(Path::new(request))?)?);Ok(0)
        }
        [_,command,request,journal_root] if command=="record-bound-mutation-recovery-audit-trust-chain-verification-request"=>{
            let request=read_json(Path::new(request))?;let created=MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal::new(journal_root)?.record(&request)?;println!("{}",json!({"created":created,"request":request}));Ok(0)
        }
        [_,command,result,journal_root] if command=="record-bound-mutation-recovery-audit-trust-chain-verification-result"=>{
            let result=read_json(Path::new(result))?;let created=MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal::new(journal_root)?.record(&result)?;println!("{}",json!({"created":created,"result":result}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-bound-mutation-recovery-audit-trust-chain-verification-requests"=>{
            println!("{}",json!(MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,journal_root] if command=="recover-bound-mutation-recovery-audit-trust-chain-verification-results"=>{
            println!("{}",json!(MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,journal_root] if command=="inventory-bound-mutation-recovery-audit-trust-chain-verification-audits"=>{
            println!("{}",MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal::new(journal_root)?.inventory()?);Ok(0)
        }
        [_,command,journal_root,request_sha256] if command=="select-bound-mutation-recovery-audit-trust-chain-verification-audit"=>{
            println!("{}",MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal::new(journal_root)?.select(request_sha256)?);Ok(0)
        }
        [_,command,wall,cpu,memory,read,write,output,processes] if command=="build-resource-budget"=>{
            let values=[wall,cpu,memory,read,write,output,processes].map(|value|value.parse::<u64>().map_err(|_|"invalid resource budget integer".to_string())).into_iter().collect::<Result<Vec<_>>>()?;println!("{}",build_resource_budget(values[0],values[1],values[2],values[3],values[4],values[5],values[6])?);Ok(0)
        }
        [_,command,profile,type_node] if command=="build-language-type-descriptor"=>{
            println!("{}",build_language_type_descriptor(profile,&read_json(Path::new(type_node))?)?);Ok(0)
        }
        [_,command,module,profile,types,functions] if command=="build-typed-module-interface"=>{
            let types=read_json(Path::new(types))?;let functions=read_json(Path::new(functions))?;
            println!("{}",build_typed_module_interface(module,profile,types.as_array().ok_or("types must be an array")?,functions.as_array().ok_or("functions must be an array")?)?);Ok(0)
        }
        [_,command,interface,function,parameters,operations] if command=="build-typed-function-body"=>{
            let parameters=read_json(Path::new(parameters))?;let operations=read_json(Path::new(operations))?;
            println!("{}",build_typed_function_body(&read_json(Path::new(interface))?,function,parameters.as_array().ok_or("parameters must be an array")?,operations.as_array().ok_or("operations must be an array")?)?);Ok(0)
        }
        [_,command,body,arguments] if command=="execute-typed-function-body"=>{
            let arguments=read_json(Path::new(arguments))?;
            println!("{}",execute_typed_function_body(&read_json(Path::new(body))?,arguments.as_array().ok_or("arguments must be an array")?)?);Ok(0)
        }
        [_,command,operation,arguments,budget,idempotency,dependencies] if command=="build-async-task"=>{
            println!("{}",build_async_task(operation,&read_json(Path::new(arguments))?,&read_json(Path::new(budget))?,idempotency,&read_json(Path::new(dependencies))?)?);Ok(0)
        }
        [_,command,executor,epoch,wall,cpu,memory,read,write,output,processes,queue_capacity,queue_depth,recovery_reserved,hard] if command=="build-executor-capacity"=>{
            let values=[wall,cpu,memory,read,write,output,processes,queue_capacity,queue_depth,recovery_reserved].map(|value|value.parse::<u64>().map_err(|_|"invalid executor capacity integer".to_string())).into_iter().collect::<Result<Vec<_>>>()?;
            let supports=match hard.as_str(){"true"=>true,"false"=>false,_=>return Err("invalid executor capacity boolean".into())};
            println!("{}",build_executor_capacity(executor,epoch,values[0],values[1],values[2],values[3],values[4],values[5],values[6],values[7],values[8],values[9],supports)?);Ok(0)
        }
        [_,command,task,budget,capacity] if command=="decide-task-admission"=>{
            println!("{}",decide_task_admission(&read_json(Path::new(task))?,&read_json(Path::new(budget))?,&read_json(Path::new(capacity))?)?);Ok(0)
        }
        [_,command,task,budget,capacity,schedule,elapsed] if command=="decide-scheduled-task-admission"=>{
            let elapsed=elapsed.parse::<u64>().map_err(|_|"invalid observed elapsed time".to_string())?;
            println!("{}",decide_scheduled_task_admission(&read_json(Path::new(task))?,&read_json(Path::new(budget))?,&read_json(Path::new(capacity))?,&read_json(Path::new(schedule))?,elapsed)?);Ok(0)
        }
        [_,command,epoch,eligible,deadline,priority,criticality,cancellation,grace] if command=="build-task-schedule"=>{
            let eligible=eligible.parse::<u64>().map_err(|_|"invalid task schedule integer".to_string())?;let deadline=deadline.parse::<u64>().map_err(|_|"invalid task schedule integer".to_string())?;let grace=grace.parse::<u64>().map_err(|_|"invalid task schedule integer".to_string())?;
            println!("{}",build_task_schedule(epoch,eligible,deadline,priority,criticality,cancellation,grace)?);Ok(0)
        }
        [_,command,task,admission,schedule,queue_id,elapsed] if command=="build-task-queue-entry"=>{
            let elapsed=elapsed.parse::<u64>().map_err(|_|"invalid queued elapsed time".to_string())?;
            println!("{}",build_task_queue_entry(&read_json(Path::new(task))?,&read_json(Path::new(admission))?,&read_json(Path::new(schedule))?,queue_id,elapsed)?);Ok(0)
        }
        [_,command,entry,journal_root] if command=="record-task-queue-entry"=>{
            let entry=read_json(Path::new(entry))?;let created=TaskQueueJournal::new(journal_root)?.record(&entry)?;println!("{}",json!({"created":created,"entry":entry}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-task-queue-entries"=>{
            println!("{}",json!(TaskQueueJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,entries,schedules] if command=="build-task-queue-inventory"=>{
            let entries=read_json(Path::new(entries))?;let schedules=read_json(Path::new(schedules))?;
            println!("{}",build_task_queue_inventory(entries.as_array().ok_or("task queue entries must be an array")?,schedules.as_array().ok_or("task schedules must be an array")?)?);Ok(0)
        }
        [_,command,inventory,epoch,elapsed,maximum,current] if command=="select-task-queue-entry"=>{
            let elapsed=elapsed.parse::<u64>().map_err(|_|"invalid queue selection integer".to_string())?;let maximum=maximum.parse::<u64>().map_err(|_|"invalid queue selection integer".to_string())?;let current=current.parse::<u64>().map_err(|_|"invalid queue selection integer".to_string())?;
            println!("{}",select_task_queue_entry(&read_json(Path::new(inventory))?,epoch,elapsed,maximum,current)?);Ok(0)
        }
        [_,command,entry,selection,capacity,sequence,previous,claimed,lease] if command=="build-task-queue-claim"=>{
            let sequence=sequence.parse::<u64>().map_err(|_|"invalid task queue claim integer".to_string())?;let claimed=claimed.parse::<u64>().map_err(|_|"invalid task queue claim integer".to_string())?;let lease=lease.parse::<u64>().map_err(|_|"invalid task queue claim integer".to_string())?;
            println!("{}",build_task_queue_claim(&read_json(Path::new(entry))?,&read_json(Path::new(selection))?,&read_json(Path::new(capacity))?,sequence,if previous=="null"{None}else{Some(previous)},claimed,lease)?);Ok(0)
        }
        [_,command,claim,journal_root] if command=="record-task-queue-claim"=>{
            let claim=read_json(Path::new(claim))?;let created=TaskQueueClaimJournal::new(journal_root)?.record(&claim)?;println!("{}",json!({"created":created,"claim":claim}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-task-queue-claims"=>{
            println!("{}",json!(TaskQueueClaimJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,claims,epoch,elapsed] if command=="build-task-queue-claim-inventory"=>{
            let claims=read_json(Path::new(claims))?;let elapsed=elapsed.parse::<u64>().map_err(|_|"invalid observed elapsed time".to_string())?;
            println!("{}",build_task_queue_claim_inventory(claims.as_array().ok_or("task queue claims must be an array")?,epoch,elapsed)?);Ok(0)
        }
        [_,command,claim,inventory,consumption] if command=="build-task-start-request"=>{
            println!("{}",build_task_start_request(&read_json(Path::new(claim))?,&read_json(Path::new(inventory))?,&read_json(Path::new(consumption))?)?);Ok(0)
        }
        [_,command,request,claim,backend,process,channel,observation,started] if command=="build-task-backend-start-evidence"=>{
            let started=started.parse::<u64>().map_err(|_|"invalid backend start time".to_string())?;println!("{}",build_task_backend_start_evidence(&read_json(Path::new(request))?,&read_json(Path::new(claim))?,backend,process,channel,observation,started)?);Ok(0)
        }
        [_,command,request,claim,evidence] if command=="build-task-running-receipt"=>{
            println!("{}",build_task_running_receipt(&read_json(Path::new(request))?,&read_json(Path::new(claim))?,&read_json(Path::new(evidence))?)?);Ok(0)
        }
        [_,command,request,claim,attestation,evaluation] if command=="build-trusted-task-running-receipt"=>{
            println!("{}",build_trusted_task_running_receipt(&read_json(Path::new(request))?,&read_json(Path::new(claim))?,&read_json(Path::new(attestation))?,&read_json(Path::new(evaluation))?)?);Ok(0)
        }
        [_,command,receipt,termination,exit_code,observed] if command=="build-task-process-outcome"=>{
            let exit_code=exit_code.parse::<i64>().map_err(|_|"invalid process exit code".to_string())?;let observed=observed.parse::<u64>().map_err(|_|"invalid process outcome time".to_string())?;println!("{}",build_task_process_outcome(&read_json(Path::new(receipt))?,termination,exit_code,observed)?);Ok(0)
        }
        [_,command,reconciliation,receipt,consumption] if command=="build-task-process-adoption-request"=>{
            println!("{}",build_task_process_adoption_request(&read_json(Path::new(reconciliation))?,&read_json(Path::new(receipt))?,&read_json(Path::new(consumption))?)?);Ok(0)
        }
        [_,command,evidence,public,signature] if command=="build-task-process-adoption-attestation"=>{
            println!("{}",build_task_process_adoption_attestation(&read_json(Path::new(evidence))?,public,signature)?);Ok(0)
        }
        [_,command,policy,request,attestation] if command=="evaluate-task-process-adoption-attestation"=>{
            println!("{}",evaluate_task_process_adoption_attestation(&read_json(Path::new(policy))?,&read_json(Path::new(request))?,&read_json(Path::new(attestation))?)?);Ok(0)
        }
        [_,command,request,attestation,evaluation] if command=="build-task-adopted-control-receipt"=>{
            println!("{}",build_task_adopted_control_receipt(&read_json(Path::new(request))?,&read_json(Path::new(attestation))?,&read_json(Path::new(evaluation))?)?);Ok(0)
        }
        [_,command,request,control,consumption,outcome] if command=="build-task-adopted-termination-receipt"=>{
            println!("{}",build_task_adopted_termination_receipt(&read_json(Path::new(request))?,&read_json(Path::new(control))?,&read_json(Path::new(consumption))?,&read_json(Path::new(outcome))?)?);Ok(0)
        }
        [_,command,request,control,consumption,exit_code] if command=="build-task-adopted-termination-intent"=>{
            let exit_code=exit_code.parse::<i64>().map_err(|_|"invalid process exit code".to_string())?;println!("{}",build_task_adopted_termination_intent(&read_json(Path::new(request))?,&read_json(Path::new(control))?,&read_json(Path::new(consumption))?,exit_code)?);Ok(0)
        }
        [_,command,intent,identity,observation] if command=="build-task-adopted-termination-reconciliation"=>{
            println!("{}",build_task_adopted_termination_reconciliation(&read_json(Path::new(intent))?,&read_json(Path::new(identity))?,observation)?);Ok(0)
        }
        [_,command,request,reconciliation,consumption] if command=="build-task-adopted-termination-resolution"=>{
            println!("{}",build_task_adopted_termination_resolution(&read_json(Path::new(request))?,&read_json(Path::new(reconciliation))?,&read_json(Path::new(consumption))?)?);Ok(0)
        }
        [_,command,recovered,observed] if command=="build-task-process-adoption-inventory"=>{
            let observed=observed.parse::<u64>().map_err(|_|"invalid adoption inventory time".to_string())?;println!("{}",build_task_process_adoption_inventory(&read_json(Path::new(recovered))?,observed)?);Ok(0)
        }
        [_,command,previous,current] if command=="build-task-process-adoption-inventory-diff"=>{
            println!("{}",build_task_process_adoption_inventory_diff(&read_json(Path::new(previous))?,&read_json(Path::new(current))?)?);Ok(0)
        }
        [_,command,diff] if command=="build-task-process-adoption-watchdog-evaluation"=>{
            println!("{}",build_task_process_adoption_watchdog_evaluation(&read_json(Path::new(diff))?)?);Ok(0)
        }
        [_,command,evaluation,consumption] if command=="build-task-process-adoption-watchdog-acknowledgement"=>{
            println!("{}",build_task_process_adoption_watchdog_acknowledgement(&read_json(Path::new(evaluation))?,&read_json(Path::new(consumption))?)?);Ok(0)
        }
        [_,command,recovered,observed] if command=="build-task-process-adoption-watchdog-backlog"=>{
            let observed=observed.parse::<u64>().map_err(|_|"invalid watchdog backlog time".to_string())?;println!("{}",build_task_process_adoption_watchdog_backlog(&read_json(Path::new(recovered))?,observed)?);Ok(0)
        }
        [_,command,evidence,public,signature] if command=="build-task-backend-start-attestation"=>{
            println!("{}",build_task_backend_start_attestation(&read_json(Path::new(evidence))?,public,signature)?);Ok(0)
        }
        [_,command,policy_id,executor,keys] if command=="build-task-backend-trust-policy"=>{
            let keys=read_json(Path::new(keys))?;println!("{}",build_task_backend_trust_policy(policy_id,executor,keys.as_array().ok_or("trusted keys must be an array")?)?);Ok(0)
        }
        [_,command,policy,attestation] if command=="evaluate-task-backend-attestation"=>{
            println!("{}",evaluate_task_backend_attestation(&read_json(Path::new(policy))?,&read_json(Path::new(attestation))?)?);Ok(0)
        }
        [_,command,kind,value,root] if command=="record-task-running-artifact"=>{
            let value=read_json(Path::new(value))?;let journals=TaskRunningJournals::new(root)?;let created=match kind.as_str(){"request"=>journals.record_request(&value)?,"evidence"=>journals.record_evidence(&value)?,"attestation"=>journals.record_attestation(&value)?,"evaluation"=>journals.record_evaluation(&value)?,"receipt"=>journals.record_receipt(&value)?,"outcome"=>journals.record_outcome(&value)?,_=>return Err("invalid task running artifact kind".into())};println!("{}",json!({"created":created}));Ok(0)
        }
        [_,command,request_sha256,value,root] if command=="record-task-process-identity"=>{
            let value=read_json(Path::new(value))?;let created=TaskRunningJournals::new(root)?.record_identity(request_sha256,&value)?;println!("{}",json!({"created":created}));Ok(0)
        }
        [_,command,root] if command=="recover-task-running-artifacts"=>{
            println!("{}",json!(TaskRunningJournals::new(root)?.recover()?));Ok(0)
        }
        [_,command,root] if command=="inspect-incomplete-task-processes"=>{
            println!("{}",json!(TaskRunningJournals::new(root)?.incomplete()?));Ok(0)
        }
        [_,command,policy,expected] if command=="open-mutation-recovery-audit-trust-session"=>{
            println!("{}",MutationRecoveryAuditTrustSession::load(policy,expected)?.receipt()?);Ok(0)
        }
        [_,command,policy,expected,journal_root] if command=="record-mutation-recovery-audit-trust-session"=>{
            let receipt=MutationRecoveryAuditTrustSession::load(policy,expected)?.receipt()?;let created=MutationRecoveryAuditTrustSessionJournal::new(journal_root)?.record(&receipt)?;println!("{}",json!({"created":created,"receipt":receipt}));Ok(0)
        }
        [_,command,journal_root] if command=="recover-mutation-recovery-audit-trust-sessions"=>{
            println!("{}",json!(MutationRecoveryAuditTrustSessionJournal::new(journal_root)?.recover()?));Ok(0)
        }
        [_,command,journal_root,filter] if command=="inventory-mutation-recovery-audit-trust-sessions"=>{
            println!("{}",MutationRecoveryAuditTrustSessionJournal::new(journal_root)?.inventory(if filter=="all"{None}else{Some(filter)})?);Ok(0)
        }
        [_,command,root] if command=="recover-mutation-recovery-simulation-plans"=>{
            println!("{}",json!(MutationRecoverySimulationPlanJournal::new(root)?.recover()?));Ok(0)
        }
        [_,command,root,plan] if command=="record-mutation-recovery-simulation-plan"=>{
            let value=read_json(Path::new(plan))?;let created=MutationRecoverySimulationPlanJournal::new(root)?.record(&value)?;println!("{}",json!({"created":created,"plan":value}));Ok(0)
        }
        [_,command,root,reservation_path,now] if command=="idempotency-complete-simulated"=>{let (result,created)=IdempotencyJournal::new(root)?.complete_simulated(&read_json(Path::new(reservation_path))?,now.parse::<u64>().map_err(|e|e.to_string())?)?;println!("{}",json!({"created":created,"result":result}));Ok(0)}
        [_,command,root] if command=="idempotency-pending"=>{println!("{}",json!(IdempotencyJournal::new(root)?.pending()?));Ok(0)}
        [_, kind, path] => {
            let value = read_json(Path::new(path))?;
            validate(kind, &value)?;
            println!(
                "{}",
                json!({"kind": kind, "sha256": canonical_hash(&value)?, "valid": true, "validator": "rust-independent/0.1"})
            );
            Ok(0)
        }
        [_,command,body,arguments] if command=="execute-typed-function-body-outcome"=>{
            let body=read_json(Path::new(body))?;
            let arguments=read_json(Path::new(arguments))?;
            let arguments=arguments.as_array().ok_or("arguments must be an array")?;
            println!("{}",execute_typed_function_body_outcome(&body,arguments)?);
            Ok(0)
        }
        _ => Err(
            "usage: ailig-validator <module|patch|evidence> PATH | corpus DIR | batch DIR | execute PATH [ENTRYPOINT] | execute-batch DIR | compile-g PATH | compile-g-batch DIR | store-load ROOT ID | store-compile-publish ROOT SOURCE | store-audit ROOT | store-recover ROOT | store-account ROOT".into(),
        ),
    }
}

fn read_epoch_source(path: &Path) -> Result<String> {
    use std::io::Read;
    let mut bytes = Vec::new();
    fs::File::open(path)
        .map_err(|e| e.to_string())?
        .take(1048577)
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    if bytes.len() > 1048576 {
        return Err("epoch source exceeds policy".into());
    }
    String::from_utf8(bytes).map_err(|e| e.to_string())
}
