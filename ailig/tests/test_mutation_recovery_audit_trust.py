from __future__ import annotations
import subprocess,tempfile,unittest
from pathlib import Path
from ailig.mutation_recovery_audit_trust import build_mutation_recovery_audit_trust_policy,evaluate_mutation_recovery_audit_trust
from ailig.mutation_recovery_simulation_attestation import build_mutation_recovery_simulation_attestation
from ailig.mutation_recovery_simulation_audit import audit_mutation_recovery_simulation_receipts
from ailig.tests.test_mutation_recovery_simulation_attestation import sign
from ailig.validator import canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
class MutationRecoveryAuditTrustTests(unittest.TestCase):
 def attestation(self):
  audit=audit_mutation_recovery_simulation_receipts("0"*64,[]);public="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a";signed={"schema":"ailig.mutation-recovery-simulation-attestation/0.1","audit":audit,"algorithm":"ed25519","public_key":public,"read_only":True};actual,signature=sign(canonical_bytes(signed));self.assertEqual(public,actual.hex());return build_mutation_recovery_simulation_attestation(audit,public,signature.hex())
 def test_allowlisted_key_is_trusted_with_rust_parity(self):
  attestation=self.attestation();policy=build_mutation_recovery_audit_trust_policy("audit.local",[attestation["public_key"]]);evaluation=evaluate_mutation_recovery_audit_trust(policy,attestation);self.assertEqual(("trusted","key_allowlisted",True),(evaluation["status"],evaluation["reason"],evaluation["read_only"]))
  with tempfile.TemporaryDirectory(prefix="ailig-audit-trust-") as root:
   policy_path=Path(root)/"policy.json";attestation_path=Path(root)/"attestation.json";policy_path.write_bytes(canonical_bytes(policy));attestation_path.write_bytes(canonical_bytes(attestation));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","evaluate-mutation-recovery-audit-trust",str(policy_path),str(attestation_path)],check=True,capture_output=True);self.assertEqual(canonical_bytes(evaluation),rust.stdout.strip())
 def test_valid_signature_from_unknown_key_is_untrusted(self):
  attestation=self.attestation();policy=build_mutation_recovery_audit_trust_policy("audit.local",[]);evaluation=evaluate_mutation_recovery_audit_trust(policy,attestation);self.assertEqual(("untrusted","key_not_allowlisted"),(evaluation["status"],evaluation["reason"]));self.assertNotIn("principal",evaluation);self.assertNotIn("apply",evaluation)
