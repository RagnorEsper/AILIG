"""Grow a ten-module instruction set one concrete branch at a time."""
ARGS = "code:u64,x:u64,y:u64,z:u64"
VALUES = "code,x,y,z"
INVALID = "    let invalid:u64 = 18446744073709551615\n    return invalid\nend\n"
NAMES = tuple(f"fused.unit{i}" for i in range(10))


def head(name):
    return f"ailig 0.3\nmodule {name}\nprofile pure\n"


def binary(op, a, b, dest):
    token = ("add.wrapping", "sub.wrapping", "mul.wrapping", "and", "or", "xor",
             "and", "or", "and", "or")[op]
    prefix, postfix = "", ""
    if op >= 8:
        prefix = f"    let inv{dest}:u64 = u64.not {b}\n"
        b = "inv"+dest
    if op in (6, 7):
        postfix = f"    let {dest}:u64 = u64.not tmp{dest}\n"
        dest = "tmp"+dest
    return prefix + f"    let {dest}:u64 = u64.{token} {a} {b}\n" + postfix


def unit(group, count):
    text = head(NAMES[group])+f"export fn main({ARGS}) -> u64\n  block entry({ARGS})\n"
    for i in range(count):
        code = group*10+i
        text += f"""    let tag:u64 = {code}
    let hit:bool = u64.eq code tag
    branch hit then compute{i}(x,y,z) else next{i}({VALUES})
  block compute{i}(x:u64,y:u64,z:u64)
"""
        text += binary(group, "x", "y", "partial") + binary(i, "partial", "z", "answer")
        text += f"    return answer\n  block next{i}({ARGS})\n"
    return text + INVALID


def dispatch():
    text = head("fused.dispatch")
    for name in NAMES:
        text += f"import {name}.main({ARGS}) -> u64\n"
    text += f"export fn main({ARGS}) -> u64\n  block entry({ARGS})\n"
    for i, name in enumerate(NAMES):
        text += f"""    let limit:u64 = {10*(i+1)}
    let hit:bool = u64.lt code limit
    branch hit then run{i}({VALUES}) else next{i}({VALUES})
  block run{i}({ARGS})
    let result:u64 = call {name}.main code x y z
    return result
  block next{i}({ARGS})
"""
    return text + INVALID
