"""Target versions for the development control."""
from tools.chain.oracle import MAX, WIDTHS

RULES = [
    "add.wrapping x y", "sub.wrapping x y", "mul.wrapping x y", "and x y",
    "or x y", "xor x y", "not x", "sub.wrapping zero x", "and x y;not tmp",
    "or x y;not tmp", "xor x y;not tmp", "add.wrapping x one", "sub.wrapping x one",
    "add.wrapping x x", "mul.wrapping x x", "not y;and x tmp", "not y;or x tmp",
    "xor x one", "and x one", "and x one;xor tmp one", "or x zero", "or y zero",
    "xor x x", "or one zero", "or mask zero",
]
BASE = f"""ailig 0.3
module maintenance.alu
profile pure
export fn main(code:u64,x:u64,y:u64) -> u64
  block entry(code:u64,x:u64,y:u64)
    let invalid:u64 = {MAX}
    return invalid
end
"""


def source(version):
    if not 0 <= version <= 100:
        raise ValueError("version outside chain")
    if not version:
        return BASE
    head = BASE.split("    let invalid")[0]
    head += f"""    let limit:u64 = {version}
    let valid:bool = u64.lt code limit
    branch valid then width0(code,x,y) else reject(code)
  block reject(code:u64)
    let invalid:u64 = {MAX}
    return invalid
"""
    last = (version - 1) // 25
    for i in range(last+1):
        head += f"  block width{i}(code:u64,x:u64,y:u64)\n"
        if i < last:
            head += f"""    let bound:u64 = {25*(i+1)}
    let fits:bool = u64.lt code bound
    branch fits then run{i}(code,x,y) else width{i+1}(code,x,y)
  block run{i}(code:u64,x:u64,y:u64)
"""
        head += f"""    let base:u64 = {25*i}
    let op:u64 = u64.sub.wrapping code base
    let mask:u64 = {(1 << WIDTHS[i])-1}
    let result:u64 = call run mask op x y
    return result
"""
    head += "end\nfn run(mask:u64,op:u64,x:u64,y:u64) -> u64\n"
    for i, rule in enumerate(RULES[:version]):
        name = "entry" if not i else f"test{i}"
        head += f"  block {name}(mask:u64,op:u64,x:u64,y:u64)\n"
        if i+1 < min(version, 25):
            head += f"""    let tag:u64 = {i}
    let hit:bool = u64.eq op tag
    branch hit then apply{i}(mask,x,y) else test{i+1}(mask,op,x,y)
  block apply{i}(mask:u64,x:u64,y:u64)
"""
        for value, token in enumerate(("zero", "one")):
            if token in rule:
                head += f"    let {token}:u64 = {value}\n"
        if ";" in rule:
            first, rule = rule.split(";")
            head += f"    let tmp:u64 = u64.{first}\n"
        head += f"    let raw:u64 = u64.{rule}\n    let result:u64 = u64.and raw mask\n    return result\n"
    return head + "end\n"
