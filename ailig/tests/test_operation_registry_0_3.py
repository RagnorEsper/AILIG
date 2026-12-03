from __future__ import annotations

import unittest

from ailig.operation_registry_0_3 import (
    assert_operation_registry_0_3_synced,
    load_operation_registry_0_3,
)


class OperationRegistry03Tests(unittest.TestCase):
    def test_registry_is_well_formed_and_versioned(self) -> None:
        registry = load_operation_registry_0_3()
        self.assertEqual(
            "ailig.operation-registry/0.3", registry["schema"]
        )
        self.assertEqual(["0.1", "0.2", "0.3"], list(registry["cir_lineage"]))

    def test_validators_and_schemas_match_registry(self) -> None:
        assert_operation_registry_0_3_synced()


if __name__ == "__main__":
    unittest.main()
