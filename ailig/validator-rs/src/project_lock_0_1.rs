use std::collections::BTreeMap;

use serde_json::{Value, json};

use crate::project_manifest_0_2::{valid_name, valid_semver};
use crate::{
    Result, canonical_hash, validate_project_build_0_2, validate_project_build_0_3,
    validate_project_build_0_4, validate_project_manifest_0_3,
};

fn valid_hash(value: &Value) -> bool {
    value.as_str().is_some_and(|text| {
        text.len() == 64
            && text
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    })
}

fn core(version: &str) -> Option<(u64, u64, u64)> {
    if !valid_semver(version) || version.contains(['-', '+']) {
        return None;
    }
    let parts = version
        .split('.')
        .map(str::parse::<u64>)
        .collect::<std::result::Result<Vec<_>, _>>()
        .ok()?;
    Some((parts[0], parts[1], parts[2]))
}

pub fn requirement_matches_0_1(requirement: &str, version: &str) -> bool {
    let Some(operator) = requirement.chars().next() else {
        return false;
    };
    if operator != '=' && operator != '^' {
        return false;
    }
    let (Some(requested), Some(candidate)) = (core(&requirement[1..]), core(version)) else {
        return false;
    };
    if operator == '=' {
        return requested == candidate;
    }
    let (major, minor, patch) = requested;
    let upper = if major > 0 {
        (major + 1, 0, 0)
    } else if minor > 0 {
        (0, minor + 1, 0)
    } else {
        (0, 0, patch + 1)
    };
    requested <= candidate && candidate < upper
}

pub fn validate_project_lock_0_1(value: &Value, project: Option<&Value>) -> Result<()> {
    let object = value.as_object().ok_or("$: must be an object")?;
    let fields = [
        "dependencies",
        "lock_sha256",
        "project_sha256",
        "read_only",
        "schema",
    ];
    if object.len() != fields.len()
        || fields.iter().any(|field| !object.contains_key(*field))
        || value["schema"] != "ailig.project-lock/0.1"
        || value["read_only"] != true
        || !valid_hash(&value["project_sha256"])
    {
        return Err("$: invalid project lock fields".into());
    }
    let dependencies = value["dependencies"]
        .as_array()
        .ok_or("$.dependencies: invalid")?;
    if dependencies.len() > 256 {
        return Err("$.dependencies: too many locked dependencies".into());
    }
    let mut names = Vec::new();
    for dependency in dependencies {
        let item = dependency
            .as_object()
            .ok_or("$.dependencies: invalid locked dependency")?;
        if item.len() != 3
            || !item.contains_key("name")
            || !item.contains_key("version")
            || !item.contains_key("build_sha256")
        {
            return Err("$.dependencies: invalid locked dependency fields".into());
        }
        let name = dependency["name"]
            .as_str()
            .ok_or("$.dependencies.name: invalid")?;
        if !valid_name(name)
            || !dependency["version"].as_str().is_some_and(valid_semver)
            || !valid_hash(&dependency["build_sha256"])
        {
            return Err("$.dependencies: invalid locked dependency".into());
        }
        names.push(name);
    }
    let mut canonical = names.clone();
    canonical.sort_unstable();
    canonical.dedup();
    if names != canonical {
        return Err("$.dependencies: locked dependencies must be unique and sorted".into());
    }
    if !valid_hash(&value["lock_sha256"]) {
        return Err("$.lock_sha256: invalid identity".into());
    }
    let mut unsigned = object.clone();
    unsigned.remove("lock_sha256");
    if value["lock_sha256"].as_str() != Some(&canonical_hash(&Value::Object(unsigned))?) {
        return Err("$.lock_sha256: identity mismatch".into());
    }
    if let Some(project) = project {
        validate_project_manifest_0_3(project)?;
        if value["project_sha256"] != project["project_sha256"] {
            return Err("$.project_sha256: lock does not match project".into());
        }
        let requirements = project["dependencies"].as_array().expect("validated");
        if requirements.len() != dependencies.len() {
            return Err("$.dependencies: lock does not match project".into());
        }
        for (requirement, locked) in requirements.iter().zip(dependencies) {
            if requirement["name"] != locked["name"]
                || !requirement_matches_0_1(
                    requirement["requirement"].as_str().expect("validated"),
                    locked["version"].as_str().expect("validated"),
                )
            {
                return Err("$.dependencies: lock does not satisfy project".into());
            }
        }
    }
    Ok(())
}

