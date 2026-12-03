from __future__ import annotations
import json,subprocess,tempfile,unittest
from pathlib import Path
from ailig.authorization_journal import AuthorizationJournal
from ailig.content_store import ContentStore
from ailig.effect_context import RootResolver
from ailig.g_parser import compile_g_bundle
from ailig.read_effect import read_namespace,read_namespace_outcome,read_namespace_separated,read_namespace_with_context
from ailig.ticket_consumer import TicketConsumer
from ailig.validator import canonical_bytes, canonical_hash, load_json

FIXTURE=Path(__file__).resolve().parents[1]/"corpus"/"positive"/"allowed.authorization-decision.json"
CONTEXT_FIXTURE=Path(__file__).resolve().parents[1]/"corpus"/"positive"/"basic.effect-context.json"
RUST_MANIFEST=Path(__file__).resolve().parents[1]/"validator-rs"/"Cargo.toml"
SOURCE="ailig 0.1\nmodule test.read\nprofile pure\nlet value:i64 = 1\nreturn value\n"
class ReadEffectTests(unittest.TestCase):
 def test_reads_only_verified_binding(self):
  with tempfile.TemporaryDirectory(prefix="ailig-read-") as root:
   store=ContentStore(root); identity=store.publish(compile_g_bundle(SOURCE,source_name="read.ailig")); store.bind_namespace("games.pokemon",identity)
   decision=load_json(FIXTURE); ticket=AuthorizationJournal(root).record(decision,now=1700000110,ttl=60)["ticket"]
   consumed=TicketConsumer(root).consume(ticket,now=1700000120,principal=ticket["principal"],namespace=ticket["namespace"],capability=ticket["capability"])
   result=read_namespace(root,consumed); self.assertEqual(identity,result["generation"]); self.assertTrue(result["read_only"])

 def test_corrupt_namespace_registry_fails_closed(self):
  with tempfile.TemporaryDirectory(prefix="ailig-read-corrupt-") as root:
   store=ContentStore(root); identity=store.publish(compile_g_bundle(SOURCE,source_name="read.ailig")); store.bind_namespace("games.pokemon",identity)
   decision=load_json(FIXTURE); ticket=AuthorizationJournal(root).record(decision,now=1700000110,ttl=60)["ticket"]
   consumed=TicketConsumer(root).consume(ticket,now=1700000120,principal=ticket["principal"],namespace=ticket["namespace"],capability=ticket["capability"])
   (Path(root)/"refs"/"namespaces.json").write_text('{"games.pokemon":"'+'0'*64+'"}',encoding="utf-8")
   with self.assertRaises(ValueError): read_namespace(root,consumed)

 def test_rust_reads_python_store_with_identical_receipt(self):
  with tempfile.TemporaryDirectory(prefix="ailig-read-cross-") as root:
   store=ContentStore(root); identity=store.publish(compile_g_bundle(SOURCE,source_name="read.ailig")); store.bind_namespace("games.pokemon",identity)
   decision=load_json(FIXTURE); ticket=AuthorizationJournal(root).record(decision,now=1700000110,ttl=60)["ticket"]
   consumed=TicketConsumer(root).consume(ticket,now=1700000120,principal=ticket["principal"],namespace=ticket["namespace"],capability=ticket["capability"])
   consumption_path=Path(root)/"consumed-tickets"/f"{ticket['ticket_sha256']}.json"
   completed=subprocess.run(["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","namespace-read",root,str(consumption_path)],check=True,capture_output=True,text=True,encoding="utf-8")
   self.assertEqual(read_namespace(root,consumed),json.loads(completed.stdout))

 def test_store_and_authorization_roots_are_separate(self):
  with tempfile.TemporaryDirectory(prefix="ailig-separated-") as base:
   store_root=Path(base)/"store"; authorization_root=Path(base)/"authorization"
   store=ContentStore(store_root); identity=store.publish(compile_g_bundle(SOURCE,source_name="read.ailig")); store.bind_namespace("games.pokemon",identity)
   decision=load_json(FIXTURE); ticket=AuthorizationJournal(authorization_root).record(decision,now=1700000110,ttl=60)["ticket"]
   consumed=TicketConsumer(authorization_root).consume(ticket,now=1700000120,principal=ticket["principal"],namespace=ticket["namespace"],capability=ticket["capability"])
   self.assertEqual(identity,read_namespace_separated(store_root,authorization_root,consumed)["generation"])
   resolver=RootResolver({"store.main":store_root,"auth.main":authorization_root})
   self.assertEqual(identity,read_namespace_with_context(load_json(CONTEXT_FIXTURE),resolver,consumed)["generation"])
   success=read_namespace_outcome(load_json(CONTEXT_FIXTURE),resolver,consumed)
   self.assertEqual("ok",success["status"]); self.assertIsNone(success["error"])
   missing={**consumed,"namespace":"games.missing"}
   failure=read_namespace_outcome(load_json(CONTEXT_FIXTURE),resolver,missing)
   self.assertEqual("invalid_request",failure["error"]["code"])
   self.assertFalse(failure["error"]["retryable"])
   context_path=Path(base)/"context.json"; context_path.write_bytes(CONTEXT_FIXTURE.read_bytes())
   consumption_path=authorization_root/"consumption-input.json"; consumption_path.write_text(json.dumps(consumed),encoding="utf-8")
   command=["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","namespace-read-outcome",str(store_root),str(authorization_root),str(context_path),str(consumption_path)]
   rust_success=subprocess.run(command,check=True,capture_output=True).stdout.strip()
   self.assertEqual(canonical_bytes(success),rust_success)
   consumption_path.write_text(json.dumps(missing),encoding="utf-8")
   rust_failure=subprocess.run(command,check=True,capture_output=True).stdout.strip()
   self.assertEqual(canonical_bytes(failure),rust_failure)

   def compare(store_path,context_value,consumption_value):
    context_path.write_bytes(canonical_bytes(context_value)); consumption_path.write_bytes(canonical_bytes(consumption_value))
    local=read_namespace_outcome(context_value,RootResolver({"store.main":store_path,"auth.main":authorization_root}),consumption_value)
    differential=["cargo","run","--quiet","--manifest-path",str(RUST_MANIFEST),"--","namespace-read-outcome",str(store_path),str(authorization_root),str(context_path),str(consumption_path)]
    remote=subprocess.run(differential,check=True,capture_output=True).stdout.strip()
    self.assertEqual(canonical_bytes(local),remote)
    return local

   durable=authorization_root/"consumed-tickets"/f"{ticket['ticket_sha256']}.json"; durable_bytes=durable.read_bytes()
   durable.unlink()
   self.assertEqual("authorization_unavailable",compare(store_root,load_json(CONTEXT_FIXTURE),consumed)["error"]["code"])
   durable.write_bytes(b"{}")
   self.assertEqual("authorization_mismatch",compare(store_root,load_json(CONTEXT_FIXTURE),consumed)["error"]["code"])
   durable.write_bytes(durable_bytes)

   empty_store=Path(base)/"empty-store"; ContentStore(empty_store)
   self.assertEqual("namespace_unbound",compare(empty_store,load_json(CONTEXT_FIXTURE),consumed)["error"]["code"])

   unavailable_store=Path(base)/"not-a-directory"; unavailable_store.write_text("occupied",encoding="utf-8")
   self.assertEqual("store_unavailable",compare(unavailable_store,load_json(CONTEXT_FIXTURE),consumed)["error"]["code"])

   invalid_unsigned={"schema":"ailig.effect-context/0.1","authorization_root":"auth.main","store_root":"store.other"}
   invalid_context={**invalid_unsigned,"context_sha256":canonical_hash(invalid_unsigned)}
   self.assertEqual("invalid_context",compare(store_root,invalid_context,consumed)["error"]["code"])
   with self.assertRaises(ValueError): read_namespace_separated(store_root,store_root,consumed)
