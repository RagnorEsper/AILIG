"""Minimal, verification-only Ed25519 implementation for the bootstrap validator.

The equations follow RFC 8032. This module intentionally exposes no key generation or
signing API; production runtimes should use a hardened platform crypto provider.
"""

from __future__ import annotations

import hashlib


Q = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, Q - 2, Q)) % Q
I = pow(2, (Q - 1) // 4, Q)
IDENTITY = (0, 1)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * pow(D * y * y + 1, Q - 2, Q) % Q
    x = pow(xx, (Q + 3) // 8, Q)
    if (x * x - xx) % Q:
        x = x * I % Q
    if x & 1:
        x = Q - x
    return x


BASE = (_xrecover(4 * pow(5, Q - 2, Q) % Q), 4 * pow(5, Q - 2, Q) % Q)


def _add(left: tuple[int, int], right: tuple[int, int]) -> tuple[int, int]:
    x1, y1 = left
    x2, y2 = right
    product = D * x1 * x2 * y1 * y2
    return (
        (x1 * y2 + x2 * y1) * pow(1 + product, Q - 2, Q) % Q,
        (y1 * y2 + x1 * x2) * pow(1 - product, Q - 2, Q) % Q,
    )


def _multiply(point: tuple[int, int], scalar: int) -> tuple[int, int]:
    result = IDENTITY
    current = point
    while scalar:
        if scalar & 1:
            result = _add(result, current)
        current = _add(current, current)
        scalar >>= 1
    return result


def _decode(encoded: bytes) -> tuple[int, int] | None:
    if len(encoded) != 32:
        return None
    y = int.from_bytes(encoded, "little") & ((1 << 255) - 1)
    if y >= Q:
        return None
    x = _xrecover(y)
    if (x & 1) != (encoded[31] >> 7):
        x = Q - x
    point = (x, y)
    if (-x * x + y * y - 1 - D * x * x * y * y) % Q:
        return None
    return point


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Return true only for a canonical signature and prime-order public/R points."""
    if len(public_key) != 32 or len(signature) != 64:
        return False
    public = _decode(public_key)
    encoded_r, encoded_s = signature[:32], signature[32:]
    point_r = _decode(encoded_r)
    scalar_s = int.from_bytes(encoded_s, "little")
    if public is None or point_r is None or scalar_s >= L:
        return False
    if public == IDENTITY or point_r == IDENTITY:
        return False
    if _multiply(public, L) != IDENTITY or _multiply(point_r, L) != IDENTITY:
        return False
    challenge = int.from_bytes(
        hashlib.sha512(encoded_r + public_key + message).digest(), "little"
    ) % L
    return _multiply(BASE, scalar_s) == _add(point_r, _multiply(public, challenge))
