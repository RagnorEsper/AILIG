//! Pure source projection of resumable loops, independent of Python.
use crate::{Result, canonical_hash, compile_g_structured_0_3, format_g_structured_0_3};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

fn split(source: &str) -> Result<(String, Vec<String>, usize)> {
    if source.len() > 1048576 {
        return Err("epoch source exceeds policy".into());
    }
    let mut lines = source
        .split_inclusive('\n')
        .map(str::to_owned)
        .collect::<Vec<_>>();
    let nonempty = lines
        .iter()
        .enumerate()
        .filter(|(_, s)| !s.trim().is_empty() && !s.trim().starts_with('#'))
        .map(|(i, s)| (i, s.trim()))
        .collect::<Vec<_>>();
    if nonempty.len() < 4 {
        return Err("epoch requires a supported value-source profile".into());
    }
    let legacy = nonempty[0].1 == "ailig 0.3" && nonempty[2].1 == "profile pure";
    let current = nonempty[0].1 == "ailig 0.4"
        && [
            "profile pure",
            "profile hosted",
            "profile systems",
            "profile freestanding",
        ]
        .contains(&nonempty[2].1);
    if !legacy && !current {
        return Err("epoch requires a supported value-source profile".into());
    }
    let (index, text) = nonempty[3];
    let fields = text.split(' ').collect::<Vec<_>>();
    let identifier = |s: &str| {
        !s.is_empty()
            && s.as_bytes()[0].is_ascii_lowercase()
            && s.bytes()
                .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || b"._-".contains(&c))
    };
    if fields.len() != 7
        || fields[0] != "epoch"
        || fields[3] != "state"
        || fields[5] != "fuel"
        || ![fields[1], fields[2], fields[4]]
            .iter()
            .all(|s| identifier(s))
        || fields[6].is_empty()
        || fields[6].len() > 2
        || fields[6].starts_with('0')
        || !fields[6].bytes().all(|c| c.is_ascii_digit())
    {
        return Err(
            "expected epoch PREDICATE STEP state PARAMETER fuel 1..64 after profile".into(),
        );
    }
    let fuel = fields[6].parse::<u64>().map_err(|e| e.to_string())?;
    if fuel > 64 {
        return Err("epoch fuel exceeds 64".into());
    }
    let result = vec![
        fields[1].into(),
        fields[2].into(),
        fields[4].into(),
        fields[6].into(),
    ];
    lines[index] = if lines[index].ends_with("\r\n") {
        "\r\n"
    } else {
        "\n"
    }
    .into();
    Ok((lines.concat(), result, index + 1))
}

fn lower(source: &str) -> Result<(String, Vec<String>, usize, Value, usize)> {
    let (body, fields, line) = split(source)?;
    let (_, _, module) = if is_current(&body) {
        crate::g_profile_0_4::compile(&body)?
    } else {
        compile_g_structured_0_3(&body).map_err(|e| format!("{e:?}"))?
    };
    if !module["entrypoints"]
        .as_array()
        .unwrap()
        .contains(&json!(fields[0]))
        || !module["entrypoints"]
            .as_array()
            .unwrap()
            .contains(&json!(fields[1]))
    {
        return Err("predicate and step must be exported".into());
    }
    let parameters = |name: &str| {
        let declaration = module["bodies"]
            .as_array()
            .unwrap()
            .iter()
            .find(|b| b["function"] == name)
            .unwrap();
        &declaration["blocks"]
            .as_array()
            .unwrap()
            .iter()
            .find(|b| b["name"] == declaration["entry_block"])
            .unwrap()["parameters"]
    };
    let step_parameters = parameters(&fields[1]);
    let state = step_parameters
        .as_array()
        .unwrap()
        .iter()
        .position(|p| p["name"] == fields[2])
        .ok_or("state parameter is absent")?;
    if parameters(&fields[0]) != step_parameters {
        return Err("predicate parameter contract differs".into());
    }
    let descriptor = |id: &Value| {
        &module["interface"]["types"]
            .as_array()
            .unwrap()
            .iter()
            .find(|t| t["type_sha256"] == *id)
            .unwrap()["type"]
    };
    let result = |name: &str| {
        let declaration = module["interface"]["functions"]
            .as_array()
            .unwrap()
            .iter()
            .find(|f| f["name"] == name)
            .unwrap();
        &descriptor(&declaration["type_sha256"])["result"]
    };
    if result(&fields[0]) != &json!({"kind":"primitive","name":"bool"})
        || result(&fields[1]) != descriptor(&step_parameters[state]["type_sha256"])
    {
        return Err("predicate must return bool and step must preserve state".into());
    }
    Ok((body, fields, line, module, state))
}

pub(crate) fn compile(source: &str, arguments: &Value, limits: &Value) -> Result<Value> {
    let (_, fields, _, module, state) = lower(source)?;
    let mut program = json!({"schema":"ailig.structured-conditional-loop-plan/0.4","module":module,"predicate":fields[0],"step":fields[1],"arguments":arguments,"state_index":state,"max_iterations":fields[3].parse::<u64>().unwrap(),"limits":limits,"read_only":true});
    program["plan_sha256"] = json!(canonical_hash(&program)?);
    crate::structured_epoch_0_4::start(&program)?;
    Ok(program)
}

pub(crate) fn check(source: &str) -> Result<()> {
    lower(source).map(|_| ())
}

pub(crate) fn format(source: &str) -> Result<String> {
    let (body, fields, _, _, _) = lower(source)?;
    let formatted = if is_current(&body) {
        crate::g_profile_0_4::format(&body)?
    } else {
        format_g_structured_0_3(&body).map_err(|e| format!("{e:?}"))?
    };
    let mut lines = formatted.lines().map(str::to_owned).collect::<Vec<_>>();
    lines.insert(
        3,
        format!(
            "epoch {} {} state {} fuel {}",
            fields[0], fields[1], fields[2], fields[3]
        ),
    );
    let formatted = lines.join("\n") + "\n";
    if formatted.len() > 1048576 {
        crate::source_alias_0_4::compact(source).map_err(|e| format!("{e:?}"))
    } else {
        Ok(formatted)
    }
}

pub(crate) fn source_map(source: &str, name: &str) -> Result<Value> {
    let (body, fields, line, _, _) = lower(source)?;
    let mut value = json!({"schema":"ailig.g-epoch-source-map/0.4","source_sha256":format!("{:x}",Sha256::digest(source.as_bytes())),"body_map":if is_current(&body) {crate::g_profile_0_4::source_map(&body,name)?} else {crate::build_g_structured_source_map_0_3(&body,name)?},"epoch":{"predicate":fields[0],"step":fields[1],"state":fields[2],"fuel":fields[3].parse::<u64>().unwrap(),"line":line},"read_only":true});
    value["source_map_sha256"] = json!(canonical_hash(&value)?);
    Ok(value)
}

fn is_current(source: &str) -> bool {
    source
        .lines()
        .map(str::trim)
        .find(|s| !s.is_empty() && !s.starts_with('#'))
        == Some("ailig 0.4")
}
