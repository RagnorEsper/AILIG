from __future__ import annotations

import unittest

from ailig.cir_0_1 import decode_0_1, encode_0_1
from ailig.g_parser import compile_g_semantic
from ailig.semantic_ir import Literal, Operation, Port, SemanticModule
from ailig.validator import ValidationError, canonical_bytes, canonical_hash


PROGRAMS = {
    "arithmetic": "ailig 0.1\nmodule roundtrip.arithmetic\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n",
    "comparison": "ailig 0.1\nmodule roundtrip.comparison\nprofile pure\nlet left:i64 = 20\nlet right:i64 = 22\nlet answer:bool = cmp.lt left right\nreturn answer\n",
    "selection": "ailig 0.1\nmodule roundtrip.selection\nprofile pure\nlet condition:bool = true\nlet no:i64 = 20\nlet yes:i64 = 22\nlet answer:i64 = value.select condition no yes\nreturn answer\n",
}


class Cir01RoundTripTests(unittest.TestCase):
    def test_compiler_semantic_cir_round_trip_preserves_canonical_bytes_and_hash(self) -> None:
        for name, source in PROGRAMS.items():
            with self.subTest(name=name):
                document = encode_0_1(compile_g_semantic(source), source_name=f"{name}.ailig")
                semantic = decode_0_1(document)
                reencoded = encode_0_1(semantic, source_name=document["provenance"]["source"])
                self.assertEqual(document, reencoded)
                self.assertEqual(canonical_bytes(document), canonical_bytes(reencoded))
                self.assertEqual(canonical_hash(document), canonical_hash(reencoded))

    def test_round_trip_preserves_forward_reference_operation_order(self) -> None:
        semantic = SemanticModule(
            "roundtrip.forward",
            ("return",),
            (
                Operation(
                    "answer",
                    "arith.add",
                    (
                        Port("left", "i32", source="left"),
                        Port("right", "i32", source="right"),
                    ),
                    (Port("answer", "i32"),),
                ),
                Operation(
                    "left",
                    "const.int",
                    (),
                    (Port("left", "i32", literal=Literal(20)),),
                ),
                Operation(
                    "right",
                    "const.int",
                    (),
                    (Port("right", "i32", literal=Literal(22)),),
                ),
                Operation(
                    "return",
                    "result.return",
                    (Port("answer", "i32", source="answer"),),
                    (),
                ),
            ),
        ).validate()
        document = encode_0_1(semantic, source_name="forward.ailig")
        decoded = decode_0_1(document)
        self.assertEqual(semantic, decoded)
        self.assertEqual(
            ["answer", "left", "right", "return"],
            [operation.id for operation in decoded.operations],
        )
        self.assertEqual(
            canonical_bytes(document),
            canonical_bytes(encode_0_1(decoded, source_name="forward.ailig")),
        )

    def test_decode_rejects_non_pure_cir_projection(self) -> None:
        document = encode_0_1(
            compile_g_semantic(PROGRAMS["arithmetic"]),
            source_name="arithmetic.ailig",
        )
        document["profile"] = "system"
        with self.assertRaisesRegex(ValidationError, "requires profile pure"):
            decode_0_1(document)


if __name__ == "__main__":
    unittest.main()
