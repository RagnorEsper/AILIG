from __future__ import annotations

import unittest
from copy import deepcopy

from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.validator import ValidationError, validate_language_type_descriptor, validate_language_type_descriptor_0_3


class BoundedTypeDescriptor03Tests(unittest.TestCase):
    def test_nested_bytes_and_string_are_canonical_in_every_profile(self) -> None:
        node = {
            "kind": "result",
            "ok": {"kind": "string", "max_utf8_bytes": 4096, "normalization": "none"},
            "error": {"kind": "bytes", "max_bytes": 256},
        }
        identities = []
        for profile in ("pure", "hosted", "systems", "freestanding"):
            descriptor = build_language_type_descriptor_0_3(profile, node)
            validate_language_type_descriptor_0_3(descriptor)
            identities.append(descriptor["type_sha256"])
        self.assertEqual(4, len(set(identities)))

    def test_version_0_2_does_not_silently_accept_new_constructor(self) -> None:
        descriptor = build_language_type_descriptor_0_3(
            "pure", {"kind": "bytes", "max_bytes": 32}
        )
        legacy = {**descriptor, "schema": "ailig.language-type-descriptor/0.2"}
        from ailig.validator import canonical_hash
        legacy["type_sha256"] = canonical_hash(
            {key: value for key, value in legacy.items() if key != "type_sha256"}
        )
        with self.assertRaisesRegex(ValidationError, "unknown type constructor"):
            validate_language_type_descriptor(legacy)

    def test_capacity_is_bounded(self) -> None:
        for capacity in (-1, 1_048_577, True):
            with self.subTest(capacity=capacity), self.assertRaises(ValidationError):
                build_language_type_descriptor_0_3(
                    "pure", {"kind": "bytes", "max_bytes": capacity}
                )

    def test_string_normalization_is_explicitly_none(self) -> None:
        with self.assertRaisesRegex(ValidationError, "normalization"):
            build_language_type_descriptor_0_3(
                "pure",
                {"kind": "string", "max_utf8_bytes": 16, "normalization": "NFC"},
            )

    def test_identity_tampering_is_rejected(self) -> None:
        descriptor = build_language_type_descriptor_0_3(
            "pure", {"kind": "bytes", "max_bytes": 0}
        )
        tampered = deepcopy(descriptor)
        tampered["type"]["max_bytes"] = 1
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_language_type_descriptor_0_3(tampered)


if __name__ == "__main__":
    unittest.main()
