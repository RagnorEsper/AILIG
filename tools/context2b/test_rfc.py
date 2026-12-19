import base64
import unittest

from tools.context2b.rfc import (
    NAMES, ROOT, VECTORS, baseline, damaged, exhaustive, probes, prompt, select,
)


class Symbols(unittest.TestCase):
    def test_reference(self):
        encoders = (base64.b16encode, base64.b32encode, base64.b32hexencode, base64.b64encode)
        for encode, vectors in zip(encoders, VECTORS, strict=True):
            self.assertEqual(tuple(encode(b"foobar"[:i]).decode() for i in range(7)), vectors)
        self.assertEqual(set(select(baseline(), probes(), root=ROOT)), {ROOT})

    def test_omission(self):
        src = damaged(3)
        self.assertEqual(set(select(src, probes(), root=ROOT)), {ROOT, NAMES[0]})
        self.assertEqual(set(select(src, exhaustive(), root=ROOT)), {ROOT, NAMES[0], NAMES[3]})
        self.assertEqual(prompt(5, "selected"), prompt(5, "full"))

    def test_verified_scope(self):
        text = prompt(3, "verified")
        self.assertIn("codec.extended, codec.standard.", text)
        self.assertIn("module codec.base", text)
        self.assertNotIn("module codec.extended", text)
        self.assertTrue(prompt(3, "verified", "MORE").startswith(prompt(3, "full")))
