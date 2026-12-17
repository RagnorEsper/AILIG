//! Optional operator-signed admission and independent runtime attestation.
use super::{
    Grant, Journal, Provider, Session, Stop, identity, ioerr, load, persist, session_path,
};
use crate::{Result, canonical_hash};
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use serde_json::{Value as V, json};
use sha2::{Digest, Sha256};
use std::{
    fs::File,
    io::Read,
    thread::{Scope, ScopedJoinHandle},
    time::{SystemTime, UNIX_EPOCH},
};

pub(super) fn now() -> Result<u64> {
    Ok(SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| "invalid host time")?
        .as_secs())
}
pub(super) fn window(manifest: &V, at: u64) -> Result<()> {
    let start = manifest["issued"].as_u64().ok_or("issued")?;
    let end = manifest["expires"].as_u64().ok_or("expires")?;
    if start > at || at >= end || end - start > 300 {
        return Err("approval outside validity interval".into());
    }
    Ok(())
}
fn scope(g: &Grant) -> Result<V> {
    let resource = match &g.provider {
        Provider::Clock(auth) => auth.flow_scope()?,
        Provider::Read(auth) => auth.flow_scope()?,
        Provider::Create {
            store,
            approval,
            session,
            nonce,
            ..
        } => json!({
            "intent":approval.intent_sha256(),"session":session,"nonce":nonce,
            "root":store.roots.0.to_str().ok_or("invalid output path")?,
            "state":store.roots.1.to_str().ok_or("invalid state path")?}),
        Provider::Process(Some((exe, args, cwd))) => {
            let mut file = File::open(exe).map_err(ioerr)?;
            let meta = file.metadata().map_err(ioerr)?;
            if !meta.is_file() || meta.len() > 268435456 {
                return Err("executable size or type".into());
            }
            let mut hash = Sha256::new();
            let size = std::io::copy(&mut (&mut file).take(268435457), &mut hash).map_err(ioerr)?;
            if size != meta.len() {
                return Err("executable changed".into());
            }
            json!({"exe":exe.to_str().ok_or("invalid executable path")?,
                   "sha256":format!("{:x}",hash.finalize()),"args":args,
                   "cwd":cwd.to_str().ok_or("invalid working directory")?})
        }
        Provider::Network(Some(stream)) => {
            let peer = stream.peer_addr().map_err(ioerr)?;
            let local = stream.local_addr().map_err(ioerr)?;
            if !peer.ip().is_loopback() || !local.ip().is_loopback() {
                return Err("signed TCP requires loopback".into());
            }
            json!({"peer":peer.to_string(),"local":local.to_string()})
        }
        _ => return Err("resource already consumed".into()),
    };
    Ok(json!({"kind":g.kind,"binding_sha256":g.hash,"resource":resource}))
}
pub(super) fn admit(manifest: &V, name: &str, g: &Grant) -> Result<()> {
    window(manifest, now()?)?;
    if matches!(
        &g.provider,
        Provider::Process(Some(_)) | Provider::Network(Some(_))
    ) && scope(g)? != manifest["grants"][name]
    {
        return Err("resource changed after approval".into());
    }
    Ok(())
}

/// Only the embedding operator chooses these trust roots. Never read them from a guest.
#[derive(Clone, Copy)]
pub struct Policy {
    pub operator: VerifyingKey,
    pub runtime: VerifyingKey,
    pub deployment: [u8; 32],
}
impl Policy {
    fn check(&self) -> Result<()> {
        if self.operator == self.runtime || self.operator.is_weak() || self.runtime.is_weak() {
            return Err("independent operator and runtime keys required".into());
        }
        Ok(())
    }
    fn policy_hash(&self) -> Result<String> {
        self.check()?;
        identity(
            &json!({"schema":"ailig.flow-trust/0.5","deployment":self.deployment,
            "operator":self.operator.to_bytes(),"runtime":self.runtime.to_bytes()}),
        )
    }
    pub fn initialize(&self, path: &std::path::Path, quota: u32) -> Result<Journal> {
        Journal::new_store(path, quota, Some(self.policy_hash()?))
    }
    fn require(&self, journal: &Journal) -> Result<()> {
        if journal.policy.as_ref() != Some(&self.policy_hash()?) {
            return Err("wrong journal policy".into());
        }
        Ok(())
    }
    /// Preview for an external signer. Sign the ASCII hash from identity(manifest).
    pub fn preview(&self, session: &Session<'_>, issued: u64, expires: u64) -> Result<V> {
        self.require(session.journal)?;
        let mut grants = serde_json::Map::new();
        for (name, g) in &session.grants {
            grants.insert(name.clone(), scope(g)?);
        }
        let manifest = json!({"schema":"ailig.flow-approval/0.5","deployment":self.deployment,
            "operator":self.operator.to_bytes(),"runtime":self.runtime.to_bytes(),
            "session":session.id,"program_sha256":session.approved_sha256,
            "quota":session.journal.quota,"journal":session.journal.root.to_str().ok_or("invalid journal")?,
            "timeout_ns":u64::try_from(session.timeout.as_nanos()).map_err(|_|"timeout")?,
            "issued":issued,"expires":expires,"grants":grants});
        window(&manifest, issued)?;
        Ok(manifest)
    }

