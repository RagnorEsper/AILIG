//! Pure dry-run plans for future state mutations.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn plan_namespace_bind(
    reservation: &Value,
    current_generation: Option<&str>,
    request: &Value,
) -> Result<Value, String> {
    validate("idempotency-reservation", reservation)?;
    let key = &reservation["key"];
    if key["operation"] != "namespace.bind" {
        return Err("reservation is not for namespace.bind".into());
    }
    if canonical_hash(request)? != key["request_sha256"].as_str().expect("hash") {
        return Err("request does not match idempotency key".into());
    }
    let object = request
        .as_object()
        .ok_or("invalid namespace.bind request")?;
    if object.len() != 1
        || object["generation"]
            .as_str()
            .is_none_or(|value| value.len() != 64)
    {
        return Err("invalid namespace.bind request".into());
    }
    if current_generation.is_some_and(|value| value.len() != 64) {
        return Err("invalid current generation".into());
    }
    let mut plan = json!({"schema":"ailig.mutation-plan/0.1","reservation_sha256":reservation["reservation_sha256"],"idempotency_key":key,"operation":"namespace.bind","target":key["target"],"precondition":{"current_generation":current_generation},"request":request,"dry_run":true});
    plan["plan_sha256"] = Value::String(canonical_hash(&plan)?);
    validate("mutation-plan", &plan)?;
    Ok(plan)
}
#[cfg(test)]
mod tests {
    use super::*;
    use crate::{IdempotencyJournal, derive_idempotency_key};
    use std::time::{SystemTime, UNIX_EPOCH};
    #[test]
    fn plans_without_mutation() {
        let root = std::env::temp_dir().join(format!(
            "ailig-mutation-plan-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let request = json!({"generation":"5555555555555555555555555555555555555555555555555555555555555555"});
        let key =
            derive_idempotency_key(&"4".repeat(64), "namespace.bind", "games.pokemon", &request)
                .unwrap();
        let journal = IdempotencyJournal::new(&root).unwrap();
        let (reservation, _) = journal.reserve(&key, 100).unwrap();
        let plan = plan_namespace_bind(&reservation, None, &request).unwrap();
        assert_eq!(plan["dry_run"], true);
        assert_eq!(
            journal.pending().unwrap(),
            vec![reservation["reservation_sha256"].as_str().unwrap()]
        );
        std::fs::remove_dir_all(root).unwrap();
    }
}
