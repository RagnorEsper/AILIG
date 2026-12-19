"""Threshold Ed25519 trust policy for structured package releases 0.4."""
from __future__ import annotations
import re
from typing import Any
from ailig.memory_json_0_4 import equal
from ailig.ed25519 import verify
from ailig.structured_dependency_solver_0_4 import validate_structured_package_release_0_4
from ailig.validator import canonical_bytes,canonical_hash
HEX=re.compile(r"^[0-9a-f]+$")
def _hex(value:Any,size:int,label:str)->bytes:
 if not isinstance(value,str) or len(value)!=size*2 or HEX.fullmatch(value) is None:raise ValueError(f"invalid {label}")
 return bytes.fromhex(value)
def build_structured_release_trust_policy_0_4(policy_id:str,trusted_public_keys:list[str],threshold:int)->dict[str,Any]:
 if not isinstance(policy_id,str) or not policy_id:raise ValueError("invalid policy id")
 if not isinstance(trusted_public_keys,list):raise ValueError("trusted keys must be array")
 for key in trusted_public_keys:_hex(key,32,"trusted public key")
 if trusted_public_keys!=sorted(set(trusted_public_keys)):raise ValueError("trusted keys must be unique and sorted")
 if not isinstance(threshold,int) or isinstance(threshold,bool) or threshold<1 or threshold>len(trusted_public_keys):raise ValueError("invalid trust threshold")
 unsigned={"schema":"ailig.structured-release-trust-policy/0.4","policy_id":policy_id,"trusted_public_keys":trusted_public_keys,"threshold":threshold,"read_only":True};return {**unsigned,"policy_sha256":canonical_hash(unsigned)}
def validate_structured_release_trust_policy_0_4(value:Any)->dict[str,Any]:
 if not isinstance(value,dict) or not equal(build_structured_release_trust_policy_0_4(value.get("policy_id"),value.get("trusted_public_keys"),value.get("threshold")), value):raise ValueError("structured release trust policy mismatch")
 return value
def build_structured_release_attestation_0_4(release:Any,signatures:list[dict[str,str]])->dict[str,Any]:
 release=validate_structured_package_release_0_4(release)
 if not isinstance(signatures,list) or any(not isinstance(v,dict) or set(v)!={"public_key","signature"} for v in signatures):raise ValueError("invalid release signatures")
 keys=[]
 for item in signatures:_hex(item["public_key"],32,"public key");_hex(item["signature"],64,"signature");keys.append(item["public_key"])
 if keys!=sorted(set(keys)):raise ValueError("signatures must be unique and sorted by public key")
 unsigned={"schema":"ailig.structured-release-attestation/0.4","release":release,"signatures":signatures,"read_only":True};return {**unsigned,"attestation_sha256":canonical_hash(unsigned)}
def evaluate_structured_release_trust_0_4(attestation:Any,policy:Any)->dict[str,Any]:
 policy=validate_structured_release_trust_policy_0_4(policy)
 if not isinstance(attestation,dict):raise ValueError("attestation must be object")
 expected=build_structured_release_attestation_0_4(attestation.get("release"),attestation.get("signatures"))
 if not equal(expected, attestation):raise ValueError("structured release attestation mismatch")
 attestation=expected
 message=canonical_bytes(attestation["release"]);trusted=set(policy["trusted_public_keys"]);valid=[]
 for item in attestation["signatures"]:
  if item["public_key"] in trusted and verify(bytes.fromhex(item["public_key"]),message,bytes.fromhex(item["signature"])):valid.append(item["public_key"])
 accepted=len(valid)>=policy["threshold"]
 unsigned={"schema":"ailig.structured-release-trust-evaluation/0.4","policy_sha256":policy["policy_sha256"],"attestation_sha256":attestation["attestation_sha256"],"release_sha256":attestation["release"]["release_sha256"],"valid_trusted_keys":valid,"required":policy["threshold"],"accepted":accepted,"read_only":True};return {**unsigned,"evaluation_sha256":canonical_hash(unsigned)}
