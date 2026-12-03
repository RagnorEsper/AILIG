//! Confined read-only namespace lookup in the verified content store.
use crate::{ContentStore, RootResolver, canonical_hash, validate};
use serde_json::{Value, json};
use std::{
    fmt::{Display, Formatter},
    fs,
    path::Path,
};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ReadEffectFailure {
    AuthorizationUnavailable,
    AuthorizationMismatch,
    NamespaceUnbound,
    InvalidContext,
    InvalidRequest,
    StoreUnavailable,
}
impl ReadEffectFailure {
    pub fn code(self) -> &'static str {
        match self {
            Self::AuthorizationUnavailable => "authorization_unavailable",
            Self::AuthorizationMismatch => "authorization_mismatch",
            Self::NamespaceUnbound => "namespace_unbound",
            Self::InvalidContext => "invalid_context",
            Self::InvalidRequest => "invalid_request",
            Self::StoreUnavailable => "store_unavailable",
        }
    }
    pub fn retryable(self) -> bool {
        matches!(
            self,
            Self::AuthorizationUnavailable | Self::StoreUnavailable
        )
    }
}
impl Display for ReadEffectFailure {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.code())
    }
}

fn read_namespace_separated_typed(
    store_root: impl AsRef<Path>,
    authorization_root: impl AsRef<Path>,
    consumption: &Value,
) -> Result<Value, ReadEffectFailure> {
    validate("ticket-consumption", consumption).map_err(|_| ReadEffectFailure::InvalidRequest)?;
    if consumption["capability"] != "namespace.read" {
        return Err(ReadEffectFailure::InvalidRequest);
    }
    let id = consumption["ticket_sha256"]
        .as_str()
        .expect("validated hash");
    let durable: Value = serde_json::from_slice(
        &fs::read(
            authorization_root
                .as_ref()
                .join("consumed-tickets")
                .join(format!("{id}.json")),
        )
        .map_err(|_| ReadEffectFailure::AuthorizationUnavailable)?,
    )
    .map_err(|_| ReadEffectFailure::AuthorizationUnavailable)?;
    if durable != *consumption {
        return Err(ReadEffectFailure::AuthorizationMismatch);
    }
    let store = ContentStore::new(&store_root).map_err(|_| ReadEffectFailure::StoreUnavailable)?;
    let bindings = store
        .namespaces()
        .map_err(|_| ReadEffectFailure::StoreUnavailable)?;
    let generation = bindings
        .get(
            consumption["namespace"]
                .as_str()
                .expect("validated namespace"),
        )
        .ok_or(ReadEffectFailure::NamespaceUnbound)?;
    let mut effect = json!({"schema":"ailig.read-effect/0.1","consumption_sha256":consumption["consumption_sha256"],"operation":"namespace.read","namespace":consumption["namespace"],"generation":generation,"read_only":true});
    effect["effect_sha256"] =
        Value::String(canonical_hash(&effect).map_err(|_| ReadEffectFailure::InvalidRequest)?);
    validate("read-effect", &effect).map_err(|_| ReadEffectFailure::InvalidRequest)?;
    Ok(effect)
}
pub fn read_namespace_separated(
    store_root: impl AsRef<Path>,
    authorization_root: impl AsRef<Path>,
    consumption: &Value,
) -> Result<Value, String> {
    read_namespace_separated_typed(store_root, authorization_root, consumption)
        .map_err(|failure| failure.to_string())
}

pub fn read_namespace(root: impl AsRef<Path>, consumption: &Value) -> Result<Value, String> {
    let root = root.as_ref();
    read_namespace_separated(root, root, consumption)
}

pub fn read_namespace_with_context(
    context: &Value,
    resolver: &RootResolver,
    consumption: &Value,
) -> Result<Value, String> {
    let (store_root, authorization_root) = resolver.resolve(context)?;
    read_namespace_separated(store_root, authorization_root, consumption)
}

pub fn read_namespace_outcome(
    context: &Value,
    resolver: &RootResolver,
    consumption: &Value,
) -> Result<Value, String> {
    let request_sha256 = canonical_hash(consumption)?;
    let effect = resolver
        .resolve(context)
        .map_err(|_| ReadEffectFailure::InvalidContext)
        .and_then(|(store, authorization)| {
            read_namespace_separated_typed(store, authorization, consumption)
        });
    let mut outcome = match effect {
        Ok(effect) => {
            json!({"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":request_sha256,"status":"ok","effect":effect,"error":null})
        }
        Err(failure) => {
            let (code, retryable) = (failure.code(), failure.retryable());
            json!({"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":request_sha256,"status":"error","effect":null,"error":{"code":code,"retryable":retryable}})
        }
    };
    outcome["outcome_sha256"] = Value::String(canonical_hash(&outcome)?);
    validate("effect-outcome", &outcome)?;
    Ok(outcome)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{AuthorizationJournal, TicketConsumer, compile_g_bundle};
    use std::{
        collections::BTreeMap,
        time::{SystemTime, UNIX_EPOCH},
    };
    #[test]
    fn reads_verified_binding_only() {
        let root = std::env::temp_dir().join(format!(
            "ailig-read-{}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let store_root = root.join("store");
        let authorization_root = root.join("authorization");
        let store = ContentStore::new(&store_root).unwrap();
        let bundle = compile_g_bundle(
            "ailig 0.1\nmodule test.read\nprofile pure\nlet value:i64 = 1\nreturn value\n",
            "read.ailig",
        )
        .unwrap();
        let id = store.publish(&bundle).unwrap();
        store.bind_namespace("games.pokemon", &id).unwrap();
        let decision: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/allowed.authorization-decision.json"
        ))
        .unwrap();
        let ticket = AuthorizationJournal::new(&authorization_root)
            .unwrap()
            .record(&decision, 1_700_000_110, 60)
            .unwrap()["ticket"]
            .clone();
        let principal = ticket["principal"].as_str().unwrap();
        let consumed = TicketConsumer::new(&authorization_root)
            .unwrap()
            .consume(
                &ticket,
                1_700_000_120,
                principal,
                "games.pokemon",
                "namespace.read",
            )
            .unwrap();
        assert_eq!(
            read_namespace_separated(&store_root, &authorization_root, &consumed).unwrap()["generation"],
            id
        );
        let context: Value = serde_json::from_str(include_str!(
            "../../corpus/positive/basic.effect-context.json"
        ))
        .unwrap();
        let resolver = RootResolver::new(BTreeMap::from([
            ("store.main".into(), store_root.clone()),
            ("auth.main".into(), authorization_root.clone()),
        ]))
        .unwrap();
        assert_eq!(
            read_namespace_with_context(&context, &resolver, &consumed).unwrap()["generation"],
            id
        );
        let outcome = read_namespace_outcome(&context, &resolver, &consumed).unwrap();
        assert_eq!(outcome["status"], "ok");
        let mut changed = consumed.clone();
        changed["namespace"] = Value::String("games.missing".into());
        let failure = read_namespace_outcome(&context, &resolver, &changed).unwrap();
        assert_eq!(failure["error"]["code"], "invalid_request");
        assert_eq!(failure["error"]["retryable"], false);
        assert!(read_namespace_separated(&store_root, &store_root, &consumed).is_err());
        fs::remove_dir_all(root).unwrap();
    }
}
