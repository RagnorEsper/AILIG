from __future__ import annotations
import json,unittest
from pathlib import Path
ROOT=Path(__file__).parents[1]
class LanguageProfileRegistryTests(unittest.TestCase):
 def registry(self):return json.loads((ROOT/"spec"/"LANGUAGE_PROFILE_REGISTRY_0_2.json").read_text(encoding="utf-8"))
 def test_normative_profiles_are_closed_acyclic_and_ai_safe_by_default(self):
  registry=self.registry();self.assertEqual("ailig.language-profile-registry/0.2",registry["schema"]);profiles=registry["profiles"];self.assertEqual(["pure","hosted","systems","freestanding"],[profile["id"] for profile in profiles]);known={profile["id"] for profile in profiles};seen=set()
  for profile in profiles:
   self.assertFalse(profile["ambient_authority"]);self.assertTrue(set(profile["requires"])<=known);self.assertTrue(set(profile["requires"])<=seen);seen.add(profile["id"])
  self.assertFalse(profiles[0]["unsafe_allowed"]);self.assertFalse(profiles[1]["unsafe_allowed"]);self.assertTrue(profiles[2]["unsafe_allowed"]);self.assertTrue(profiles[3]["unsafe_allowed"])
 def test_legacy_domains_are_not_normative_profiles(self):
  registry=self.registry();normative={profile["id"] for profile in registry["profiles"]};legacy=registry["legacy_0_1_profiles"];self.assertEqual(sorted(legacy),legacy);self.assertFalse(normative&set(legacy));self.assertTrue(registry["domains_become_capability_namespaces"])
 def test_type_registry_is_closed_and_profile_safe(self):
  profiles={profile["id"] for profile in self.registry()["profiles"]};types=json.loads((ROOT/"spec"/"LANGUAGE_TYPE_REGISTRY_0_2.json").read_text(encoding="utf-8"));self.assertEqual("ailig.language-type-registry/0.2",types["schema"]);primitive=types["primitive_types"];ids=[item["id"] for item in primitive];self.assertEqual(len(ids),len(set(ids)));self.assertEqual({"checked","saturating","wrapping"},set(types["integer_semantics"]["explicit_modes"]));self.assertFalse(types["integer_semantics"]["implicit_numeric_conversion"])
  for item in primitive:self.assertTrue(set(item["profiles"])<=profiles)
  address=next(item for item in primitive if item["id"]=="address");self.assertEqual(["systems","freestanding"],address["profiles"])
  constructors=types["constructors"];self.assertEqual(len({item["id"] for item in constructors}),len(constructors))
  pointer=next(item for item in constructors if item["id"]=="pointer");self.assertEqual(["systems","freestanding"],pointer["profiles"])
if __name__=="__main__":unittest.main()