def build_trusted_structured_release_registry_0_4(attestations:list[dict[str,Any]],policy:Any)->dict[str,Any]:
 policy=validate_structured_release_trust_policy_0_4(policy)
 if not isinstance(attestations,list):raise ValueError("attestations must be array")
 pairs=[]
 for attestation in attestations:
  evaluation=evaluate_structured_release_trust_0_4(attestation,policy)
  if not evaluation["accepted"]:raise ValueError(f'untrusted package release: {evaluation["release_sha256"]}')
  pairs.append((attestation["release"],evaluation,attestation))
 pairs.sort(key=lambda pair:(pair[0]["name"],tuple(map(int,pair[0]["version"].split(".")))))
 identities=[(release["name"],release["version"]) for release,_,_ in pairs]
 if len(identities)!=len(set(identities)):raise ValueError("duplicate trusted package release")
 releases=[release for release,_,_ in pairs];evaluations=sorted([evaluation for _,evaluation,_ in pairs],key=lambda item:item["release_sha256"]);ordered_attestations=sorted([attestation for _,_,attestation in pairs],key=lambda item:item["release"]["release_sha256"])
 unsigned={"schema":"ailig.trusted-structured-release-registry/0.4","policy_sha256":policy["policy_sha256"],"releases":releases,"attestations":ordered_attestations,"evaluations":evaluations,"read_only":True};return {**unsigned,"registry_sha256":canonical_hash(unsigned)}
def validate_trusted_structured_release_registry_0_4(value:Any,policy:Any)->dict[str,Any]:
 if not isinstance(value,dict):raise ValueError("trusted registry must be object")
 expected=build_trusted_structured_release_registry_0_4(value.get("attestations"),policy)
 if not equal(expected, value):raise ValueError("trusted structured release registry mismatch")
 return value
def structured_release_trust_transition_statement_0_4(previous_policy:Any,next_policy:Any,revoked_public_keys:list[str])->dict[str,Any]:
 previous_policy=validate_structured_release_trust_policy_0_4(previous_policy);next_policy=validate_structured_release_trust_policy_0_4(next_policy)
 if previous_policy["policy_id"]!=next_policy["policy_id"]:raise ValueError("trust policy id cannot change")
 if not isinstance(revoked_public_keys,list):raise ValueError("revoked keys must be array")
 for key in revoked_public_keys:_hex(key,32,"revoked public key")
 if revoked_public_keys!=sorted(set(revoked_public_keys)):raise ValueError("revoked keys must be unique and sorted")
 if not set(revoked_public_keys).issubset(previous_policy["trusted_public_keys"]):raise ValueError("cannot revoke unknown key")
 if set(revoked_public_keys)&set(next_policy["trusted_public_keys"]):raise ValueError("revoked key remains trusted")
 return {"schema":"ailig.structured-release-trust-transition-statement/0.4","previous_policy_sha256":previous_policy["policy_sha256"],"next_policy":next_policy,"revoked_public_keys":revoked_public_keys,"read_only":True}
def build_structured_release_trust_transition_0_4(previous_policy:Any,next_policy:Any,revoked_public_keys:list[str],signatures:list[dict[str,str]])->dict[str,Any]:
 statement=structured_release_trust_transition_statement_0_4(previous_policy,next_policy,revoked_public_keys);previous_policy=validate_structured_release_trust_policy_0_4(previous_policy)
 if not isinstance(signatures,list) or any(not isinstance(v,dict) or set(v)!={"public_key","signature"} for v in signatures):raise ValueError("invalid transition signatures")
 keys=[]
 for item in signatures:_hex(item["public_key"],32,"public key");_hex(item["signature"],64,"signature");keys.append(item["public_key"])
 if keys!=sorted(set(keys)):raise ValueError("transition signatures must be unique and sorted")
 message=canonical_bytes(statement);trusted=set(previous_policy["trusted_public_keys"]);valid=[item["public_key"] for item in signatures if item["public_key"] in trusted and verify(bytes.fromhex(item["public_key"]),message,bytes.fromhex(item["signature"]))]
 if len(valid)<previous_policy["threshold"]:raise ValueError("trust transition lacks previous-policy quorum")
 unsigned={"schema":"ailig.structured-release-trust-transition/0.4","statement":statement,"signatures":signatures,"valid_previous_keys":valid,"authorized":True,"read_only":True};return {**unsigned,"transition_sha256":canonical_hash(unsigned)}
def validate_structured_release_trust_transition_0_4(value:Any,previous_policy:Any)->dict[str,Any]:
 if not isinstance(value,dict):raise ValueError("trust transition must be object")
 statement=value.get("statement",{});expected=build_structured_release_trust_transition_0_4(previous_policy,statement.get("next_policy"),statement.get("revoked_public_keys"),value.get("signatures"))
 if not equal(expected, value):raise ValueError("structured release trust transition mismatch")
 return value
