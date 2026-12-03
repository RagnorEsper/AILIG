from __future__ import annotations

import unittest

from ailig.ed25519 import verify


class Ed25519VerificationTests(unittest.TestCase):
    # RFC 8032, section 7.1, TEST 1: empty message.
    PUBLIC_KEY = bytes.fromhex(
        "d75a980182b10ab7d54bfed3c964073a"
        "0ee172f3daa62325af021a68f707511a"
    )
    SIGNATURE = bytes.fromhex(
        "e5564300c360ac729086e2cc806e828a"
        "84877f1eb8e5d974d873e06522490155"
        "5fb8821590a33bacc61e39701cf9b46b"
        "d25bf5f0595bbe24655141438e7a100b"
    )

    def test_accepts_rfc_8032_vector(self) -> None:
        self.assertTrue(verify(self.PUBLIC_KEY, b"", self.SIGNATURE))

    def test_rejects_modified_message(self) -> None:
        self.assertFalse(verify(self.PUBLIC_KEY, b"x", self.SIGNATURE))


if __name__ == "__main__":
    unittest.main()
