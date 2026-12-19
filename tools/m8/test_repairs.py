import json
import os
import subprocess
import unittest
from copy import deepcopy

from ailig.toolchain_bundle_0_4 import _repair_smoke
from tools.m8.repair_vectors import PATH, vectors


def invoke(req):
    default = "ailig/validator-rs/target/debug/ailig-graph" + (".exe" if os.name == "nt" else "")
    binary = os.environ.get("AILIG_GRAPH_BIN", default)
    return json.loads(subprocess.check_output([binary], input=json.dumps(req).encode(), timeout=30))


class RepairConformance(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(PATH.read_bytes())

    def test_reference_and_installed_contract(self):
        self.assertEqual(vectors(), self.data)
        self.assertEqual(len(_repair_smoke(self.data, invoke)), 7)

    def test_incomplete_vectors(self):
        del self.data["tasks"]["consumer-veto"]
        with self.assertRaisesRegex(ValueError, "inventory"):
            _repair_smoke(self.data, invoke)

    def test_wrong_hash(self):
        self.data["tasks"]["first"]["report_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "result differs"):
            _repair_smoke(self.data, invoke)

    def test_altered_replay_and_edit(self):
        for command in ("verify_cfg_repair", "apply_cfg", "verify_linked_repair", "apply_linked"):
            def altered(req):
                result = invoke(req)
                if req["command"] == command:
                    result["unexpected"] = True
                return result
            with self.subTest(command=command), self.assertRaisesRegex(ValueError, "differs"):
                _repair_smoke(deepcopy(self.data), altered)
