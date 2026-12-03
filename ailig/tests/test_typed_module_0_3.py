from __future__ import annotations

import unittest
from copy import deepcopy

from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.validator import ValidationError, validate_typed_module_interface, validate_typed_module_interface_0_3


def interface(profile: str = "pure") -> dict:
    bounded = {"kind": "string", "max_utf8_bytes": 64, "normalization": "none"}
    signature = build_language_type_descriptor_0_3(
        profile,
        {
            "kind": "function",
            "parameters": [bounded],
            "result": bounded,
            "effects": [],
            "abi": "ailig",
        },
    )
    return build_typed_module_interface_0_3(
        "text.identity",
        profile,
        [signature],
        [{"name": "identity", "type_sha256": signature["type_sha256"], "export": True}],
    )


class TypedModuleInterface03Tests(unittest.TestCase):
    def test_bounded_function_interface_is_valid_in_all_profiles(self) -> None:
        hashes = []
        for profile in ("pure", "hosted", "systems", "freestanding"):
            value = interface(profile)
            validate_typed_module_interface_0_3(value)
            hashes.append(value["module_sha256"])
        self.assertEqual(4, len(set(hashes)))

    def test_interface_0_2_rejects_version_0_3(self) -> None:
        with self.assertRaises(ValidationError):
            validate_typed_module_interface(interface())

    def test_interface_identity_is_bound(self) -> None:
        value = interface()
        value["module"] = "text.changed"
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_typed_module_interface_0_3(value)

    def test_unresolved_function_signature_is_rejected(self) -> None:
        value = interface()
        value["functions"][0]["type_sha256"] = "0" * 64
        from ailig.validator import canonical_hash
        value["module_sha256"] = canonical_hash(
            {key: member for key, member in value.items() if key != "module_sha256"}
        )
        with self.assertRaisesRegex(ValidationError, "does not resolve"):
            validate_typed_module_interface_0_3(value)

    def test_module_requires_an_export(self) -> None:
        value = interface()
        value["functions"][0]["export"] = False
        from ailig.validator import canonical_hash
        value["module_sha256"] = canonical_hash(
            {key: member for key, member in value.items() if key != "module_sha256"}
        )
        with self.assertRaisesRegex(ValidationError, "must export"):
            validate_typed_module_interface_0_3(value)


if __name__ == "__main__":
    unittest.main()
