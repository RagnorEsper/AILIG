"""RFC 4648 symbol encoders. The driver frames bytes and handles padding."""
import base64
from functools import lru_cache
from tools.context2b.localize import DATA, require
from tools.context2b.pairs import select
from tools.context2b.coverage_eval import edit

OUT = DATA.with_name("rfc.json")
ROOT = "codec.dispatch"
NAMES = ("codec.hex", "codec.standard", "codec.extended", "codec.base")
WIDTH = (4, 5, 5, 6)
# Each run maps successive alphabet indices to successive ASCII values.
RUNS = (((10,48),(16,65)), ((26,65),(32,50)), ((10,48),(32,65)),
        ((26,65),(52,97),(62,48),(63,43),(64,47)))
# RFC 4648 section 10, in prefix order from empty input through foobar.
VECTORS = (
    ("","66","666F","666F6F","666F6F62","666F6F6261","666F6F626172"),
    ("","MY======","MZXQ====","MZXW6===","MZXW6YQ=","MZXW6YTB","MZXW6YTBOI======"),
    ("","CO======","CPNG====","CPNMU===","CPNMUOG=","CPNMUOJ1","CPNMUOJ1E8======"),
    ("","Zg==","Zm8=","Zm9v","Zm9vYg==","Zm9vYmE=","Zm9vYmFy"),
)
SCENARIOS = [
    [(0,"ascii0",49)],
    [(3,"ascii1",96)],
    [(1,"ascii1",48),(2,"ascii0",47)],
    [(0,"ascii1",66),(3,"ascii3",45)],
    [(1,"ascii0",64),(2,"ascii1",64),(3,"ascii2",50)],
    [(3,"ascii4",95)],
]
HEADER = """Fix incorrect decimal constants in this RFC 4648 ASCII encoder.
Modes 0..3 are Base16, Base32, Base32hex and standard Base64. Input is
the next 8 bits, left aligned in a byte. Return one line per fix: module
name, let variable, correct unsigned decimal value separated by spaces.
Some imports may be omitted. If insufficient return MORE. No tools or prose.
"""


def function(name, args, branches):
    lines = [f"export fn main({args}) -> u64"]
    for i, (limit, body) in enumerate(branches):
        label = "entry" if i == 0 else f"next{i}"
        lines.append(f"  block {label}({args})")
        if i+1 < len(branches):
            value = "mode" if name == ROOT else "index"
            forwarded = "mode,word" if name == ROOT else "index"
            lines.extend([f"    let limit{i}:u64 = {limit}",
                          f"    let test{i}:bool = u64.lt {value} limit{i}",
                          f"    branch test{i} then emit{i}({forwarded}) else next{i+1}({forwarded})",
                          f"  block emit{i}({args})"])
        lines.extend("    "+line for line in body)
    return "\n".join(lines)+"\nend\n"


def baseline():
    modules = {}
    for name, width, runs in zip(NAMES, WIDTH, RUNS):
        branches = []
        start = 0
        for i, (end, code) in enumerate(runs):
            branches.append((end, [f"let start{i}:u64 = {start}", f"let ascii{i}:u64 = {code}",
                                   f"let delta{i}:u64 = u64.sub.checked index start{i}",
                                   f"let out{i}:u64 = u64.add.checked delta{i} ascii{i}", f"return out{i}"]))
            start = end
        modules[name] = (f"ailig 0.3\nmodule {name}\nprofile pure\n"
                         "export fn main(word:u64) -> u64\n  block entry(word:u64)\n"
                         f"    let shift:u32 = {8-width}\n    let index:u64 = u64.shr word shift\n"
                         "    let result:u64 = call symbol index\n    return result\nend\n"
                         + function(name, "index:u64", branches).removeprefix("export ").replace("fn main(", "fn symbol("))
    imports = "".join(f"import {n}.main(word:u64) -> u64\n" for n in sorted(NAMES))
    calls = [(i+1, [f"let out{i}:u64 = call {n}.main word", f"return out{i}"]) for i,n in enumerate(NAMES)]
    return {ROOT: f"ailig 0.3\nmodule {ROOT}\nprofile pure\n"+imports+
            function(ROOT, "mode:u64,word:u64", calls), **modules}


def probes():
    result = {}
    for name, width, vectors in zip(NAMES, WIDTH, VECTORS):
        cases = []
        for size, expected in enumerate(vectors):
            bits = "".join(f"{b:08b}" for b in b"foobar"[:size])
            for offset, char in zip(range(0,len(bits),width), expected.rstrip("="), strict=True):
                cases.append(([int(bits[offset:offset+8].ljust(8,"0"),2)], ord(char)))
        result[name] = cases
    return result


def damaged(i):
    modules = baseline()
    for mode, var, bad in SCENARIOS[i]:
        edit(modules, NAMES[mode], var, RUNS[mode][int(var[-1])][1], bad)
    return modules


def exhaustive():
    encoders = (base64.b16encode, base64.b32encode, base64.b32hexencode, base64.b64encode)
    return {name: [([x], encode(bytes([x]))[0]) for x in range(256)]
            for name, encode in zip(NAMES, encoders, strict=True)}


@lru_cache(maxsize=32)
def _passes(name, source):
    """Only leaf modules with the fixed RFC byte contract are eligible."""
    if name not in NAMES:
        return False
    probe = {name: exhaustive()[name]}
    return name not in select({ROOT: "", name: source}, probe, root=ROOT)


def cached_view(modules):
    return {name: source for name, source in modules.items()
            if name == ROOT or not _passes(name, source)}


def prompt(i, arm, previous=None, *, reuse=False):
    modules = damaged(i)
    if arm in ("selected", "exhaustive", "verified") and previous is None:
        if reuse and arm == "verified":
            view = cached_view(modules)
        else:
            view = select(modules, probes() if arm == "selected" else exhaustive(), root=ROOT)
        if len(view)>1:
            modules = view
    note = ""
    if arm == "verified" and previous is None:
        omitted = sorted(set(NAMES) - set(modules))
        if omitted:
            note = ("Local tests verified all 256 byte inputs for each omitted module: "
                    + ", ".join(omitted) + ". These modules need no edits.\n")
    text = HEADER + note + "\n".join(modules.values())
    if previous is not None:
        text += "\nRetry with all modules. Previous response:\n"+previous
    return text


def correct(i, answer):
    expected = [f"{NAMES[m]} {var} {RUNS[m][int(var[-1])][1]}" for m,var,_ in SCENARIOS[i]]
    return sorted(answer.strip().splitlines()) == sorted(expected)
