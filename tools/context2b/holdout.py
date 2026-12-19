"""Prospective paired study. Freeze this file before drawing the sample."""
from hashlib import sha256
from random import Random

from tools.context2b import recovery
from tools.context2b.coverage_eval import HEADER, edit

ARMS = ("full", "combined", "guarded")
OUT = recovery.DATA.with_name("holdout.json")


def draw(seed):
    rng = Random(seed)
    # Two blocks. Draw without replacement within each mutation family.
    invalid = rng.sample(range(258, 512), 2)
    guard = rng.sample(range(2, 128), 4)
    tag = rng.sample(range(16, 30), 2)
    bits = rng.sample(range(1, 7), 2)
    widths = rng.sample(range(10, 16), 2)
    pairs = []
    for k in range(2):
        pairs.extend([
            (("bank.index", "invalid", 256, invalid[k]),
             ("bank.guard", "yes", 1, guard[k])),
            (("bench.store", "tag", 31, tag[k]),
             ("bank.quota", "pair", 16, widths[k])),
            (("bank.guard", "zero", 0, guard[2+k]),
             ("bank.quota", "lanes", 71777214294589695, 71777214294589695 ^ (1 << bits[k]))),
        ])
    rng.shuffle(pairs)
    return pairs


def damaged(pair):
    modules = recovery.baseline()
    for change in pair:
        edit(modules, *change)
    return modules


def prompt(pair, arm, previous=None):
    modules = damaged(pair)
    if previous is None and arm != "full":
        modules = recovery.combined(modules, min_dependencies=2 if arm == "guarded" else 1)
    text = HEADER + "\n" + "\n".join(modules.values())
    if previous is not None:
        text += "\nFull context now provided. Retry after incomplete repair:\n" + previous
    return text


def correct(pair, answer):
    return sorted(answer.strip().splitlines()) == sorted(
        f"{name} {var} {good}" for name, var, good, _ in pair)


def jobs(seed):
    for i, pair in enumerate(draw(seed)):
        for j in range(3):
            yield i, pair, ARMS[(i+j) % 3]
