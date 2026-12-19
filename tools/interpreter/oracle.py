"""Stateful reference evaluator for the small assignment language."""
from random import Random
import operator
import re

OPS = {"+":operator.add, "-":operator.sub, "*":operator.mul, "/":operator.floordiv}


def step(env, text):
    match = re.fullmatch(r"([a-d])=([0-9a-d])(?:([+*/-])([0-9a-d]))?", text)
    if not match:
        return 1
    target, left, op, right = match.groups()
    def value(term):
        return int(term) if term.isdigit() else env.get(term)
    a = value(left)
    b = value(right) if op else 0
    if a is None or b is None:
        return 2
    if op == "/" and not b:
        return 3
    result = OPS[op](a,b) if op else a
    if not 0 <= result <= 4095:
        return 4
    env[target] = result
    return 0


def pack(env):
    return sum((v << (12*i)) | (1 << (48+i))
               for i,k in enumerate("abcd") if (v := env.get(k)) is not None)


def corpus(seed):
    scripts = [
        ["a=9","b=a*a","c=b/a","d=c+1","a=d","b=0","c=d/b","d=c-a","d=c"],
        ["a=b","c=d+1","b=0","c=b","a=5/2","a=a-3","b=a","a=a/0","d=a+1"],
        ["a=8","a=a*a","b=a*a","b=a-1","c=b*a","d=c+b","d=d+a","d=d+1","a=d"],
        ["a=1","","a","a:2","a=1+","a=2^3","e=1","b=z","a=b/0","a=3/0","b=a"],
        ["d=7","c=0","b=c/d","d=d*d","a=d*d","d=a*a","a=a-d","c=a/d"],
    ]
    rng = Random(seed)
    for _ in range(8):
        script = []
        for _ in range(16):
            expr = rng.choice("abcd")+"="+rng.choice("abcd0123456789")
            if rng.randrange(4):
                expr += rng.choice("+-*/")+rng.choice("abcd0123456789")
            script.append(expr)
        scripts.append(script)
    rows = []
    for script in scripts:
        env = {}
        program = []
        for text in script:
            code = step(env,text)
            program.append([text, pack(env) | (code << 56)])
        rows.append(program)
    return rows
