"""Reference for fused ternary u64 ALU instructions. Code = 10*first + second."""
from random import Random
from operator import add, sub, mul, and_, or_, xor
from ailig.canonical import canonical_hash

MAX = (1 << 64) - 1
OPS = [add, sub, mul, and_, or_, xor, lambda a,b: ~(a & b), lambda a,b: ~(a | b),
       lambda a,b: a & ~b, lambda a,b: a | ~b]


def expected(code, x, y, z):
    first, second = divmod(code, 10)
    return OPS[second](OPS[first](x, y) & MAX, z) & MAX


def order():
    return [10*group + op for op in range(10) for group in range(10)]


def suites(seed):
    rng = Random(seed)
    result = []
    for code in order():
        def vector(k):
            args = [rng.getrandbits(64) for _ in range(3)]
            return [[k, *args], expected(k, *args)]
        witness = vector(code)
        while witness[1] == MAX:
            witness = vector(code)
        cases = [witness, vector(code), [[code, MAX, 1, 0], expected(code, MAX, 1, 0)]]
        if code % 10:
            cases.append(vector(code-1))
        cases.append([[code+1, 0, 0, 0], MAX])
        result.append(cases)
    return result


def commitment(seed):
    return canonical_hash(suites(seed))
