from __future__ import annotations
import hashlib,subprocess,tempfile,unittest
from pathlib import Path
from ailig.ed25519 import BASE,L,Q,_multiply
from ailig.mutation_recovery_simulation_attestation import build_mutation_recovery_simulation_attestation
from ailig.mutation_recovery_simulation_audit import audit_mutation_recovery_simulation_receipts
from ailig.validator import ValidationError,canonical_bytes

RUST_MANIFEST=Path(__file__).parents[1]/"validator-rs"/"Cargo.toml"
SEED=bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
def encode(point):
 x,y=point;value=y|((x&1)<<255);return value.to_bytes(32,"little")
def sign(message):
 digest=hashlib.sha512(SEED).digest();scalar=int.from_bytes(digest[:32],"little");scalar&=(1<<254)-8;scalar|=1<<254;public=encode(_multiply(BASE,scalar));nonce=int.from_bytes(hashlib.sha512(digest[32:]+message).digest(),"little")%L;encoded_r=encode(_multiply(BASE,nonce));challenge=int.from_bytes(hashlib.sha512(encoded_r+public+message).digest(),"little")%L;return public,encoded_r+((nonce+challenge*scalar)%L).to_bytes(32,"little")
class MutationRecoverySimulationAttestationTests(unittest.TestCase):
 def test_optional_external_signature_validates_in_python_and_rust(self):
  audit=audit_mutation_recovery_simulation_receipts("0"*64,[]);signed={"schema":"ailig.mutation-recovery-simulation-attestation/0.1","audit":audit,"algorithm":"ed25519","public_key":"d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a","read_only":True};public,signature=sign(canonical_bytes(signed));self.assertEqual(signed["public_key"],public.hex());attestation=build_mutation_recovery_simulation_attestation(audit,public.hex(),signature.hex())
  with tempfile.TemporaryDirectory(prefix="ailig-attestation-") as root:
   path=Path(root)/"attestation.json";path.write_bytes(canonical_bytes(attestation));rust=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","mutation-recovery-simulation-attestation",str(path)],check=True,capture_output=True);self.assertIn(b'"valid":true',rust.stdout)
  altered=dict(attestation);altered["signature"]="0"*128
  with self.assertRaisesRegex(ValidationError,"verification failed"):from_validation(altered)
def from_validation(value):
 from ailig.validator import validate_mutation_recovery_simulation_attestation
 return validate_mutation_recovery_simulation_attestation(value)
