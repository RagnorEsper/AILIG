//! CIR 0.2 emitters over the shared, format-neutral semantic module.

use std::collections::{BTreeMap, BTreeSet};

use serde_json::{Value, json};

use crate::{
    Result, build_language_type_descriptor, build_typed_function_body,
    build_typed_module_interface,
    semantic_ir::{Literal, Opcode, SemanticFunctionModule, SemanticModule, ValueType},
};

fn type_node(value_type: ValueType) -> Value {
    json!({"kind": "primitive", "name": value_type.as_str()})
}

fn literal_json(literal: &Literal) -> Value {
    match literal {
        Literal::Integer(value) => Value::from(*value),
        Literal::Bool(value) => Value::from(*value),
    }
}

fn type_identity<'a>(
    identities: &'a BTreeMap<&'static str, String>,
    value_type: ValueType,
) -> &'a str {
    &identities[value_type.as_str()]
}

fn input_names(opcode: &Opcode) -> Result<&'static [&'static str]> {
    match opcode {
        Opcode::ConstInt | Opcode::ConstBool => Ok(&["literal"]),
        Opcode::Add | Opcode::Subtract | Opcode::Multiply | Opcode::Equal | Opcode::LessThan => {
            Ok(&["left", "right"])
        }
        // Semantic order remains condition, true, false. Encoded ports are
        // sorted later to satisfy the canonical CIR 0.2 port order.
        Opcode::Select => Ok(&["condition", "if_true", "if_false"]),
        Opcode::CallPure => Err("call.pure requires multi-function emission".to_owned()),
        Opcode::Return => Ok(&["value"]),
        Opcode::Unsupported(name) => Err(format!("CIR 0.2 does not support opcode {name}")),
    }
}

fn reachable_operations(module: &SemanticModule) -> Result<BTreeSet<String>> {
    let mut reachable = BTreeSet::new();
    let mut pending = module.entrypoints.clone();
    while let Some(id) = pending.pop() {
        if !reachable.insert(id.clone()) {
            continue;
        }
        let operation = module
            .operations
            .get(&id)
            .ok_or_else(|| format!("semantic entrypoint dependency {id} does not exist"))?;
        pending.extend(
            operation
                .inputs
                .iter()
                .filter_map(|port| port.source.clone()),
        );
    }
    Ok(reachable)
}

