"""Line-oriented AILIG flow source. Imports resolve only against caller bindings."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import sys

from ailig import flow_base_0_5 as base, hosted_flow_0_4 as flow
from ailig.canonical import canonical_bytes, ValidationError


def compile(source, bindings=None):
    if type(source) is not str or len(source.encode()) > 65536 or not source.isascii():
        raise ValueError("expected bounded ASCII flow source")
    bindings = {} if bindings is None else bindings
    if type(bindings) is not dict:
        raise ValueError("expected Flow bindings object")
    rows = [(i,line.split("#",1)[0].split()) for i,line in enumerate(source.splitlines(),1)]
    rows = [(i,t) for i,t in rows if t]
    pos = 0

    def fail(message):
        line = rows[pos-1][0] if pos else 1
        raise ValidationError(f"line {line}",message)

    def take():
        nonlocal pos
        if pos == len(rows):
            fail("unexpected end")
        pos += 1
        return rows[pos-1][1]

    def number(token):
        if not re.fullmatch("0|[1-9][0-9]{0,19}",token):
            fail("expected unsigned decimal")
        return flow._uint(int(token))

    if take() != ["ailig","flow","0.5"]:
        fail("expected ailig flow 0.5")
    header = take()
    if len(header) != 2 or header[0] != "profile":
        fail("missing profile")
    profile = header[1]
    table = base.signatures(profile)
    imports, functions = {}, {}

    def block(depth):
        if depth > 12:
            fail("nesting limit")
        body = []
        while True:
            t = take()
            if t in (["end"],["else"]):
                if not body:
                    fail("empty block")
                return body,t[0]
            op = t[0]
            if op in table and len(t) in (1,2):
                arg = number(t[1]) if len(t)==2 else None
                base.check(profile,op,arg)
                body.append(dict(op="base",name=op,arg=arg))
            elif op in ("call","effect") and len(t)==2:
                body.append({"op":op,"function" if op=="call" else "import":flow._name(t[1])})
            elif op in ("repeat","if_eq") and len(t)==2:
                n = number(t[1])
                inner,term = block(depth+1)
                if op == "repeat":
                    body.append(dict(op=op,count=n,body=inner))
                else:
                    if term != "else":
                        fail("expected else")
                    other,term = block(depth+1)
                    body.append({"op":op,"value":n,"then":inner,"else":other})
                if term != "end":
                    fail("expected end")
            else:
                fail("invalid instruction or profile")

    while pos < len(rows):
        t = take()
        if t[0]=="import" and len(t)==3 and not functions:
            name = flow._name(t[1])
            if (profile != "hosted" or name in imports or name not in bindings
                    or t[2] not in flow.MODULES or type(bindings[name]) is not dict
                    or bindings[name].get("kind") != t[2]):
                fail("invalid effect binding")
            imports[name] = deepcopy(bindings[name])
        elif t[0]=="fn" and len(t)==2:
            name = flow._name(t[1])
            if name in functions:
                fail("duplicate function")
            functions[name],term = block(0)
            if term != "end":
                fail("unexpected else")
        else:
            fail("invalid declaration")
    if imports.keys() != bindings.keys():
        raise ValueError("undeclared Flow binding")
    program = dict(schema="ailig.flow/0.5",profile=profile,imports=imports,functions=functions)
    flow.validate(program)
    return program


def run(program):
    flow.validate(program)
    if program["imports"]:
        raise PermissionError("host imports require Journal.execute")
    return flow._run(program,None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["check","run"])
    parser.add_argument("source",type=Path)
    args = parser.parse_args()
    try:
        with args.source.open("rb") as stream:
            program = compile(stream.read(65537).decode())
        result = program if args.mode=="check" else run(program)
        print(canonical_bytes(result).decode())
        return int(result.get("status")=="base_error")
    except (ValueError,OSError) as exc:
        print(json.dumps(dict(status="error",reason=str(exc))),file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
