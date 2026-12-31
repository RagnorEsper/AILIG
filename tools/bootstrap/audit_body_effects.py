"""Functional CLI control for resumed body/flow effect requests."""
import argparse
from pathlib import Path

from tools.bootstrap.compare_readers import compare


def module(functions):
    return ("ailig 0.3\nmodule test\nprofile pure\n"+functions+"\n").encode()


def check(reference, candidate):
    readers=tuple(Path(p).resolve(strict=True) for p in (reference,candidate))
    if readers[0].samefile(readers[1]):
        raise ValueError("distinct control and candidate required")
    total=0
    def case(src,valid,label):
        nonlocal total
        compare(readers,"--validate",src,label,valid,reject=not valid)
        total+=1
    for dtype in ("u8","u64","i8","i128"):
        for op in ("add","sub","mul"):
            for mode in ("checked","wrapping","saturating"):
                prefix=f"export fn f(a:{dtype},b:{dtype}) -> {dtype}\n  block entry(a:{dtype},b:{dtype})\n"
                for spelling,operands,valid in ((f"{dtype}.{op}.{mode}","a b",True),
                    (f"{dtype}.{op}.{mode}","a missing",False),
                    (f"{dtype}.{op}.{mode}","a",False),
                    (f"{dtype}.{op}.{mode}","a b a",False),
                    (f"{dtype}.{op}.unknown","a b",False)):
                    src=module(prefix+f"    let z:{dtype} = {spelling} {operands}\n    return z\nend")
                    case(src,valid,(dtype,op,mode,spelling,operands))
    for name,spelling,out,valid in (
        ("i128","i128.to-u8.saturating","u8",True),("u64","u64.to-u32.checked","u32",True),
        ("u8","u8.to-i128.checked","i128",True),("u8","u8.to-i128","i128",False),
        ("u8","i8.to-i128.checked","i128",False),("u64","u64.not","u64",True),
        ("u64","u64.not.checked","u64",False),("bool","bool.not","bool",True),
        ("bool","bool.not.extra","bool",False)):
        src=module(f"export fn f(x:{name}) -> {out}\n  block entry(x:{name})\n"
                   f"    let z:{out} = {spelling} x\n    return z\nend")
        case(src,valid,spelling)
    for term,valid in (
        ("jump first.long(a,b)",True),("jump second.long()",True),
        ("jump first.long(a)",False),("jump first.long(a,b,a)",False),
        ("jump first.long(b,a)",False),("jump first.long(missing,b)",False),
        ("jump second.long(a)",False),("jump missing()",False),
        ("branch b then first.long(a,b) else second.long()",True),
        ("branch b then second.long() else first.long(a,b)",True),
        ("branch a then first.long(a,b) else second.long()",False),
        ("branch missing then first.long(a,b) else second.long()",False),
        ("branch b then second.long() else second.long()",False),
        ("branch b then first.long(a,b) else missing()",False),
        ("branch b then second.long() else first.long(b,a)",False),
        ("branch b then first.long(a) else second.long()",False)):
        # Declarations are reachable on all intentionally accepted paths.
        src="export fn f(a:u64,b:bool) -> u64\n  block entry(a:u64,b:bool)\n    "+term+"\n"
        if "first.long(" in term:
            src+="  block first.long(v:u64,w:bool)\n    return v\n"
        if "second.long(" in term:
            src+="  block second.long()\n    let n:u64 = 0\n    return n\n"
        case(module(src+"end"),valid,term)
    helpers=("fn choose(a:u64,b:bool) -> u64\n  block entry(a:u64,b:bool)\n    return a\nend\n"
             "fn empty() -> u64\n  block entry()\n    let n:u64 = 0\n    return n\nend\n"
             "fn identity.long(v:u64) -> u64\n  block entry(v:u64)\n    return v\nend\n")
    for lines,valid in (
        ("let z:u64 = call empty",True),("let z:u64 = call choose x y",True),
        ("let t:u64 = call empty\n    let z:u64 = call identity.long t",True),
        ("let call:u64 = 3\n    let z:u64 = call choose call y",True),
        ("let z:u64 = call choose y x",False),("let z:u64 = call choose x",False),
        ("let z:u64 = call empty x",False),("let z:u64 = call empty unknown",False),
        ("let z:u64 = call choose x unknown",False),("let z:u64 = call missing",False),
        ("let z:u64 = call",False),("let z:u64 = call identity.long 1",False),
        ("let z:u64 = call identity.long z",False),("let z:u64 = call identity.long x\n    let z:u64 = 3",False)):
        src=module(helpers+"export fn use(x:u64,y:bool) -> u64\n  block entry(x:u64,y:bool)\n    "+lines+"\n    return z\nend")
        case(src,valid,lines)
        if valid:
            raw=compare(readers,"--cir",src,lines)
            total+=1
            compare(readers,"--check-cir",raw,lines)
            total+=1
    print(f"PASS: {total} targeted body/flow/operation effect comparisons")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path);p.add_argument("candidate",type=Path)
    args=p.parse_args();check(args.reference,args.candidate)