/// Emits one typed module interface and one typed function body from exactly
/// the same validated semantic instance used by the CIR 0.1 emitter.
pub(crate) fn encode_0_2(module: &SemanticModule) -> Result<(Value, Value)> {
    module.validate()?;
    let return_operation = module
        .entrypoints
        .first()
        .and_then(|id| module.operations.get(id))
        .ok_or("semantic module has no resolvable entrypoint")?;
    if return_operation.opcode != Opcode::Return || return_operation.inputs.len() != 1 {
        return Err("CIR 0.2 bootstrap requires one result.return entrypoint".to_owned());
    }
    let result_type = return_operation.inputs[0].value_type;
    let reachable = reachable_operations(module)?;

    let mut used_types = module
        .operations
        .values()
        .filter(|operation| reachable.contains(&operation.id))
        .flat_map(|operation| operation.inputs.iter().chain(&operation.outputs))
        .map(|port| port.value_type)
        .collect::<Vec<_>>();
    used_types.sort_by_key(|value_type| value_type.as_str());
    used_types.dedup();

    let mut descriptors = Vec::new();
    let mut identities = BTreeMap::new();
    for value_type in used_types {
        let descriptor = build_language_type_descriptor("pure", &type_node(value_type))?;
        identities.insert(
            value_type.as_str(),
            descriptor["type_sha256"]
                .as_str()
                .expect("builder returns type identity")
                .to_owned(),
        );
        descriptors.push(descriptor);
    }
    let signature = build_language_type_descriptor(
        "pure",
        &json!({
            "kind": "function",
            "parameters": [],
            "result": type_node(result_type),
            "effects": [],
            "abi": "ailig"
        }),
    )?;
    let signature_identity = signature["type_sha256"]
        .as_str()
        .expect("builder returns signature identity")
        .to_owned();
    descriptors.push(signature);
    descriptors.sort_by(|left, right| {
        left["type_sha256"]
            .as_str()
            .cmp(&right["type_sha256"].as_str())
    });

    let interface = build_typed_module_interface(
        &module.id,
        "pure",
        &descriptors,
        &[json!({
            "name": "main",
            "type_sha256": signature_identity,
            "export": true
        })],
    )?;

    let mut operations = Vec::with_capacity(reachable.len());
    for id in &module.operation_order {
        if !reachable.contains(id) {
            continue;
        }
        let operation = &module.operations[id];
        let names = input_names(&operation.opcode)?;
        let inputs = if matches!(operation.opcode, Opcode::ConstInt | Opcode::ConstBool) {
            let output = operation
                .outputs
                .first()
                .ok_or_else(|| format!("{id}: constant has no output"))?;
            let literal = output
                .literal
                .as_ref()
                .ok_or_else(|| format!("{id}: constant has no literal"))?;
            vec![json!({
                "name": names[0],
                "type_sha256": type_identity(&identities, output.value_type),
                "literal": literal_json(literal)
            })]
        } else {
            if operation.inputs.len() != names.len() {
                return Err(format!(
                    "{id}: {} expects {} semantic inputs",
                    operation.opcode.as_str(),
                    names.len()
                ));
            }
            let mut encoded = operation
                .inputs
                .iter()
                .zip(names)
                .map(|(port, name)| {
                    let source = port
                        .source
                        .as_ref()
                        .ok_or_else(|| format!("{id}: input {} has no source", port.name))?;
                    Ok(json!({
                        "name": name,
                        "type_sha256": type_identity(&identities, port.value_type),
                        "source": format!("{source}:value")
                    }))
                })
                .collect::<Result<Vec<_>>>()?;
            encoded.sort_by(|left, right| left["name"].as_str().cmp(&right["name"].as_str()));
            encoded
        };
        let outputs = operation
            .outputs
            .iter()
            .map(|port| {
                json!({
                    "name": "value",
                    "type_sha256": type_identity(&identities, port.value_type)
                })
            })
            .collect::<Vec<_>>();
        operations.push(json!({
            "id": operation.id,
            "op": operation.opcode.as_str(),
            "inputs": inputs,
            "outputs": outputs,
            "effects": []
        }));
    }
    let body = build_typed_function_body(&interface, "main", &[], &operations)?;
    Ok((interface, body))
}

