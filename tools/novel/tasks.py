"""Deterministic task definitions. Only the seed commitment is needed to seal a trial."""
import hashlib
from pathlib import Path
import random

from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_hash
from tools.m8.projection import project

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/novel"
BASE = "8921970b30222decade0fe11053d520aa13c08bf"
MAX = 2**64 - 1
ARMS = ("source", "linked_cir", "projection")
SPECS = {
    "G1": ("a:u64,b:u64,c:u64", "Return the median of the three values. Handle ties and all u64 values."),
    "G2": ("a:u64,b:u64", "Return the arithmetic mean rounded to nearest integer, ties to even. No overflow."),
    "G3": ("base:u64,offset:u64,value:u64,width:u64",
           "Replace width bits in base starting at bit offset (LSB is zero) by the low bits of value. Clip at 64 bits. Zero width or offset >= 64 leaves base unchanged. All arguments may span u64."),
    "G4": ("a:u64,b:u64", "Add corresponding byte lanes of the low 32 bits. Saturate each of four sums independently at 255. Return a zero-extended packed word."),
    "G5": ("length:u64,word:u64",
           "Decode exactly one Unicode scalar from length UTF-8 bytes packed little endian in word. Require length 1..4, unused high bytes zero, shortest form, valid continuations, no surrogate or code point above U+10FFFF. Return 1114112 for any invalid input."),
    "G6": ("grid:array<u64,16>",
           "A row-major 4x4 grid has cell costs. Return minimum path cost from top left to bottom right including both endpoints. Only right or down. MAX_U64 means blocked. Saturate at MAX_U64 and return that sentinel when unreachable."),
}
OPS = ("add.wrapping", "add.saturating", "sub.wrapping", "sub.saturating",
       "mul.wrapping", "mul.saturating", "and", "or", "xor")
STEPS = (8, 12, 16, 24, 40, 64)


def rng(seed, label):
    return random.Random(hashlib.sha256(bytes.fromhex(seed) + label.encode()).digest())


def apply_op(op, a, b):
    if op == "xor":
        return a ^ b
    if op == "and":
        return a & b
    if op == "or":
        return a | b
    kind, mode = op.split(".")
    value = {"add": a + b, "mul": a * b, "sub": a - b}[kind]
    return value & MAX if mode == "wrapping" else min(MAX, max(0, value))


def consistent(examples):
    return [op for op in OPS if all(apply_op(op, a, b) == c for a, b, c in examples)]


def repair_source(name):
    return f"""ailig 0.3
module novel.{name.lower()}
profile pure
export fn main(a:u64,b:u64) -> u64
  block entry(a:u64,b:u64)
    let result:u64 = u64.xor a a
    return result
end
"""


def repair_prompt(name, arm, r, ambiguous):
    for _ in range(512):
        op = r.choice(OPS)
        pairs = [(r.randint(2, 39), r.randint(2, 39)) for _ in range(3)]
        if r.randrange(2):
            pairs[-1] = (MAX - r.randint(0, 15), r.randint(17, 61))
        examples = [[a, b, apply_op(op, a, b)] for a, b in pairs]
        if (len(consistent(examples)) > 1) == ambiguous and any(c for _, _, c in examples):
            break
    else:
        raise ValueError("unable to generate examples")
    snap = patch.build_snapshot(repair_source(name))
    node = snap["nodes"][0]
    if arm == "source":
        view = snap["source"]
    elif arm == "projection":
        view = project(snap, [node["node_id"]])
    else:
        view = patch._replay(snap)
    return dict(id=name, representation=arm, context=view, examples=examples, choices=OPS,
                instruction="Infer the only operation consistent with all [a,b,result] examples. Return one line 'let result:u64 = u64.OP a b' with OP from choices. If multiple choices fit, return null. No other changes.")


def predict_source(name, r, i):
    lines = ["ailig 0.3", f"module novel.{name.lower()}", "profile pure",
             "export fn main(x:u64) -> u64", "  block entry(x:u64)"]
    x = r.randrange(256)
    if i < 6:
        values = (r.randrange(1, 256), r.randrange(1, 256), r.choice((3, 5, 7, 9)),
                  r.randrange(1, 128), r.randrange(1, 128), r.randrange(1, 6))
        flip, cutoff, factor, delta, salt, shift = values
        lines += [
            f"    let flip:u64 = {flip}", "    let y:u64 = u64.xor x flip",
            f"    let limit:u64 = {cutoff}", "    let less:bool = u64.lt y limit",
            "    branch less then low(x,y) else high(x,y)",
            "  block low(a:u64,b:u64)", f"    let k:u64 = {factor}",
            "    let product:u64 = u64.mul.wrapping b k",
            "    let z:u64 = u64.add.wrapping a product", "    jump finish(z)",
            "  block high(a:u64,b:u64)", f"    let d:u64 = {delta}",
            "    let gap:u64 = u64.sub.wrapping b a",
            "    let z:u64 = u64.sub.wrapping gap d", "    jump finish(z)",
            "  block finish(z:u64)", "    let mask:u64 = 255",
            "    let byte:u64 = u64.and z mask", f"    let n:u32 = {shift}",
            "    let part:u64 = u64.shr byte n", f"    let salt:u64 = {salt}",
            "    let result:u64 = u64.xor part salt",
        ]
    else:
        prev = "x"
        for j in range(STEPS[i - 6]):
            op = r.choice(("xor", "add.wrapping", "sub.wrapping", "mul.wrapping"))
            value = r.choice((3, 5, 7)) if op == "mul.wrapping" else r.randint(1, 63)
            lines += [f"    let k{j}:u64 = {value}", f"    let v{j}:u64 = u64.{op} {prev} k{j}"]
            prev = f"v{j}"
        lines += ["    let mask:u64 = 255", f"    let result:u64 = u64.and {prev} mask"]
    return dict(id=name, x=x, source="\n".join([*lines, "    return result", "end", ""]),
                instruction="Predict the exact unsigned integer returned by main(x). Do not run the program or use a calculator.")


def prompts(seed):
    result = {name: dict(id=name, parameters=signature, task=spec,
                         instruction="Write a complete pure AILIG 0.3 module. Export main with exactly these parameters and return u64. Use no external effects.")
              for name, (signature, spec) in SPECS.items()}
    for i in range(12):
        name = f"P{i+1:02}"
        result[name] = predict_source(name, rng(seed, name), i)
    for i, arm in enumerate(ARMS):
        hidden = rng(seed, arm).randrange(4)
        for j in range(4):
            name = f"R{4*i+j+1:02}"
            result[name] = repair_prompt(name, arm, rng(seed, name), j == hidden)
    return result


def seal(seed):
    return dict(base=BASE, seed_sha256=hashlib.sha256(bytes.fromhex(seed)).hexdigest(),
                prompts={k: canonical_hash(v) for k, v in prompts(seed).items()},
                protocol="One answer per prompt before evaluation. Exact functional output, unique edit or justified abstention. Report retries separately.")


def answer_path(name):
    return DOCS / "first" / (name + (".ailig" if name in SPECS else ".json"))
