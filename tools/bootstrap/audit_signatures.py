"""Targeted signature, parameter record and payload differentials."""
import argparse
from pathlib import Path

from tools.bootstrap.compare_readers import compare


def module(header, body):
    return ("ailig 0.3\nmodule test\nprofile pure\n" + header + "\n" +
            body + "\nend\n").encode()


def check(reference, candidate):
    readers = tuple(Path(p).resolve(strict=True) for p in (reference, candidate))
    if readers[0].samefile(readers[1]):
        raise ValueError("supply two distinct readers")
    total = 0
    # Record layout crosses the first 4-byte name prefix, subsequent
    # 8-byte chunks, and the final four bytes of the 96-byte name.
    for length in (1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 63, 64, 65, 91, 92, 93, 95, 96):
        name = "a" * length
        args = f"{name}:u64,z:u64"
        src = module(f"export fn f({args}) -> u64",
                     f"  block entry({args})\n    return {name}")
        for mode in ("--validate", "--cir", "--asm"):
            compare(readers, mode, src, f"name length {length}", mode!="--asm")
            total += 1
    for first, second in (("a", "ab"), ("aa", "ab"), ("a.long", "a.longer"),
                          ("a"*95, "a"*96), ("a"*95+"a", "a"*95+"b")):
        for left, right, valid in ((first, second, True), (second, first, False),
                                   (first, first, False)):
            args = f"{left}:u64,{right}:u64"
            src = module(f"export fn f({args}) -> u64",
                         f"  block entry({args})\n    return {left}")
            compare(readers, "--validate", src, (left,right), valid, reject=not valid)
            total += 1
    # Keep the function header valid and mutate only the entry or target
    # block header, independently exercising the synthetic fn/bool path.
    for args, valid in (("a:u64,b:u64", True), ("a:u64,aa:u64", True),
                        ("z:u64,a:u64", False), ("a:u64,a:u64", False),
                        ("a:u64", False), ("a:u64,b:u32", False),
                        ("a:u64,b:u64,c:u64", False)):
        src = module("export fn f(x:u64,y:u64) -> u64",
                     f"  block entry({args})\n    return a")
        compare(readers, "--validate", src, ("block",args), valid, reject=not valid)
        total += 1
    for type_, literal, valid in [
        ("string<0>", '""', True), ("string<3>", '"abc"', True),
        ("string<3>", '"abcd"', False), ("string<4>", '"éé"', True),
        ("string<3>", '"éé"', False), ("string<4>", r'"\u20ac"', True),
        ("string<3>", r'"\ud83d\ude00"', False),
        ("string<4>", r'"\ud83d\ude00"', True),
        ("char", 'char"é"', True), ("char", 'char"ab"', False),
        ("char", r'char"\ud800"', False), ("char", r'char"\ud800\udc00"', True),
        ("bytes<0>", 'bytes""', True), ("bytes<1>", 'bytes"_w"', True),
        ("bytes<1>", 'bytes"AB"', False), ("bytes<1>", 'bytes"AAAA"', False),
        ("bytes<2>", 'bytes"-_8"', True), ("bytes<3>", 'bytes"Zm9v"', True),
        ("bytes<4>", 'bytes"AA=="', False)
    ]:
        src = module(f"export fn f(x:u8) -> {type_}",
                     f"  block entry(x:u8)\n    let value:{type_} = {literal}\n    return value")
        compare(readers, "--validate", src, (type_,literal), valid, reject=not valid)
        total += 1
    for capacity in ("0", "1", "12", "1024", "1048576", "1048577", "", "9999999999999999999999"):
        type_ = f"bytes<{capacity}>"
        src = module(f"export fn f(x:{type_}) -> {type_}",
                     f"  block entry(x:{type_})\n    return x")
        compare(readers, "--validate", src, capacity, False)
        total += 1
    print(f"PASS: {total} targeted signature/parameter/payload comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    check(args.reference, args.candidate)