    /// Persist an authenticated decision before dispatch, then seal the verified transcript.
    pub fn execute(
        &self,
        session: Session<'_>,
        source: &str,
        bindings: &V,
        approval: &V,
        signer: &SigningKey,
    ) -> Result<V> {
        if signer.verifying_key() != self.runtime {
            return Err("unexpected runtime signer".into());
        }
        let manifest = &approval["manifest"];
        let expected = self.preview(
            &session,
            manifest["issued"].as_u64().ok_or("issued")?,
            manifest["expires"].as_u64().ok_or("expires")?,
        )?;
        if expected != *manifest {
            return Err("approval scope mismatch".into());
        }
        verify(&self.operator, approval)?;
        let admitted = now()?;
        window(manifest, admitted)?;
        let (journal, id) = (session.journal, session.id);
        let r = session.dispatch(source, bindings, Some(approval))?;
        if r != journal.replay(id, source, bindings)? {
            return Err("journal differs after dispatch".into());
        }
        let evidence = completion(approval, &r, admitted, &journal.recover(id)?)?;
        let signature = signer.sign(identity(&evidence)?.as_bytes());
        persist(
            &session_path(&journal.root, id)?.join("completion"),
            &signed(evidence, signature),
        )?;
        Ok(r)
    }

    /// Offline audit does not renew approval, repeat an effect or require a private key.
    pub fn audit(&self, journal: &Journal, id: &str, source: &str, bindings: &V) -> Result<V> {
        self.require(journal)?;
        let dir = session_path(&journal.root, id)?;
        let approval = load(&dir.join("approval"))?;
        let seal = load(&dir.join("completion"))?;
        verify(&self.operator, &approval)?;
        verify(&self.runtime, &seal)?;
        let manifest = &approval["manifest"];
        let admitted = seal["manifest"]["admitted"]
            .as_u64()
            .ok_or("admission time")?;
        window(manifest, admitted)?;
        let r = journal.replay(id, source, bindings)?;
        if manifest["schema"] != "ailig.flow-approval/0.5"
            || manifest["session"] != id
            || manifest["program_sha256"] != r["program_sha256"]
            || manifest["deployment"] != json!(self.deployment)
            || manifest["operator"] != json!(self.operator.to_bytes())
            || manifest["runtime"] != json!(self.runtime.to_bytes())
            || manifest["journal"] != journal.root.to_str().ok_or("invalid journal")?
            || manifest["quota"] != journal.quota
            || seal["manifest"] != completion(&approval, &r, admitted, &journal.recover(id)?)?
        {
            return Err("attestation mismatch".into());
        }
        Ok(r)
    }
}
fn completion(approval: &V, r: &V, admitted: u64, trace: &V) -> Result<V> {
    Ok(
        json!({"schema":"ailig.flow-completion/0.5","admitted":admitted,
        "approval_sha256":canonical_hash(approval)?,"receipt_sha256":identity(r)?,"journal_sha256":identity(trace)?}),
    )
}
pub fn signed(manifest: V, signature: Signature) -> V {
    json!({"manifest":manifest,"signature":signature.to_bytes().to_vec()})
}
fn verify(key: &VerifyingKey, record: &V) -> Result<()> {
    if record
        .as_object()
        .is_none_or(|m| m.len() != 2 || !m.contains_key("manifest"))
    {
        return Err("signature envelope".into());
    }
    let bytes: Vec<u8> =
        serde_json::from_value(record["signature"].clone()).map_err(|_| "signature bytes")?;
    let sig = Signature::from_slice(&bytes).map_err(|_| "signature size")?;
    key.verify_strict(identity(&record["manifest"])?.as_bytes(), &sig)
        .map_err(|_| "invalid signature".into())
}

/// The worker owns the grants. Dropping an unfinished task requests cancellation.
pub struct Task<'s> {
    cancel: Stop,
    worker: Option<ScopedJoinHandle<'s, Result<V>>>,
}
impl<'s> Task<'s> {
    pub fn spawn<'env: 's>(
        scope: &'s Scope<'s, 'env>,
        policy: Policy,
        session: Session<'s>,
        source: &'s str,
        bindings: &'s V,
        approval: &'s V,
        signer: &'s SigningKey,
    ) -> Self {
        let cancel = session.stop.clone();
        let worker =
            scope.spawn(move || policy.execute(session, source, bindings, approval, signer));
        Self {
            cancel,
            worker: Some(worker),
        }
    }
    pub fn cancel(&self) {
        self.cancel.cancel()
    }
    pub fn is_finished(&self) -> bool {
        self.worker.as_ref().is_none_or(|w| w.is_finished())
    }
    pub fn join(mut self) -> Result<V> {
        self.worker
            .take()
            .ok_or("missing worker")?
            .join()
            .map_err(|_| "host worker panicked")?
    }
}
impl Drop for Task<'_> {
    fn drop(&mut self) {
        if !self.is_finished() {
            self.cancel()
        }
    }
}
