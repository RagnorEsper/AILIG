"""Independent positive and negative checks for the M3 plan projection."""

from hashlib import sha256
import unittest

from check_ailig_m3_plan import check_link, check_steps


class LoweringPlanTests(unittest.TestCase):
    def test_m3_trap_configuration(self):
        steps = [("f:1", "int.add.checked")]
        plan = [("f:1", "integer-add-with-overflow-trap")]
        check_steps(steps, plan, terminal_traps=True)
        for bad in (False, "false", 1):
            with self.subTest(value=repr(bad)), self.assertRaises(ValueError):
                check_steps(steps, plan, terminal_traps=bad)

    def test_preserves_arithmetic_policies_and_call_order(self):
        check_steps(
            [
                ("f:0", "int.add.checked"),
                ("f:1", "int.add.wrapping"),
                ("f:2", "int.add.saturating"),
                ("f:3", "call.direct"),
            ],
            [
                ("f:0", "integer-add-with-overflow-trap"),
                ("f:1", "integer-add-truncate"),
                ("f:2", "integer-add-clamp"),
                ("f:3", "direct-ailig-call"),
            ],
            terminal_traps=True,
        )

    def test_rejects_semantic_drift(self):
        with self.assertRaisesRegex(ValueError, "incorrect lowering rule"):
            check_steps(
                [("f:0", "int.add.checked")],
                [("f:0", "integer-add-truncate")],
                terminal_traps=True,
            )

    def test_rejects_missing_trap_configuration(self):
        for opcode, rule in (
            ("abort", "terminal-trap"),
            ("int.add.checked", "integer-add-with-overflow-trap"),
        ):
            with self.subTest(opcode=opcode), self.assertRaisesRegex(ValueError, "terminal trap"):
                check_steps([("f:0", opcode)], [("f:0", rule)], terminal_traps=False)

    def test_rejects_missing_or_unsupported_steps(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            check_steps([("f:0", "abort")], [], terminal_traps=True)
        with self.assertRaisesRegex(ValueError, "unsupported"):
            check_steps([("f:0", "panic.unwind")], [("f:0", "terminal-trap")], terminal_traps=True)

    def test_static_link_checks_type_identity_even_for_same_symbol(self):
        unsigned = sha256(b"u64 -> u64").hexdigest()
        signed = sha256(b"i64 -> i64").hexdigest()
        check_link([("transform", unsigned)], [("transform", unsigned)])
        with self.assertRaisesRegex(ValueError, "incompatible signature"):
            check_link([("transform", unsigned)], [("transform", signed)])
        with self.assertRaisesRegex(ValueError, "duplicate export"):
            check_link([("transform", unsigned)] * 2, [])
        with self.assertRaisesRegex(ValueError, "unresolved import"):
            check_link([], [("transform", signed)])


if __name__ == "__main__":
    unittest.main()
