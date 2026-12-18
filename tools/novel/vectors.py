"""Independent test inputs. No expected outputs are stored alongside a prompt."""
from itertools import combinations, product

from tools.novel.tasks import MAX, rng


def inputs(seed, name):
    r = rng(seed, "hidden/" + name)
    edges = (0, 1, 2, 3, 2**63 - 1, 2**63, MAX - 1, MAX)
    if name in ("G1", "G2"):
        arity = 3 if name == "G1" else 2
        yield from product(edges, repeat=arity)
        for _ in range(64):
            yield tuple(r.getrandbits(64) for _ in range(arity))
    elif name == "G3":
        for offset, width in product((0, 1, 31, 32, 62, 63, 64, 65, MAX), repeat=2):
            for base, value in ((0, MAX), (MAX, 0), (r.getrandbits(64), r.getrandbits(64))):
                yield base, offset, value, width
        for _ in range(64):
            yield r.getrandbits(64), r.randrange(64), r.getrandbits(64), r.randrange(65)
    elif name == "G4":
        yield from product((0, 1, 255, 256, 0xFF0080FE, MAX, 0xFFFFFFFF00000000), repeat=2)
        for _ in range(128):
            yield r.getrandbits(64), r.getrandbits(64)
    elif name == "G5":
        for byte in range(256):
            yield 1, byte
        for raw in ("c080", "c1bf", "e09fbf", "eda080", "edbfbf", "f08fbfbf", "f4908080",
                    "f5808080", "ff808080", "80c2", "c241", "e28041", "f09f4180", "e2c080",
                    "f0908041", "0000", "61626364"):
            yield len(raw) // 2, int.from_bytes(bytes.fromhex(raw), "little")
        for cp in (0, 1, 127, 128, 2047, 2048, 0xD7FF, 0xE000, 0xFFFF, 0x10000, 0x10FFFF):
            raw = chr(cp).encode("utf8")
            value = int.from_bytes(raw, "little")
            for length in (len(raw), len(raw) - 1, len(raw) + 1, MAX):
                yield length, value
            yield len(raw), value | (1 << (8 * len(raw)))
        for _ in range(128):
            cp = r.randrange(0x110000)
            if not 0xD800 <= cp <= 0xDFFF:
                raw = chr(cp).encode("utf8")
                yield len(raw), int.from_bytes(raw, "little")
            n = r.randint(1, 4)
            yield n, r.getrandbits(8 * n)
    elif name == "G6":
        for cost in (0, 1, MAX, MAX // 7, MAX // 7 + 1):
            yield ([cost] * 16,)
        for i in range(16):
            grid = [0] * 16
            grid[i] = MAX
            yield (grid,)
        for _ in range(128):
            yield ([r.choice((0, 1, r.randrange(1000), MAX, MAX - 1, r.getrandbits(64))) for _ in range(16)],)
    else:
        yield from product((0, 1, 2, 7, MAX - 1, MAX), repeat=2)
        for _ in range(12):
            yield r.getrandbits(64), r.getrandbits(64)


def oracle(name, args):
    if name == "G1":
        return sorted(args)[1]
    if name == "G2":
        whole, half = divmod(sum(args), 2)
        return whole + half * (whole % 2)
    if name == "G3":
        base, offset, value, width = args
        for pos in range(64):
            if offset <= pos < offset + width:
                bit = (value >> (pos - offset)) & 1
                base = (base & ~(1 << pos)) | (bit << pos)
        return base
    if name == "G4":
        a, b = (x.to_bytes(8, "little")[:4] for x in args)
        return int.from_bytes(bytes(min(x + y, 255) for x, y in zip(a, b)), "little")
    if name == "G5":
        size, word = args
        if 1 <= size <= 4 and word < 1 << (8 * size):
            try:
                text = word.to_bytes(size, "little").decode("utf8", errors="strict")
                if len(text) == 1:
                    return ord(text)
            except UnicodeDecodeError:
                pass
        return 0x110000
    if name == "G6":
        grid, = args
        best = MAX
        for down in combinations(range(6), 3):
            pos = 0
            cost = grid[0]
            for i in range(6):
                pos += 4 if i in down else 1
                cost += grid[pos]
            best = min(best, cost)
        return best
    raise ValueError(name)
