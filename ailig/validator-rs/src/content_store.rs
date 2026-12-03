//! Transactional content-addressed storage for verified compilation bundles.

use fs2::FileExt;
use serde_json::{Value, json};
use std::{
    error::Error,
    fmt::{Display, Formatter},
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};

use crate::validator::validate_namespace_policy;
use crate::{
    CompilationBundleReceipt, canonical_hash, validate_compilation_bundle,
    validate_store_quota_evaluation, validate_store_recovery_plan, validate_store_usage,
};

static TEMPORARY_SEQUENCE: AtomicU64 = AtomicU64::new(0);
const DEFAULT_MAX_OBJECT_BYTES: usize = 16 * 1024 * 1024;
const DEFAULT_MAX_TRANSACTION_BYTES: usize = 32 * 1024 * 1024;

#[derive(Debug)]
pub struct StoreError(String);

impl StoreError {
    pub(crate) fn new(message: impl Into<String>) -> Self {
        Self(message.into())
    }
}

impl Display for StoreError {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl Error for StoreError {}

impl From<std::io::Error> for StoreError {
    fn from(error: std::io::Error) -> Self {
        Self::new(error.to_string())
    }
}

impl From<serde_json::Error> for StoreError {
    fn from(error: serde_json::Error) -> Self {
        Self::new(error.to_string())
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct StoredCompilationBundle {
    pub schema: &'static str,
    pub module: Value,
    pub source_map: Value,
    pub manifest: Value,
    pub bundle_sha256: String,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RecoveryReport {
    pub generations_preserved: usize,
    pub temporary_files_removed: usize,
    pub orphan_objects_removed: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecoveryPlan {
    pub schema: &'static str,
    pub generations_preserved: Vec<String>,
    pub temporary_files: Vec<String>,
    pub orphan_objects: Vec<String>,
    pub plan_sha256: String,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StoreUsage {
    pub schema: &'static str,
    pub generations: u64,
    pub objects: u64,
    pub object_bytes: u64,
    pub generation_bytes: u64,
    pub current_bundle: Option<String>,
    pub state_sha256: String,
    pub usage_sha256: String,
}

impl StoreUsage {
    pub fn as_value(&self) -> Value {
        json!({"schema": self.schema, "generations": self.generations, "objects": self.objects,
            "object_bytes": self.object_bytes, "generation_bytes": self.generation_bytes,
            "current_bundle": self.current_bundle, "state_sha256": self.state_sha256,
            "usage_sha256": self.usage_sha256})
    }
}

impl RecoveryPlan {
    pub fn as_value(&self) -> Value {
        json!({
            "schema": self.schema,
            "generations_preserved": self.generations_preserved,
            "temporary_files": self.temporary_files,
            "orphan_objects": self.orphan_objects,
            "plan_sha256": self.plan_sha256,
        })
    }
}

impl StoredCompilationBundle {
    pub fn as_value(&self) -> Value {
        json!({
            "schema": self.schema,
            "module": self.module,
            "source_map": self.source_map,
            "manifest": self.manifest,
            "bundle_sha256": self.bundle_sha256,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum PublicationBoundary {
    Module,
    SourceMap,
    Manifest,
    Generation,
    Current,
}

pub struct ContentStore {
    root: PathBuf,
    objects: PathBuf,
    generations: PathBuf,
    refs: PathBuf,
    max_object_bytes: usize,
    max_transaction_bytes: usize,
}

impl ContentStore {
    pub fn new(root: impl AsRef<Path>) -> Result<Self, StoreError> {
        let root = root.as_ref().to_path_buf();
        let store = Self {
            objects: root.join("objects"),
            generations: root.join("generations"),
            refs: root.join("refs"),
            max_object_bytes: DEFAULT_MAX_OBJECT_BYTES,
            max_transaction_bytes: DEFAULT_MAX_TRANSACTION_BYTES,
            root,
        };
        for directory in [&store.objects, &store.generations, &store.refs] {
            fs::create_dir_all(directory)?;
        }
        Ok(store)
    }

    pub fn with_limits(
        root: impl AsRef<Path>,
        max_object_bytes: usize,
        max_transaction_bytes: usize,
    ) -> Result<Self, StoreError> {
        if max_object_bytes == 0 || max_transaction_bytes == 0 {
            return Err(StoreError::new("store limits must be positive"));
        }
        let mut store = Self::new(root)?;
        store.max_object_bytes = max_object_bytes;
        store.max_transaction_bytes = max_transaction_bytes;
        Ok(store)
    }

    pub fn root(&self) -> &Path {
        &self.root
    }

    pub fn publish(&self, bundle: &CompilationBundleReceipt) -> Result<String, StoreError> {
        self.with_publication_lock(|| self.publish_locked_with_hook(bundle, |_| Ok(())))
    }

    pub fn load(&self, bundle_hash: &str) -> Result<StoredCompilationBundle, StoreError> {
        validate_identity(bundle_hash)?;
        let generation = read_json(&self.generations.join(format!("{bundle_hash}.json")))?;
        let object = generation
            .as_object()
            .ok_or_else(|| StoreError::new("invalid generation record"))?;
        if object.len() != 4
            || object.get("schema") != Some(&json!("ailig.generation/0.1"))
            || object.get("bundle_sha256") != Some(&json!(bundle_hash))
        {
            return Err(StoreError::new("invalid generation record"));
        }
        let module_hash = generation_identity(object, "module_sha256")?;
        let source_map_hash = generation_identity(object, "source_map_sha256")?;
        let module = self.read_object(module_hash)?;
        let source_map = self.read_object(source_map_hash)?;
        let manifest = self.read_object(bundle_hash)?;
        validate_compilation_bundle(&module, &source_map, &manifest, bundle_hash)
            .map_err(|error| StoreError::new(format!("generation verification failed: {error}")))?;
        Ok(StoredCompilationBundle {
            schema: "ailig.compilation-bundle/0.1",
            module,
            source_map,
            manifest,
            bundle_sha256: bundle_hash.to_owned(),
        })
    }

    pub fn current(&self) -> Result<Option<String>, StoreError> {
        let path = self.refs.join("current");
        if !path.exists() {
            return Ok(None);
        }
        let identity = fs::read_to_string(path)?.trim().to_owned();
        validate_identity(&identity)?;
        self.load(&identity)?;
        Ok(Some(identity))
    }

    pub fn rollback(&self, bundle_hash: &str) -> Result<String, StoreError> {
        self.with_publication_lock(|| {
            self.load(bundle_hash)?;
            atomic_write(
                &self.refs.join("current"),
                format!("{bundle_hash}\n").as_bytes(),
            )?;
            Ok(bundle_hash.to_owned())
        })
    }

    pub fn bind_namespace(&self, name: &str, bundle_hash: &str) -> Result<String, StoreError> {
        validate_namespace(name)?;
        self.with_publication_lock(|| {
            self.load(bundle_hash)?;
            let mut namespaces = self.read_namespaces()?;
            namespaces.insert(name.to_owned(), bundle_hash.to_owned());
            atomic_write(
                &self.refs.join("namespaces.json"),
                &canonical_bytes(&json!(namespaces))?,
            )?;
            Ok(bundle_hash.to_owned())
        })
    }

    pub fn namespaces(&self) -> Result<std::collections::BTreeMap<String, String>, StoreError> {
        self.read_namespaces()
    }

    fn read_namespaces(&self) -> Result<std::collections::BTreeMap<String, String>, StoreError> {
        let path = self.refs.join("namespaces.json");
        if !path.exists() {
            return Ok(Default::default());
        }
        let value = read_json(&path)?;
        let object = value
            .as_object()
            .ok_or_else(|| StoreError::new("invalid namespace registry"))?;
        let mut result = std::collections::BTreeMap::new();
        for (name, value) in object {
            validate_namespace(name)?;
            let identity = value
                .as_str()
                .ok_or_else(|| StoreError::new("invalid namespace registry"))?;
            self.load(identity)?;
            result.insert(name.clone(), identity.to_owned());
        }
        Ok(result)
    }

    pub fn set_namespace_policy(&self, policy: &Value) -> Result<String, StoreError> {
        validate_namespace_policy(policy).map_err(StoreError::new)?;
        let namespace = policy["namespace"].as_str().expect("validated");
        self.with_publication_lock(|| {
            if !self.read_namespaces()?.contains_key(namespace) {
                return Err(StoreError::new("namespace policy target does not exist"));
            }
            let mut policies = self.read_namespace_policies()?;
            policies.insert(namespace.to_owned(), policy.clone());
            atomic_write(
                &self.refs.join("namespace-policies.json"),
                &canonical_bytes(&json!(policies))?,
            )?;
            Ok(policy["policy_sha256"]
                .as_str()
                .expect("validated")
                .to_owned())
        })
    }

    pub fn namespace_policies(
        &self,
    ) -> Result<std::collections::BTreeMap<String, Value>, StoreError> {
        self.read_namespace_policies()
    }

    fn read_namespace_policies(
        &self,
    ) -> Result<std::collections::BTreeMap<String, Value>, StoreError> {
        let path = self.refs.join("namespace-policies.json");
        if !path.exists() {
            return Ok(Default::default());
        }
        let value = read_json(&path)?;
        let object = value
            .as_object()
            .ok_or_else(|| StoreError::new("invalid namespace policy registry"))?;
        let namespaces = self.read_namespaces()?;
        let mut result = std::collections::BTreeMap::new();
        for (namespace, policy) in object {
            if !namespaces.contains_key(namespace) {
                return Err(StoreError::new("invalid namespace policy registry"));
            }
            validate_namespace_policy(policy).map_err(StoreError::new)?;
            if policy["namespace"] != namespace.as_str() {
                return Err(StoreError::new("invalid namespace policy registry"));
            }
            result.insert(namespace.clone(), policy.clone());
        }
        Ok(result)
    }

    pub fn audit(&self) -> Result<RecoveryPlan, StoreError> {
        self.with_publication_lock(|| self.audit_locked())
    }

    fn audit_locked(&self) -> Result<RecoveryPlan, StoreError> {
        let mut referenced = std::collections::BTreeSet::new();
        let mut generations_preserved = Vec::new();
        for path in sorted_files(&self.generations)? {
            let name = file_name(&path)?;
            if name.starts_with('.')
                || path.extension().and_then(|value| value.to_str()) != Some("json")
            {
                continue;
            }
            let identity = path
                .file_stem()
                .and_then(|value| value.to_str())
                .ok_or_else(|| StoreError::new("invalid generation filename"))?;
            validate_identity(identity)?;
            let bundle = self.load(identity)?;
            generations_preserved.push(identity.to_owned());
            referenced.insert(identity.to_owned());
            referenced.insert(
                bundle.manifest["module_sha256"]
                    .as_str()
                    .ok_or_else(|| StoreError::new("invalid verified manifest"))?
                    .to_owned(),
            );
            referenced.insert(
                bundle.manifest["source_map_sha256"]
                    .as_str()
                    .ok_or_else(|| StoreError::new("invalid verified manifest"))?
                    .to_owned(),
            );
        }

        let mut temporary_files = Vec::new();
        for directory in [&self.objects, &self.generations, &self.refs] {
            for path in sorted_files(directory)? {
                if file_name(&path)?.starts_with('.') {
                    temporary_files.push(relative_store_path(&self.root, &path)?);
                }
            }
        }
        temporary_files.sort();
        let mut orphan_objects = Vec::new();
        for path in sorted_files(&self.objects)? {
            let name = file_name(&path)?;
            if name.starts_with('.')
                || path.extension().and_then(|value| value.to_str()) != Some("json")
            {
                continue;
            }
            let identity = path
                .file_stem()
                .and_then(|value| value.to_str())
                .ok_or_else(|| StoreError::new("invalid object filename"))?;
            validate_identity(identity)?;
            if !referenced.contains(identity) {
                self.read_object(identity)?;
                orphan_objects.push(identity.to_owned());
            }
        }

        let unsigned = json!({
            "schema": "ailig.store-recovery-plan/0.1",
            "generations_preserved": generations_preserved,
            "temporary_files": temporary_files,
            "orphan_objects": orphan_objects,
        });
        let plan_sha256 = canonical_hash(&unsigned).map_err(StoreError::new)?;
        let plan = RecoveryPlan {
            schema: "ailig.store-recovery-plan/0.1",
            generations_preserved,
            temporary_files,
            orphan_objects,
            plan_sha256,
        };
        validate_store_recovery_plan(&plan.as_value()).map_err(StoreError::new)?;
        Ok(plan)
    }

    pub fn recover(&self) -> Result<RecoveryReport, StoreError> {
        self.with_publication_lock(|| {
            let plan = self.audit_locked()?;
            let report = RecoveryReport {
                generations_preserved: plan.generations_preserved.len(),
                temporary_files_removed: plan.temporary_files.len(),
                orphan_objects_removed: plan.orphan_objects.len(),
            };
            for relative in plan.temporary_files {
                fs::remove_file(self.root.join(relative))?;
            }
            for identity in plan.orphan_objects {
                fs::remove_file(self.objects.join(format!("{identity}.json")))?;
            }
            Ok(report)
        })
    }

    pub fn account(&self) -> Result<StoreUsage, StoreError> {
        self.with_publication_lock(|| {
            let usage = self.measure_usage_locked()?;
            atomic_write(
                &self.refs.join("usage.json"),
                &canonical_bytes(&usage.as_value())?,
            )?;
            Ok(usage)
        })
    }

    fn measure_usage_locked(&self) -> Result<StoreUsage, StoreError> {
        self.audit_locked()?;
        let object_files = json_files(&self.objects)?;
        let generation_files = json_files(&self.generations)?;
        let current_bundle = self.current()?;
        let inventory = json!({"schema": "ailig.store-inventory/0.1",
            "objects": inventory_entries(&object_files)?,
            "generations": inventory_entries(&generation_files)?,
            "current_bundle": current_bundle, "namespaces": self.read_namespaces()?,
            "namespace_policies": self.read_namespace_policies()?});
        let unsigned = json!({"schema": "ailig.store-usage/0.1",
            "generations": generation_files.len(), "objects": object_files.len(),
            "object_bytes": total_bytes(&object_files)?,
            "generation_bytes": total_bytes(&generation_files)?,
            "current_bundle": current_bundle,
            "state_sha256": canonical_hash(&inventory).map_err(StoreError::new)?});
        let usage = StoreUsage {
            schema: "ailig.store-usage/0.1",
            generations: generation_files.len() as u64,
            objects: object_files.len() as u64,
            object_bytes: unsigned["object_bytes"].as_u64().expect("u64"),
            generation_bytes: unsigned["generation_bytes"].as_u64().expect("u64"),
            current_bundle,
            state_sha256: unsigned["state_sha256"].as_str().expect("hash").to_owned(),
            usage_sha256: canonical_hash(&unsigned).map_err(StoreError::new)?,
        };
        validate_store_usage(&usage.as_value()).map_err(StoreError::new)?;
        Ok(usage)
    }

    pub fn usage(&self) -> Result<Option<StoreUsage>, StoreError> {
        let path = self.refs.join("usage.json");
        if !path.exists() {
            return Ok(None);
        }
        let value = read_json(&path)?;
        validate_store_usage(&value).map_err(StoreError::new)?;
        Ok(Some(StoreUsage {
            schema: "ailig.store-usage/0.1",
            generations: value["generations"].as_u64().expect("validated"),
            objects: value["objects"].as_u64().expect("validated"),
            object_bytes: value["object_bytes"].as_u64().expect("validated"),
            generation_bytes: value["generation_bytes"].as_u64().expect("validated"),
            current_bundle: value["current_bundle"].as_str().map(str::to_owned),
            state_sha256: value["state_sha256"]
                .as_str()
                .expect("validated")
                .to_owned(),
            usage_sha256: value["usage_sha256"]
                .as_str()
                .expect("validated")
                .to_owned(),
        }))
    }

    pub fn usage_is_fresh(&self) -> Result<bool, StoreError> {
        self.with_publication_lock(|| {
            let Some(persisted) = self.usage()? else {
                return Ok(false);
            };
            Ok(persisted == self.measure_usage_locked()?)
        })
    }

    pub fn require_fresh_usage(&self) -> Result<StoreUsage, StoreError> {
        self.with_publication_lock(|| {
            let persisted = self
                .usage()?
                .ok_or_else(|| StoreError::new("usage snapshot is missing; run account()"))?;
            if persisted != self.measure_usage_locked()? {
                return Err(StoreError::new("usage snapshot is stale; run account()"));
            }
            Ok(persisted)
        })
    }

    pub fn evaluate_quota(
        &self,
        max_generations: u64,
        max_objects: u64,
        max_bytes: u64,
    ) -> Result<Value, StoreError> {
        self.evaluate_quota_scope("store", max_generations, max_objects, max_bytes)
    }

    pub fn evaluate_quota_scope(
        &self,
        scope: &str,
        max_generations: u64,
        max_objects: u64,
        max_bytes: u64,
    ) -> Result<Value, StoreError> {
        if !matches!(scope, "store" | "current") {
            return Err(StoreError::new("unsupported quota scope"));
        }
        let usage = self.require_fresh_usage()?;
        let (generations, objects, observed_bytes) = if scope == "store" {
            (
                usage.generations,
                usage.objects,
                usage
                    .object_bytes
                    .checked_add(usage.generation_bytes)
                    .ok_or_else(|| StoreError::new("quota byte count overflow"))?,
            )
        } else if let Some(current) = &usage.current_bundle {
            let bundle = self.load(current)?;
            let identities = [
                current.as_str(),
                bundle.manifest["module_sha256"].as_str().expect("valid"),
                bundle.manifest["source_map_sha256"]
                    .as_str()
                    .expect("valid"),
            ];
            let mut bytes = fs::metadata(self.generations.join(format!("{current}.json")))?.len();
            for identity in identities {
                bytes = bytes
                    .checked_add(fs::metadata(self.objects.join(format!("{identity}.json")))?.len())
                    .ok_or_else(|| StoreError::new("quota byte count overflow"))?;
            }
            (1, 3, bytes)
        } else {
            (0, 0, 0)
        };
        let mut violations = Vec::new();
        if generations > max_generations {
            violations.push("generations");
        }
        if objects > max_objects {
            violations.push("objects");
        }
        if observed_bytes > max_bytes {
            violations.push("bytes");
        }
        let unsigned = json!({
            "schema": "ailig.store-quota-evaluation/0.1", "scope": scope,
            "limits": {"max_generations": max_generations, "max_objects": max_objects, "max_bytes": max_bytes},
            "observed": {"generations": generations, "objects": objects, "bytes": observed_bytes},
            "usage_sha256": usage.usage_sha256, "allowed": violations.is_empty(),
            "violations": violations,
        });
        let evaluation_sha256 = canonical_hash(&unsigned).map_err(StoreError::new)?;
        let mut evaluation = unsigned.as_object().expect("object").clone();
        evaluation.insert("evaluation_sha256".into(), Value::String(evaluation_sha256));
        let receipt = Value::Object(evaluation);
        validate_store_quota_evaluation(&receipt).map_err(StoreError::new)?;
        Ok(receipt)
    }

    #[cfg(test)]
    fn publish_with_hook<F>(
        &self,
        bundle: &CompilationBundleReceipt,
        hook: F,
    ) -> Result<String, StoreError>
    where
        F: FnMut(PublicationBoundary) -> Result<(), StoreError>,
    {
        self.with_publication_lock(|| self.publish_locked_with_hook(bundle, hook))
    }

    fn publish_locked_with_hook<F>(
        &self,
        bundle: &CompilationBundleReceipt,
        mut hook: F,
    ) -> Result<String, StoreError>
    where
        F: FnMut(PublicationBoundary) -> Result<(), StoreError>,
    {
        let source_map = bundle.source_map.as_value();
        let manifest = bundle.manifest.as_value();
        validate_compilation_bundle(
            &bundle.module,
            &source_map,
            &manifest,
            &bundle.bundle_sha256,
        )
        .map_err(|error| StoreError::new(format!("invalid bundle: {error}")))?;

        let object_sizes = [
            canonical_bytes(&bundle.module)?.len(),
            canonical_bytes(&source_map)?.len(),
            canonical_bytes(&manifest)?.len(),
        ];
        if object_sizes
            .iter()
            .any(|size| *size > self.max_object_bytes)
        {
            return Err(StoreError::new("object exceeds store byte limit"));
        }
        if object_sizes.iter().sum::<usize>() > self.max_transaction_bytes {
            return Err(StoreError::new(
                "publication exceeds transaction byte limit",
            ));
        }

        let module_hash = self.store_object(&bundle.module)?;
        hook(PublicationBoundary::Module)?;
        let source_map_hash = self.store_object(&source_map)?;
        hook(PublicationBoundary::SourceMap)?;
        let manifest_hash = self.store_object(&manifest)?;
        hook(PublicationBoundary::Manifest)?;
        if manifest_hash != bundle.bundle_sha256 {
            return Err(StoreError::new(
                "bundle hash differs from manifest identity",
            ));
        }
        let generation = json!({
            "schema": "ailig.generation/0.1",
            "bundle_sha256": bundle.bundle_sha256,
            "module_sha256": module_hash,
            "source_map_sha256": source_map_hash,
        });
        atomic_write(
            &self
                .generations
                .join(format!("{}.json", bundle.bundle_sha256)),
            &canonical_bytes(&generation)?,
        )?;
        hook(PublicationBoundary::Generation)?;
        atomic_write(
            &self.refs.join("current"),
            format!("{}\n", bundle.bundle_sha256).as_bytes(),
        )?;
        hook(PublicationBoundary::Current)?;
        Ok(bundle.bundle_sha256.clone())
    }

    fn with_publication_lock<T>(
        &self,
        operation: impl FnOnce() -> Result<T, StoreError>,
    ) -> Result<T, StoreError> {
        let lock_path = self.root.join(".publish.lock");
        let lock = OpenOptions::new()
            .create(true)
            .truncate(false)
            .read(true)
            .write(true)
            .open(lock_path)?;
        FileExt::lock_exclusive(&lock)?;
        let result = operation();
        let unlock = FileExt::unlock(&lock).map_err(StoreError::from);
        match (result, unlock) {
            (Err(error), _) => Err(error),
            (Ok(_), Err(error)) => Err(error),
            (Ok(value), Ok(())) => Ok(value),
        }
    }

    fn store_object(&self, value: &Value) -> Result<String, StoreError> {
        let identity = canonical_hash(value).map_err(StoreError::new)?;
        let path = self.objects.join(format!("{identity}.json"));
        let bytes = canonical_bytes(value)?;
        if path.exists() {
            if fs::read(path)? != bytes {
                return Err(StoreError::new(format!(
                    "object collision or corruption: {identity}"
                )));
            }
        } else {
            atomic_write(&path, &bytes)?;
        }
        Ok(identity)
    }

    fn read_object(&self, identity: &str) -> Result<Value, StoreError> {
        validate_identity(identity)?;
        let value = read_json(&self.objects.join(format!("{identity}.json")))?;
        if canonical_hash(&value).map_err(StoreError::new)? != identity {
            return Err(StoreError::new(format!(
                "object identity mismatch: {identity}"
            )));
        }
        Ok(value)
    }
}

fn generation_identity<'a>(
    object: &'a serde_json::Map<String, Value>,
    field: &str,
) -> Result<&'a str, StoreError> {
    let identity = object
        .get(field)
        .and_then(Value::as_str)
        .ok_or_else(|| StoreError::new("invalid generation record"))?;
    validate_identity(identity)?;
    Ok(identity)
}

fn validate_identity(identity: &str) -> Result<(), StoreError> {
    if identity.len() != 64
        || !identity
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(StoreError::new("invalid content identity"));
    }
    Ok(())
}

fn validate_namespace(name: &str) -> Result<(), StoreError> {
    let valid = (1..=96).contains(&name.len())
        && name.as_bytes()[0].is_ascii_lowercase()
        && name.bytes().all(|byte| {
            byte.is_ascii_lowercase() || byte.is_ascii_digit() || matches!(byte, b'.' | b'_' | b'-')
        });
    if !valid {
        return Err(StoreError::new("invalid namespace"));
    }
    Ok(())
}

pub(crate) fn canonical_bytes(value: &Value) -> Result<Vec<u8>, StoreError> {
    canonical_hash(value).map_err(StoreError::new)?;
    serde_json::to_vec(value).map_err(StoreError::from)
}

fn read_json(path: &Path) -> Result<Value, StoreError> {
    let mut bytes = Vec::new();
    File::open(path)?.read_to_end(&mut bytes)?;
    serde_json::from_slice(&bytes).map_err(StoreError::from)
}

fn sorted_files(directory: &Path) -> Result<Vec<PathBuf>, StoreError> {
    let mut paths = fs::read_dir(directory)?
        .map(|entry| entry.map(|value| value.path()).map_err(StoreError::from))
        .collect::<Result<Vec<_>, _>>()?;
    paths.retain(|path| path.is_file());
    paths.sort();
    Ok(paths)
}

fn json_files(directory: &Path) -> Result<Vec<PathBuf>, StoreError> {
    Ok(sorted_files(directory)?
        .into_iter()
        .filter(|path| {
            path.extension().and_then(|v| v.to_str()) == Some("json")
                && !file_name(path).unwrap_or("").starts_with('.')
        })
        .collect())
}

fn total_bytes(paths: &[PathBuf]) -> Result<u64, StoreError> {
    paths.iter().try_fold(0u64, |total, path| {
        total
            .checked_add(fs::metadata(path)?.len())
            .ok_or_else(|| StoreError::new("store byte count overflow"))
    })
}

fn inventory_entries(paths: &[PathBuf]) -> Result<Vec<Value>, StoreError> {
    paths
        .iter()
        .map(|path| {
            let sha256 = path
                .file_stem()
                .and_then(|value| value.to_str())
                .ok_or_else(|| StoreError::new("invalid inventory filename"))?;
            Ok(json!({"sha256": sha256, "bytes": fs::metadata(path)?.len()}))
        })
        .collect()
}

fn file_name(path: &Path) -> Result<&str, StoreError> {
    path.file_name()
        .and_then(|value| value.to_str())
        .ok_or_else(|| StoreError::new("invalid store filename"))
}

fn relative_store_path(root: &Path, path: &Path) -> Result<String, StoreError> {
    let relative = path
        .strip_prefix(root)
        .map_err(|_| StoreError::new("store path escaped root"))?;
    relative
        .components()
        .map(|component| {
            component
                .as_os_str()
                .to_str()
                .ok_or_else(|| StoreError::new("invalid store path"))
        })
        .collect::<Result<Vec<_>, _>>()
        .map(|parts| parts.join("/"))
}

pub(crate) fn atomic_write(path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
    let parent = path
        .parent()
        .ok_or_else(|| StoreError::new("atomic target has no parent"))?;
    fs::create_dir_all(parent)?;
    let sequence = TEMPORARY_SEQUENCE.fetch_add(1, Ordering::Relaxed);
    let name = path
        .file_name()
        .and_then(|value| value.to_str())
        .ok_or_else(|| StoreError::new("atomic target has invalid name"))?;
    let temporary = parent.join(format!(".{name}.{}.{}", std::process::id(), sequence));
    let result = (|| {
        let mut file = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&temporary)?;
        file.write_all(bytes)?;
        file.sync_all()?;
        replace_file(&temporary, path)?;
        sync_parent(parent)?;
        Ok(())
    })();
    if result.is_err() {
        let _ = fs::remove_file(&temporary);
    }
    result
}

#[cfg(not(windows))]
fn replace_file(source: &Path, target: &Path) -> Result<(), StoreError> {
    fs::rename(source, target).map_err(StoreError::from)
}

#[cfg(windows)]
fn replace_file(source: &Path, target: &Path) -> Result<(), StoreError> {
    use std::os::windows::ffi::OsStrExt;
    use windows_sys::Win32::Storage::FileSystem::{
        MOVEFILE_REPLACE_EXISTING, MOVEFILE_WRITE_THROUGH, MoveFileExW,
    };

    let source = source
        .as_os_str()
        .encode_wide()
        .chain(Some(0))
        .collect::<Vec<_>>();
    let target = target
        .as_os_str()
        .encode_wide()
        .chain(Some(0))
        .collect::<Vec<_>>();
    // SAFETY: both buffers are NUL-terminated and remain alive for the duration of the call.
    let succeeded = unsafe {
        MoveFileExW(
            source.as_ptr(),
            target.as_ptr(),
            MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH,
        )
    };
    if succeeded == 0 {
        return Err(StoreError::from(std::io::Error::last_os_error()));
    }
    Ok(())
}

#[cfg(not(windows))]
fn sync_parent(parent: &Path) -> Result<(), StoreError> {
    File::open(parent)?.sync_all()?;
    Ok(())
}

#[cfg(windows)]
fn sync_parent(_parent: &Path) -> Result<(), StoreError> {
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::compile_g_bundle;
    use std::time::{SystemTime, UNIX_EPOCH};

    const SOURCE: &str =
        "ailig 0.1\nmodule tests.store\nprofile pure\nlet value:i32 = 42\nreturn value\n";

    struct TestDirectory(PathBuf);

    impl TestDirectory {
        fn new() -> Self {
            let nonce = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .expect("clock")
                .as_nanos();
            let path = std::env::temp_dir()
                .join(format!("ailig-rust-store-{}-{nonce}", std::process::id()));
            fs::create_dir_all(&path).expect("test directory");
            Self(path)
        }
    }

    impl Drop for TestDirectory {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn publish_load_and_rollback_are_verified() {
        let directory = TestDirectory::new();
        let store = ContentStore::new(&directory.0).expect("store");
        let first = compile_g_bundle(SOURCE, "first.ailig").expect("first");
        let second = compile_g_bundle(SOURCE, "second.ailig").expect("second");
        let first_id = store.publish(&first).expect("publish first");
        let second_id = store.publish(&second).expect("publish second");
        assert_eq!(store.current().expect("current"), Some(second_id));
        assert_eq!(store.load(&first_id).expect("load").module, first.module);
        store.rollback(&first_id).expect("rollback");
        assert_eq!(store.current().expect("current"), Some(first_id));
    }

    #[test]
    fn every_interruption_boundary_preserves_an_integral_generation() {
        let boundaries = [
            PublicationBoundary::Module,
            PublicationBoundary::SourceMap,
            PublicationBoundary::Manifest,
            PublicationBoundary::Generation,
            PublicationBoundary::Current,
        ];
        for interrupted_at in boundaries {
            let directory = TestDirectory::new();
            let store = ContentStore::new(&directory.0).expect("store");
            let old = compile_g_bundle(SOURCE, "old.ailig").expect("old");
            let new = compile_g_bundle(SOURCE, "new.ailig").expect("new");
            let old_id = store.publish(&old).expect("old publish");
            let result = store.publish_with_hook(&new, |boundary| {
                if boundary == interrupted_at {
                    Err(StoreError::new("simulated interruption"))
                } else {
                    Ok(())
                }
            });
            assert!(result.is_err());
            let current = store.current().expect("valid current").expect("identity");
            if interrupted_at == PublicationBoundary::Current {
                assert_eq!(current, new.bundle_sha256);
            } else {
                assert_eq!(current, old_id);
            }
            store.load(&current).expect("integral generation");
        }
    }

    #[test]
    fn traversal_and_corruption_are_rejected() {
        let directory = TestDirectory::new();
        let store = ContentStore::new(&directory.0).expect("store");
        assert!(store.rollback("../outside").is_err());
        let bundle = compile_g_bundle(SOURCE, "corrupt.ailig").expect("bundle");
        let identity = store.publish(&bundle).expect("publish");
        fs::write(
            store
                .objects
                .join(format!("{}.json", bundle.manifest.module_sha256)),
            b"{}",
        )
        .expect("corrupt object");
        assert!(store.load(&identity).is_err());
    }

    #[test]
    fn recovery_preserves_history_and_removes_only_verified_orphans() {
        let directory = TestDirectory::new();
        let store = ContentStore::new(&directory.0).expect("store");
        let first = compile_g_bundle(SOURCE, "history-one.ailig").expect("first");
        let second = compile_g_bundle(SOURCE, "history-two.ailig").expect("second");
        let first_id = store.publish(&first).expect("first publish");
        let second_id = store.publish(&second).expect("second publish");
        let orphan = json!({"schema": "test.orphan/0.1", "value": 7});
        let orphan_id = canonical_hash(&orphan).expect("orphan hash");
        fs::write(
            store.objects.join(format!("{orphan_id}.json")),
            canonical_bytes(&orphan).expect("orphan bytes"),
        )
        .expect("orphan write");
        fs::write(store.objects.join(".object.interrupted"), b"partial").expect("temporary write");

        let plan = store.audit().expect("audit");
        let unsigned = json!({
            "schema": plan.schema,
            "generations_preserved": plan.generations_preserved,
            "temporary_files": plan.temporary_files,
            "orphan_objects": plan.orphan_objects,
        });
        assert_eq!(
            canonical_hash(&unsigned).expect("plan hash"),
            plan.plan_sha256
        );

        assert_eq!(
            store.recover().expect("recover"),
            RecoveryReport {
                generations_preserved: 2,
                temporary_files_removed: 1,
                orphan_objects_removed: 1,
            }
        );
        assert_eq!(store.current().expect("current"), Some(second_id));
        assert_eq!(
            store.load(&first_id).expect("history").bundle_sha256,
            first_id
        );
        assert!(!store.objects.join(format!("{orphan_id}.json")).exists());
    }

    #[test]
    fn publication_limits_fail_before_object_writes() {
        let directory = TestDirectory::new();
        let store = ContentStore::with_limits(&directory.0, 1, 3).expect("limited store");
        let bundle = compile_g_bundle(SOURCE, "limited.ailig").expect("bundle");
        assert!(store.publish(&bundle).is_err());
        assert_eq!(store.current().expect("current"), None);
        assert!(sorted_files(&store.objects).expect("objects").is_empty());
    }

    #[test]
    fn usage_freshness_is_checked_without_overwriting_snapshot() {
        let directory = TestDirectory::new();
        let store = ContentStore::new(&directory.0).expect("store");
        let first = compile_g_bundle(SOURCE, "usage-one.ailig").expect("first");
        store.publish(&first).expect("publish first");
        let receipt = store.account().expect("account");
        assert!(store.usage_is_fresh().expect("fresh"));

        let second = compile_g_bundle(SOURCE, "usage-two.ailig").expect("second");
        store.publish(&second).expect("publish second");
        assert!(!store.usage_is_fresh().expect("stale"));
        assert_eq!(store.usage().expect("usage"), Some(receipt));
    }

    #[test]
    fn manual_usage_policy_gates_future_quota_operations() {
        let directory = TestDirectory::new();
        let store = ContentStore::new(&directory.0).expect("store");
        assert!(store.require_fresh_usage().is_err());
        let first = compile_g_bundle(SOURCE, "policy-one.ailig").expect("first");
        store.publish(&first).expect("publish first");
        let receipt = store.account().expect("account");
        assert_eq!(store.require_fresh_usage().expect("fresh"), receipt);
        let second = compile_g_bundle(SOURCE, "policy-two.ailig").expect("second");
        store.publish(&second).expect("publish second");
        assert!(store.require_fresh_usage().is_err());
        let refreshed = store.account().expect("refresh");
        assert_eq!(store.require_fresh_usage().expect("fresh"), refreshed);
    }

    #[test]
    fn quota_evaluation_is_non_destructive() {
        let directory = TestDirectory::new();
        let store = ContentStore::new(&directory.0).expect("store");
        let bundle = compile_g_bundle(SOURCE, "quota.ailig").expect("bundle");
        let current = store.publish(&bundle).expect("publish");
        let usage = store.account().expect("account");
        let allowed = store.evaluate_quota(1, 3, u64::MAX).expect("allowed");
        let denied = store.evaluate_quota(0, 2, 0).expect("denied");
        assert_eq!(allowed["allowed"], true);
        assert_eq!(
            denied["violations"],
            json!(["generations", "objects", "bytes"])
        );
        assert_eq!(store.usage().expect("usage"), Some(usage));
        assert_eq!(store.current().expect("current"), Some(current));
    }

    #[test]
    fn recovery_is_non_destructive_when_a_generation_is_invalid() {
        let directory = TestDirectory::new();
        let store = ContentStore::new(&directory.0).expect("store");
        let bundle = compile_g_bundle(SOURCE, "valid-history.ailig").expect("bundle");
        store.publish(&bundle).expect("publish");
        let temporary = store.objects.join(".must-survive-abort");
        fs::write(&temporary, b"partial").expect("temporary write");
        fs::write(
            store.generations.join(format!("{}.json", "f".repeat(64))),
            b"{}",
        )
        .expect("invalid generation");

        assert!(store.recover().is_err());
        assert!(temporary.exists());
        assert!(store.current().expect("current").is_some());
    }
}
