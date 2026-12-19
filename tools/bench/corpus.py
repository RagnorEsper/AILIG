"""Small fixed-width pilot. Derive inputs and expected results independently."""
from itertools import groupby, product
import operator
import random
import re

MAX = (1 << 64) - 1
TASKS = ("expr", "rle", "store", "vm")
ARITHMETIC = {43: operator.add, 45: operator.sub, 42: operator.mul}


def expected(task, data, initial):
    if len(data) != 8 or type(initial) is not int or not 0 <= initial <= MAX:
        raise ValueError("expected eight bytes and a u64 initial state")
    if task == "expr":
        if not re.fullmatch(rb"[0-9]{2}[-+*][0-9]{2}[-+*][0-9]{2}", data):
            raise ValueError("invalid expression")
        left = ARITHMETIC[data[2]](initial + int(data[:2]), int(data[3:5]))
        return ARITHMETIC[data[5]](left, int(data[6:])) & MAX
    if task == "rle":
        if initial or max(data) > 15:
            raise ValueError("expected eight four-bit symbols and zero state")
        encoded = bytes(16 * len(list(group)) + symbol for symbol, group in groupby(data))
        return int.from_bytes(encoded, "big")
    if task == "store":
        cells = bytearray(initial.to_bytes(8, "little"))
        for command in data:
            value, index = divmod(command, 8)
            cells[index] = (cells[index] + 1) % 256 if value == 31 else value
        return int.from_bytes(cells, "little")
    if task == "vm":
        operations = (operator.add, operator.xor, operator.mul, operator.sub)
        for instruction in data:
            operand, opcode = divmod(instruction, 4)
            initial = operations[opcode](initial, operand) & MAX
        return initial
    raise ValueError("unknown task")


def vectors():
    rng = random.Random(909)
    inputs = {
        "expr": [(f"12{a}34{b}56".encode(), 0) for a, b in product("+-*", repeat=2)]
                + [(b"00-01+00", 0), (b"99*99*99", MAX), (b"01+00+00", MAX)],
        "rle": [(bytes(8), 0), (bytes([15] * 8), 0), (bytes(range(8)), 0),
                (bytes([1, 1, 0, 0, 7, 7, 7, 1]), 0), (bytes([15, 0] * 4), 0)],
        "store": [(bytes(range(8)), MAX), (bytes(range(248, 256)), MAX),
                  (bytes([8, 248, 248, 249, 0, 9, 255, 255]), 0),
                  (bytes([248] * 8), MAX), (bytes([247, 255] * 4), 0)],
        "vm": [(bytes([4, 1, 6, 3, 2, 7, 253, 254]), MAX), (bytes(8), 0),
               (bytes([4] * 8), MAX), (bytes([7] * 8), 0), (bytes([254] * 8), MAX)],
    }
    result = {}
    for task in TASKS:
        cases = inputs[task]
        while len(cases) < 16:
            if task == "expr":
                text = "{:02}{}{:02}{}{:02}".format(
                    rng.randrange(100), rng.choice("+-*"), rng.randrange(100),
                    rng.choice("+-*"), rng.randrange(100))
                cases.append((text.encode(), rng.getrandbits(64)))
            elif task == "rle":
                cases.append((bytes(rng.randrange(4) for _ in range(8)), 0))
            else:
                cases.append((rng.randbytes(8), rng.getrandbits(64)))
        result[task] = [dict(data_hex=data.hex(), initial=initial, expected=expected(task, data, initial))
                        for data, initial in cases]
    return result


def batch_case(task, cases, count):
    """Chain state across words. Each RLE block starts an independent packet."""
    words = [bytes.fromhex(cases[i % len(cases)]["data_hex"]) for i in range(count)]
    state = checksum = 0
    for word in words:
        state = expected(task, word, 0 if task == "rle" else state)
        checksum = (checksum * 257 + state) & MAX
    return dict(data_hex=b"".join(words).hex(), initial=0, expected=checksum)