pub fn build_project_lock_0_1(project: &Value, builds: &[Value]) -> Result<Value> {
    validate_project_manifest_0_3(project)?;
    let mut candidates: BTreeMap<&str, Vec<&Value>> = BTreeMap::new();
    for build in builds {
        match build["schema"].as_str() {
            Some("ailig.project-build/0.2") => validate_project_build_0_2(build)?,
            Some("ailig.project-build/0.3") => validate_project_build_0_3(build)?,
            Some("ailig.project-build/0.4") => validate_project_build_0_4(build)?,
            _ => return Err("unsupported dependency build schema".into()),
        }
        let name = build["project"]["name"]
            .as_str()
            .ok_or("build name missing")?;
        candidates.entry(name).or_default().push(build);
    }
    let mut locked = Vec::new();
    for dependency in project["dependencies"].as_array().expect("validated") {
        let name = dependency["name"].as_str().expect("validated");
        let requirement = dependency["requirement"].as_str().expect("validated");
        let mut matches = candidates
            .get(name)
            .into_iter()
            .flatten()
            .copied()
            .filter(|build| {
                requirement_matches_0_1(
                    requirement,
                    build["project"]["version"].as_str().unwrap_or(""),
                )
            })
            .collect::<Vec<_>>();
        if matches.is_empty() {
            return Err(format!("dependency {name} has no matching installed build"));
        }
        matches.sort_by_key(|build| {
            (
                core(build["project"]["version"].as_str().unwrap_or("")).unwrap_or((0, 0, 0)),
                build["build_sha256"].as_str().unwrap_or(""),
            )
        });
        let version = matches.last().expect("nonempty")["project"]["version"]
            .as_str()
            .expect("validated");
        let same = matches
            .iter()
            .filter(|build| build["project"]["version"] == version)
            .collect::<Vec<_>>();
        if same.len() != 1 {
            return Err(format!(
                "dependency {name} has ambiguous builds for {version}"
            ));
        }
        let selected = same[0];
        locked
            .push(json!({"name":name, "version":version, "build_sha256":selected["build_sha256"]}));
    }
    let mut lock = json!({"schema":"ailig.project-lock/0.1", "project_sha256":project["project_sha256"], "dependencies":locked, "read_only":true});
    let hash = canonical_hash(&lock)?;
    lock.as_object_mut()
        .expect("lock")
        .insert("lock_sha256".into(), Value::String(hash));
    validate_project_lock_0_1(&lock, Some(project))?;
    Ok(lock)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeMap;

    fn package(name: &str, version: &str, module: &str) -> Value {
        let sources = vec!["src/main.ailig".to_owned()];
        let project =
            crate::build_project_manifest_0_2(name, version, &sources, module, "main").unwrap();
        let source = format!(
            "ailig 0.2\nmodule {module}\nprofile pure\nexport fn main() -> i64\n  let value:i64 = 42\n  return value\nend\n"
        );
        crate::build_project_build_0_2(&project, &BTreeMap::from([(sources[0].clone(), source)]))
            .unwrap()
    }

    #[test]
    fn resolves_highest_compatible_build_without_ambiguity() {
        let sources = vec!["src/main.ailig".to_owned()];
        let dependencies = vec![json!({"name":"math", "requirement":"^1.0.0"})];
        let project = crate::build_project_manifest_0_3(
            "app",
            "1.0.0",
            &sources,
            "app.main",
            "main",
            &dependencies,
        )
        .unwrap();
        let lock = build_project_lock_0_1(
            &project,
            &[
                package("math", "1.0.0", "math.one"),
                package("math", "1.2.0", "math.two"),
            ],
        )
        .unwrap();
        assert_eq!(lock["dependencies"][0]["version"], "1.2.0");
        validate_project_lock_0_1(&lock, Some(&project)).unwrap();
    }
}
