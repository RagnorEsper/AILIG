"""Prespecified cumulative store tasks and reserved vectors."""
from random import Random

from tools.bank.oracle import MAX, model
from tools.bank.revisions import sources


def fixture():
    root, packages = sources(5)
    name = "bank.quota"
    packages[name] = packages[name].replace("u64.lt quota sum", "u64.le quota sum")
    return root, packages


def expected(stage, args):
    amount, cancel, dst, src, mask, mode, quota, state = args
    cells = list(state.to_bytes(8, "little"))
    if mode == 2 and stage >= 2:
        return cells[src] & mask if src < 8 else 256
    if mode == 3 and stage >= 3:
        return sum(cells)
    if mode == 4 and stage >= 4:
        if cancel or src == dst or max(src, dst) >= 8:
            return state
        if cells[src] < amount or cells[dst]+amount > 255:
            return state
        cells[src] -= amount
        cells[dst] += amount
        return int.from_bytes(bytes(cells), "little")
    return model(5, args)


def suites(seed):
    rng = Random(seed)
    rows = []
    for i in range(8):
        s = rng.getrandbits(64)
        key = i % 8
        batch = rng.getrandbits(64)
        a = [batch,0,0,key,0,0,MAX,s]
        total = sum(model(5,a).to_bytes(8,"little"))
        rows += [a[:6]+[q,s] for q in (total-1,total,total+1)]
        for mode in (1,2,3,5):
            rows.append([batch,1,0,key,rng.getrandbits(64),mode,0,s])
        rows.append([batch,0,((s >> (8*key)) ^ 1) & 255,key,255,0,MAX,s])
        dst = (key+1)%8
        buf = bytearray(s.to_bytes(8,"little"))
        amount = rng.randrange(1,128)
        buf[key], buf[dst] = amount, 255-amount
        state = int.from_bytes(buf,"little")
        for value in (0,amount,amount+1,MAX):
            rows.append([value,0,dst,key,0,4,0,state])
        rows.append([amount,1,dst,key,0,4,MAX,state])
        buf[key] += 1
        rows.append([amount+1,0,dst,key,0,4,MAX,int.from_bytes(buf,"little")])
        buf[dst] = 0
        rows.append([amount+2,0,dst,key,0,4,MAX,int.from_bytes(buf,"little")])
    for k in (8,MAX):
        rows += [[1,0,0,k,0,m,MAX,MAX] for m in (0,1,2,4)]
        rows.append([1,0,k,0,0,4,MAX,1])
    rows.append([1,0,0,0,0,4,MAX,5])
    return [[[a,expected(stage,a)] for a in rows] for stage in range(1,5)]
