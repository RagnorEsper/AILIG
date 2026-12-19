"""Functional checks for the incremental AILIG-G token recognizer."""
from pathlib import Path
import re
import tempfile
import unittest

from ailig.g_bounded_parser_0_3 import IDENTIFIER, INTEGER_LITERAL
from tools.novel.evaluate import ROOT, compile_both, execute_both


class LexemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)
        cls.artifact = compile_both(cls.path, (ROOT/"bootstrap/lexeme.ailig").read_text())

    def step(self, state, data):
        result = execute_both(self.path, self.artifact,
                              [len(data), state, int.from_bytes(data, "little")])
        self.assertEqual(result["status"], "succeeded")
        return result["receipt"]["result"]["value"]

    def scan(self, text, width=8):
        data = text.encode()
        state = 0
        for i in range(0, len(data), width):
            state = self.step(state, data[i:i+width])
            if state > 98:
                return state
        return self.step(state, b"")

    def test_reference(self):
        for text in ["a", "a.-_098", "module.name", "z"*96, "0", "00001", "-01",
                     "-18446744073709551616", "a-2", "z.9_-a01x", "9"*25]:
            expected = len(text) if re.fullmatch(IDENTIFIER, text) else 98
            if expected == 98:
                self.assertIsNotNone(INTEGER_LITERAL.fullmatch(text))
            self.assertEqual(self.scan(text), expected)

    def test_boundaries(self):
        for width in range(1, 9):
            self.assertEqual(self.scan("ab_c-1.x9", width), 9)
            self.assertEqual(self.scan("-12345678", width), 98)
        for text, code in [("", 102), ("-", 103), ("a"*97, 100), ("--1", 99),
                           ("1a", 99), ("A", 99), ("_", 99), ("é", 99), ("+1", 99),
                           ("a\0", 99), ("abcdeFgh", 99), ("1234567.", 99)]:
            self.assertEqual(self.scan(text), code)
        self.assertEqual(self.step(99, b"x"), 101)
        self.assertEqual(self.step(0, bytes(9)), 101)

    def test_ascii(self):
        for byte in range(128):
            data = bytes([byte])
            char = chr(byte)
            first = 1 if char.islower() else 98 if char.isdigit() else 97 if char == "-" else 99
            self.assertEqual(self.step(0, data), first)
            self.assertEqual(self.step(1, data), 2 if re.fullmatch(IDENTIFIER, "a"+char) else 99)
            self.assertEqual(self.step(98, data), 98 if char.isdigit() else 99)
