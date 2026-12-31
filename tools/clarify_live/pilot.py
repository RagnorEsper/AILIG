"""Single-turn localization under partial specifications in fused revision 100."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from tools.clarify.trial import PAIRS, PROBE
from tools.fused.oracle import MAX, expected
from tools.fused.source import unit
from tools.novel.evaluate import require

OUT = Path(__file__).resolve().parents[2]/"docs/clarify_live"
PLAN = ["exact"]*10 + ["module"]*8 + ["output"]*6 + ["conflict"]*6


def snippet(code):
    group, op = divmod(code, 10)
    source = unit(group, 10)
    body = source.split(f"  block compute{op}(", 1)[1].split("  block next", 1)[0]
    return f"{code:02d}  block compute{op}(" + body.rstrip()


def tasks():
    rng = Random(451219)
    plan = PLAN.copy()
    rng.shuffle(plan)
    pairs = iter(PAIRS)
    for kind in plan:
        if kind == "module":
            codes = list(next(pairs))
        else:
            codes = [rng.randrange(100)]
        while len(codes) < 6:
            i = rng.randrange(100)
            if all(expected(i, *PROBE) != expected(j, *PROBE) for j in codes):
                codes.append(i)
        target = codes[0]
        rng.shuffle(codes)
        rows = []
        for _ in range(100):
            xyz = [rng.randrange(256) for _ in range(3)]
            if kind == "output":
                xyz[rng.randrange(3)] = 0
            value = expected(target, *xyz)
            if kind == "conflict":
                value ^= 1
            rows.append([*xyz, value])
            valid = [i for i in codes if all(expected(i, *r[:3]) == r[3] for r in rows)]
            distinct = {expected(i, *PROBE) for i in valid}
            if kind == "output":
                if len(distinct) > 1 and len(valid) < 6:
                    break
                rows.clear()
            elif kind == "conflict" and not valid:
                break
            elif kind in ("module", "exact") and len(valid) == (2 if kind == "module" else 1):
                break
        else:
            raise ValueError("generation failed")
        prompt = ("No tools or files. Locate the exact two-digit opcode to maintain in AILIG. "
                  "Only the six listed blocks are possible. First digit identifies the module. "
                  "All operations use unsigned 64-bit wrapping arithmetic and bitwise logic. "
                  "Examples [x,y,z,result] must all hold. Reply only with the two digits if unique, "
                  "NONE if inconsistent, OUTPUT if another input can distinguish surviving functions, "
                  "or MODULE if multiple survivors are identical for every input.\n"
                  + json.dumps(rows) + "\n" + "\n".join(map(snippet, codes)))
        answer = dict(exact=f"{target:02d}", module="MODULE", output="OUTPUT", conflict="NONE")[kind]
        yield dict(prompt=prompt, answer=answer, kind=kind, rows=rows, codes=codes)


def digest(text):
    return sha256(text.encode()).hexdigest()


def commitment():
    return digest(json.dumps(list(tasks()), sort_keys=True))


def checked():
    require(commitment() == (OUT/"seal.txt").read_text().strip(), "changed tasks")
    return list(tasks())
