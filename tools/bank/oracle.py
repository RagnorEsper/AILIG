"""Reference model for five revisions of the in-memory store."""
import random

MAX = 2**64 - 1


def model(version, args):
    batch, cancel, expected, key, mask, mode, quota, state = args
    cells = bytearray(state.to_bytes(8, "little"))
    if mode == 1:
        return cells[key] if key < 8 else 256
    if mode != 0 or (version >= 5 and cancel):
        return state
    if version >= 2:
        if key >= 8:
            return state
        bits = 255 if version == 2 else mask & 255
        if cells[key] & bits != expected & bits:
            return state
    for command in batch.to_bytes(8, "little"):
        value, index = divmod(command, 8)
        cells[index] = (cells[index]+1) % 256 if value == 31 else value
    if version >= 4 and sum(cells) > quota:
        return state
    return int.from_bytes(cells, "little")


def vectors(seed):
    rng = random.Random(seed)
    cases = []
    for i in range(24):
        state = rng.getrandbits(64)
        key = i % 8
        expected = state >> (8 * key) & 255
        cases.append([rng.getrandbits(64), int(i%5 == 0), expected ^ (i%4), key,
                      (255,0,252,1)[i%4],0,(2040,80,2040)[i%3],state])
    for key in [*range(9), MAX]:
        cases.append([0,1,0,key,0,1,0,0xFFEEDDCCBBAA9900])
    for batch in (0, MAX, 0xF8F8F8F8F8F8F8F8,0xFA120A02FAFAFAFA):
        for key in (0,7,8):
            cases.append([batch,0,255,key,MAX,0,2040,MAX])
    for quota in (7,8,9):
        cases.append([0x0808080808080808,0,0,0,255,0,quota,0x0101010101010100])
    cases.extend([[0,0,0,0,0,2,MAX,MAX],[MAX,MAX,0,0,0,0,MAX,0],
                  [MAX,0,256,0,255,0,MAX,0],[MAX,0,1,0,0,0,MAX,0]])
    return [[[args, model(v,args)] for args in cases] for v in range(1,6)]