/// Atomically emits one interface and one body per semantic function.
pub fn encode_function_module_0_2(
    module: &SemanticFunctionModule,
) -> Result<(Value, BTreeMap<String, Value>)> {
    module.validate()?;
    let mut used_types = module
        .functions
        .values()
        .flat_map(|function| {
            std::iter::once(function.result_type)
                .chain(
                    function
                        .parameters
                        .iter()
                        .map(|parameter| parameter.value_type),
                )
                .chain(
                    function
                        .operations
                        .values()
                        .flat_map(|operation| operation.inputs.iter().chain(&operation.outputs))
                        .map(|port| port.value_type),
                )
        })
        .collect::<Vec<_>>();
    used_types.sort_by_key(|value_type| value_type.as_str());
    used_types.dedup();
    let mut descriptors_by_hash = BTreeMap::new();
    let mut identities = BTreeMap::new();
    for value_type in used_types {
        let descriptor = build_language_type_descriptor("pure", &type_node(value_type))?;
        let identity = descriptor["type_sha256"]
            .as_str()
            .expect("type descriptor identity")
            .to_owned();
        identities.insert(value_type.as_str(), identity.clone());
        descriptors_by_hash.insert(identity, descriptor);
    }
    let mut signatures = BTreeMap::new();
    for name in &module.function_order {
        let function = &module.functions[name];
        let signature = build_language_type_descriptor(
            "pure",
            &json!({
                "kind": "function",
                "parameters": function.parameters.iter()
                    .map(|parameter| type_node(parameter.value_type))
                    .collect::<Vec<_>>(),
                "result": type_node(function.result_type),
                "effects": [],
                "abi": "ailig"
            }),
        )?;
        let identity = signature["type_sha256"]
            .as_str()
            .expect("function signature identity")
            .to_owned();
        signatures.insert(name.clone(), identity.clone());
        descriptors_by_hash.insert(identity, signature);
    }
    let descriptors = descriptors_by_hash.into_values().collect::<Vec<_>>();
    let declarations = module
        .function_order
        .iter()
        .map(|name| {
            let function = &module.functions[name];
            json!({
                "name": name,
                "type_sha256": signatures[name],
                "export": function.exported
            })
        })
        .collect::<Vec<_>>();
    let interface = build_typed_module_interface(&module.id, "pure", &descriptors, &declarations)?;
    let mut bodies = BTreeMap::new();
    for name in &module.function_order {
        let function = &module.functions[name];
        let parameters = function
            .parameters
            .iter()
            .map(|parameter| {
                json!({
                    "name": parameter.name,
                    "type_sha256": type_identity(&identities, parameter.value_type)
                })
            })
            .collect::<Vec<_>>();
        let mut operations = Vec::new();
        for id in &function.operation_order {
            let operation = &function.operations[id];
            let dynamic_names = operation
                .inputs
                .iter()
                .map(|port| port.name.as_str())
                .collect::<Vec<_>>();
            let names = if operation.opcode == Opcode::CallPure {
                dynamic_names.as_slice()
            } else {
                input_names(&operation.opcode)?
            };
            let inputs = if matches!(operation.opcode, Opcode::ConstInt | Opcode::ConstBool) {
                let output = &operation.outputs[0];
                vec![json!({
                    "name": "literal",
                    "type_sha256": type_identity(&identities, output.value_type),
                    "literal": literal_json(output.literal.as_ref().expect("validated literal"))
                })]
            } else {
                let mut encoded = operation
                    .inputs
                    .iter()
                    .zip(names)
                    .map(|(port, input_name)| {
                        let source = port.source.as_ref().expect("validated source");
                        json!({
                            "name": input_name,
                            "type_sha256": type_identity(&identities, port.value_type),
                            "source": if source.starts_with("param:") {
                                source.clone()
                            } else {
                                format!("{source}:value")
                            }
                        })
                    })
                    .collect::<Vec<_>>();
                encoded.sort_by(|left, right| left["name"].as_str().cmp(&right["name"].as_str()));
                encoded
            };
            let mut encoded_operation = json!({
                "id": id,
                "op": operation.opcode.as_str(),
                "inputs": inputs,
                "outputs": operation.outputs.iter().map(|port| json!({
                    "name": "value",
                    "type_sha256": type_identity(&identities, port.value_type)
                })).collect::<Vec<_>>(),
                "effects": []
            });
            if let Some(callee) = &operation.callee {
                encoded_operation
                    .as_object_mut()
                    .expect("operation object")
                    .insert("callee".to_owned(), Value::String(callee.clone()));
            }
            operations.push(encoded_operation);
        }
        bodies.insert(
            name.clone(),
            build_typed_function_body(&interface, name, &parameters, &operations)?,
        );
    }
    Ok((interface, bodies))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        cir::encode_0_1,
        execute_pure, execute_typed_function_body,
        g_parser::compile_g_typed,
        semantic_ir::{Operation, Port, SemanticFunction, SemanticParameter},
    };

    const SOURCE: &str = "ailig 0.1\nmodule tests.dual\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";

    #[test]
    fn one_semantic_instance_feeds_both_cir_versions() {
        let semantic = compile_g_typed(SOURCE).expect("semantic compilation");
        let legacy = encode_0_1(&semantic, "dual.ailig");
        let (interface, body) = encode_0_2(&semantic).expect("CIR 0.2 emission");

        assert_eq!(legacy["module"], interface["module"]);
        assert_eq!(body["function"], "main");
        assert_eq!(body["operations"].as_array().unwrap().len(), 4);
        assert_eq!(body["operations"][2]["inputs"][0]["name"], "left");
        assert_eq!(body["operations"][2]["inputs"][1]["name"], "right");
    }

    #[test]
    fn cir_0_2_emission_is_deterministic() {
        let semantic = compile_g_typed(SOURCE).expect("semantic compilation");
        assert_eq!(
            encode_0_2(&semantic).expect("first emission"),
            encode_0_2(&semantic).expect("second emission")
        );
    }

    #[test]
    fn both_cir_versions_execute_with_the_same_semantic_result() {
        let semantic = compile_g_typed(SOURCE).expect("semantic compilation");
        let legacy = encode_0_1(&semantic, "dual.ailig");
        let (_, body) = encode_0_2(&semantic).expect("CIR 0.2 emission");
        let legacy_receipt = execute_pure(&legacy, None).expect("legacy execution");
        let typed_receipt = execute_typed_function_body(&body, &[]).expect("typed execution");

        assert_eq!(
            legacy_receipt.document["result"]["value"],
            typed_receipt["result"]["value"]
        );
        assert_eq!(legacy_receipt.document["trace"], typed_receipt["trace"]);
    }

    #[test]
    fn select_preserves_historical_true_false_argument_order() {
        let source = "ailig 0.1\nmodule tests.select\nprofile pure\nlet condition:bool = true\nlet no:i64 = 20\nlet yes:i64 = 22\nlet answer:i64 = value.select condition yes no\nreturn answer\n";
        let semantic = compile_g_typed(source).expect("semantic compilation");
        let (_, body) = encode_0_2(&semantic).expect("CIR 0.2 emission");
        let receipt = execute_typed_function_body(&body, &[]).expect("typed execution");
        assert_eq!(receipt["result"]["value"], 22);
    }

    #[test]
    fn function_body_contains_only_the_entrypoint_dependency_closure() {
        let source = "ailig 0.1\nmodule tests.dead-code\nprofile pure\nlet unused:i32 = 99\nlet answer:i32 = 42\nreturn answer\n";
        let semantic = compile_g_typed(source).expect("semantic compilation");
        let legacy = encode_0_1(&semantic, "dead-code.ailig");
        let (_, body) = encode_0_2(&semantic).expect("CIR 0.2 emission");
        let legacy_receipt = execute_pure(&legacy, None).expect("legacy execution");
        let typed_receipt = execute_typed_function_body(&body, &[]).expect("typed execution");

        assert_eq!(legacy_receipt.document["trace"], typed_receipt["trace"]);
        assert_eq!(body["operations"].as_array().unwrap().len(), 2);
        assert_eq!(body["operations"][0]["id"], "answer");
        let minimal = source.replace("let unused:i32 = 99\n", "");
        let minimal_semantic = compile_g_typed(&minimal).expect("minimal semantic compilation");
        let (_, minimal_body) = encode_0_2(&minimal_semantic).expect("minimal CIR 0.2 emission");
        assert_eq!(body, minimal_body);
    }

    #[test]
    fn emits_isolated_body_for_each_semantic_function() {
        let identity = |name: &str, exported: bool| SemanticFunction {
            name: name.to_owned(),
            exported,
            parameters: vec![SemanticParameter {
                name: "input".to_owned(),
                value_type: ValueType::I32,
            }],
            result_type: ValueType::I32,
            operation_order: vec!["value".to_owned(), "return".to_owned()],
            operations: BTreeMap::from([
                (
                    "value".to_owned(),
                    Operation {
                        id: "value".to_owned(),
                        opcode: Opcode::Add,
                        inputs: ["left", "right"]
                            .into_iter()
                            .map(|name| Port {
                                name: name.to_owned(),
                                value_type: ValueType::I32,
                                source: Some("param:input".to_owned()),
                                literal: None,
                            })
                            .collect(),
                        outputs: vec![Port {
                            name: "value".to_owned(),
                            value_type: ValueType::I32,
                            source: None,
                            literal: None,
                        }],
                        callee: None,
                    },
                ),
                (
                    "return".to_owned(),
                    Operation {
                        id: "return".to_owned(),
                        opcode: Opcode::Return,
                        inputs: vec![Port {
                            name: "value".to_owned(),
                            value_type: ValueType::I32,
                            source: Some("value".to_owned()),
                            literal: None,
                        }],
                        outputs: Vec::new(),
                        callee: None,
                    },
                ),
            ]),
        };
        let module = SemanticFunctionModule {
            id: "tests.scopes".to_owned(),
            function_order: vec!["helper".to_owned(), "main".to_owned()],
            functions: BTreeMap::from([
                ("helper".to_owned(), identity("helper", false)),
                ("main".to_owned(), identity("main", true)),
            ]),
        };
        let (interface, bodies) =
            encode_function_module_0_2(&module).expect("multi-function emission");
        assert_eq!(interface["functions"].as_array().unwrap().len(), 2);
        assert_eq!(bodies.len(), 2);
        assert_eq!(
            bodies["main"]["operations"][0]["inputs"][0]["source"],
            "param:input"
        );
        assert_ne!(
            bodies["helper"]["body_sha256"],
            bodies["main"]["body_sha256"]
        );
    }
}
