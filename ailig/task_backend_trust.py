"""Explicit backend-key trust policy and pure attestation evaluation."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_task_backend_start_attestation,validate_task_backend_trust_evaluation,validate_task_backend_trust_policy
def build_task_backend_trust_policy(*,policy_id:str,executor_id:str,trusted_public_keys:list[str])->dict[str,Any]:
 keys=sorted(trusted_public_keys)
 if keys!=trusted_public_keys or len(keys)!=len(set(keys)):raise ValueError("trusted backend keys must be unique and sorted")
 unsigned={"schema":"ailig.task-backend-trust-policy/0.1","policy_id":policy_id,"executor_id":executor_id,"trusted_public_keys":keys,"read_only":True}
 return validate_task_backend_trust_policy({**unsigned,"policy_sha256":canonical_hash(unsigned)})
def evaluate_task_backend_attestation(policy:dict[str,Any],attestation:dict[str,Any])->dict[str,Any]:
 policy=validate_task_backend_trust_policy(policy);attestation=validate_task_backend_start_attestation(attestation);executor_matches=attestation["evidence"]["executor_id"]==policy["executor_id"];key_trusted=attestation["public_key"] in policy["trusted_public_keys"];trusted=executor_matches and key_trusted
 reason="trusted-key" if trusted else ("executor-mismatch" if not executor_matches else "untrusted-key")
 unsigned={"schema":"ailig.task-backend-trust-evaluation/0.1","policy_sha256":policy["policy_sha256"],"attestation_sha256":attestation["attestation_sha256"],"executor_id":attestation["evidence"]["executor_id"],"public_key":attestation["public_key"],"status":"trusted" if trusted else "untrusted","reason":reason,"read_only":True}
 return validate_task_backend_trust_evaluation({**unsigned,"evaluation_sha256":canonical_hash(unsigned)})
