"""Materialize the public API and each version of its internal contracts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs/bank"


def guard(masked):
    args = "actual:u64,expected:u64" + (",mask:u64" if masked else "")
    mask = "    let mask:u64 = 255\n" if not masked else ""
    return f"""ailig 0.3
module bank.guard
profile pure
export fn main({args}) -> u64
  block entry({args})
{mask}    let full:u64 = 255
    let invalid:bool = u64.lt full actual
    let bits:u64 = u64.and mask full
    branch invalid then deny() else compare(actual,bits,expected)
  block compare(actual:u64,bits:u64,expected:u64)
    let delta:u64 = u64.xor actual expected
    let changed:u64 = u64.and delta bits
    let zero:u64 = 0
    let same:bool = u64.eq changed zero
    branch same then allow() else deny()
  block allow()
    let yes:u64 = 1
    return yes
  block deny()
    let no:u64 = 0
    return no
end
"""


def sources(version):
    if not 1 <= version <= 5:
        raise ValueError("unknown revision")
    packages = {"bench.store": (ROOT/"tools/bench/store.ailig").read_text(),
                "bank.index": (DATA/"index.ailig").read_text()}
    if version >= 2:
        packages["bank.guard"] = guard(version >= 3)
    if version >= 4:
        packages["bank.quota"] = (DATA/"quota.ailig").read_text()
    imports = []
    for name, text in sorted(packages.items()):
        signature = text.split("export fn main", 1)[1].splitlines()[0]
        imports.append(f"import {name}.main{signature}")
    params = "batch:u64,cancel:u64,expected:u64,key:u64,mask:u64,mode:u64,quota:u64,state:u64"
    root = "ailig 0.3\nmodule bank.transaction\nprofile pure\n" + "\n".join(imports)
    root += f"""
export fn main({params}) -> u64
  block entry({params})
    let one:u64 = 1
    let lookup:bool = u64.eq mode one
    branch lookup then read(key,state) else write(batch,cancel,expected,key,mask,mode,quota,state)
  block read(key:u64,state:u64)
    let result:u64 = call bank.index.main key state
    return result
  block write({params})
    let zero:u64 = 0
"""
    flag = "mode"
    if version >= 5:
        root += "    let flag:u64 = u64.or cancel mode\n"
        flag = "flag"
    root += f"    let active:bool = u64.eq {flag} zero\n"
    if version >= 2:
        extra = " mask" if version >= 3 else ""
        root += f"""    branch active then check(batch,expected,key,mask,quota,state) else abort(state)
  block check(batch:u64,expected:u64,key:u64,mask:u64,quota:u64,state:u64)
    let current:u64 = call bank.index.main key state
    let permit:u64 = call bank.guard.main current expected{extra}
    let one:u64 = 1
    let accepted:bool = u64.eq permit one
"""
    test = "accepted" if version >= 2 else "active"
    root += f"""    branch {test} then apply(batch,quota,state) else abort(state)
  block abort(state:u64)
    return state
  block apply(batch:u64,quota:u64,state:u64)
    let candidate:u64 = call bench.store.main batch state
"""
    if version >= 4:
        root += "    let final:u64 = call bank.quota.main candidate quota state\n    return final\n"
    else:
        root += "    return candidate\n"
    return root + "end\n", packages
