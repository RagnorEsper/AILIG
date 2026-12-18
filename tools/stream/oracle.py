"""Independent RLE encoding over a four-bit alphabet."""
from itertools import groupby
from random import Random


def encode(raw):
    output = bytearray()
    for symbol, group in groupby(raw):
        size = len(list(group))
        while size:
            n = min(15, size)
            output.append(16*n + symbol)
            size -= n
    return bytes(output)


def corpus(seed):
    rng = Random(seed)
    samples = [b"", bytes(range(16)), bytes(range(15,-1,-1)), bytes([0,15])*10,
               bytes([4])*14 + bytes([0])*30 + bytes([4])*16]
    samples += [bytes([v])*n for n in (1,8,14,15,16,30,31,64) for v in (0,15)]
    samples += [bytes(rng.randrange(16) for _ in range(n)) for n in (2,7,8,9,17,32,63)]
    samples += [bytes(rng.randrange(3) for _ in range(8)) for _ in range(5)]
    return [[data.hex(), encode(data).hex()] for data in samples]
