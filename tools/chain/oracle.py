"""Independent unsigned ALU model. Code = 25 * width index + operation index."""
import hashlib
import random

OPS = ("add sub mul and or xor not neg nand nor xnor inc dec double square "
       "clear set togglelow odd even left right zero one mask").split()
WIDTHS = (8, 16, 32, 64)
MAX = 2**64 - 1


def expected(code, x, y, version):
    if not 0 <= code < version:
        return MAX
    group, op = divmod(code, len(OPS))
    mask = (1 << WIDTHS[group]) - 1
    a, b = x & mask, y & mask
    return (a+b, a-b, a*b, a&b, a|b, a^b, ~a, -a, ~(a&b), ~(a|b), ~(a^b),
            a+1, a-1, a*2, a*a, a & ~b, a | ~b, a^1, a%2, 1-a%2,
            a, b, 0, 1, mask)[op] & mask


def cases(seed, version):
    rng = random.Random(hashlib.sha256(seed + bytes([version])).digest())
    current = version - 1
    for code, x, y in [(current, MAX, 1), (current, 0, MAX),
                       (current, rng.getrandbits(64), rng.getrandbits(64)),
                       (rng.randrange(version), rng.getrandbits(64), rng.getrandbits(64)),
                       (version, 0, 0)]:
        yield [code, x, y], expected(code, x, y, version)
