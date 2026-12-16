"""Specialize validated memory CIR templates into atomic-only task plans."""
import json
import operator
from pathlib import Path

from ailig import g_memory_0_4, memory_cir_0_4
from ailig.memory_operations_0_4 import ATOMIC_CELL_ORDERS, U64
from ailig.shared_memory_0_4 import MAX_STEPS, _fields, explore_shared, lower_shared
from ailig.validator import canonical_bytes, canonical_hash

EFFECTS = ["memory", "synchronization"]


COMPARISONS = {"u64.eq": operator.eq, "u64.lt": operator.lt}


class _Paths:
    """Follow the bound path first, then replay every alternative for validation."""

    def __init__(self, argument):
        if type(argument) is not int or not 0 <= argument < 2**64:
            raise ValueError("expected u64 task argument")
        self.argument = argument
        self.pending = [()]
        self.origins = {}
        self.visited = {}
        self.budget = 65536
        self.paths = 0

    def begin(self):
        self.paths += 1
        if self.paths > 64:
            raise ValueError("shared path budget exceeded")
        self.prefix = self.pending.pop()
        self.choices = ()

    def choose(self, condition):
        index = len(self.choices)
        if index < len(self.prefix):
            choice = self.prefix[index]
        else:
            if index >= 64:
                raise ValueError("shared branch budget exceeded")
            self.pending.append(self.choices + (not condition,))
            choice = condition
        self.choices += (choice,)
        return "true_" if choice else "false_"

    def enter(self, context, block, refs):
        self.budget -= 1 + len(block["operations"])
        if self.budget < 0:
            raise ValueError("shared validation budget exceeded")
        key = (context, block["name"])
        if self.origins.setdefault(key, refs) != refs:
            raise ValueError("shared slot provenance differs at join")
        self.visited.setdefault(context, set()).add(block["name"])


def _compare(op, values, argument):
    operands = []
    for port in op["inputs"]:
        if "literal" in port:
            operands.append(port["literal"])
        elif values.get(port["source"]) == "argument":
            operands.append(argument)
        else:
            raise ValueError("condition depends on a runtime value")
    return COMPARISONS[op["op"]](*operands)


def specialize(module, bindings):
    """Resolve symbolic slots before execution. No reference handle crosses tasks."""
    memory_cir_0_4.validate(module)
    _fields(bindings, ("schema", "cells", "tasks"))
    interface = module["interface"]
    if (bindings["schema"] != "ailig.shared-bindings/0.1" or module["statics"]
            or interface["profile"] != "freestanding"):
        raise ValueError("expected freestanding shared templates without statics")
    cells, tasks = bindings["cells"], bindings["tasks"]
    if type(tasks) is not list or len(tasks) != 2 or type(cells) is not list or len(cells) not in (1, 2):
        raise ValueError("expected two tasks and one or two slots")
    for cell in cells:
        _fields(cell, ("name", "initial", "type"))
    names = [cell["name"] for cell in cells]
    bodies = {b["function"]: b for b in module["bodies"]}
    types = {t["type_sha256"]: t["type"] for t in interface["types"]}
    signatures = {f["name"]: types[f["type_sha256"]] for f in interface["functions"]}
    program = dict(schema="ailig.shared-tasks-x86-tso/0.1", profile="freestanding",
                   effects=EFFECTS.copy(), cells=cells, tasks=[])
    for task in tasks:
        _fields(task, ("function", "slots", "argument"))
        slots = task["slots"]
        if (task["function"] not in module["entrypoints"] or type(slots) is not list
                or len(slots) != len(names) or any(slots.count(n) != 1 for n in names)):
            raise ValueError("expected exported task and distinct slot bindings")
        paths = _Paths(task["argument"])
        while paths.pending:
            paths.begin()
            ops = []
            result = _inline(task["function"], slots, "argument", bodies, signatures, ops, paths, ())
            previous = None
            for item in ops:
                for port in ("expected", "value"):
                    if port in item and item[port] not in ("argument", previous):
                        raise ValueError("stale atomic operand")
                if item["op"] not in ("atomic.store", "atomic.fence"):
                    previous = item["id"]
            if result != previous:
                raise ValueError("stale atomic return")
            if paths.paths == 1:
                program["tasks"].append({"argument": task["argument"], "operations": ops, "return": result})
        for context, visited in paths.visited.items():
            if len(visited) != len(bodies[context[-1][0]]["blocks"]):
                raise ValueError("unvisited shared blocks")
    lower_shared(program)
    return program


def _inline(name, slots, argument, bodies, signatures, ops, paths, callers):
    if len(callers) >= 16:
        raise ValueError("shared call depth exceeded")
    context = callers + ((name, None),)
    signature = signatures[name]
    params = signature["parameters"]
    blocks = bodies[name]["blocks"]
    if (signature["effects"] != EFFECTS or signature["result"] != U64
            or len(params) != len(slots) + 1 or params[-1] != U64 or len(blocks) > 64
            or any(p.get("kind") != "reference" or p["access"] != "unique"
                   or p["target"] != U64 for p in params[:-1])):
        raise ValueError("expected bounded cell parameters and one u64 argument")
    table = {b["name"]: b for b in blocks}
    block = table[bodies[name]["entry_block"]]
    refs = {"param:" + p["name"]: s for p, s in zip(block["parameters"][:-1], slots, strict=True)}
    values = {"param:" + block["parameters"][-1]["name"]: argument}
    seen = set()
    start = len(ops)
    while True:
        if block["name"] in seen:
            raise ValueError("shared jump cycle")
        seen.add(block["name"])
        paths.enter(context, block, refs)
        conditions = {}
        for op in block["operations"]:
            code = op["op"]
            inputs = {p["name"]: p.get("source") for p in op["inputs"]}
            origin = op["id"] + ":value"
            if code in COMPARISONS:
                conditions[origin] = _compare(op, values, paths.argument)
                continue
            if code == "call.memory":
                args = [p.get("source") for p in op["inputs"]]
                if (op["ownership"] != "borrow" or len(args) < 2 or args[-1] not in values
                        or any(a not in refs for a in args[:-1])
                        or len(set(args[:-1])) != len(args) - 1):
                    raise ValueError("borrow requires distinct slots and a scalar operand")
                values[origin] = _inline(op["callee"], [refs[a] for a in args[:-1]],
                                         values[args[-1]], bodies, signatures, ops, paths,
                                         callers + ((name, (block["name"], op["id"])),))
                continue
            if len(ops) >= MAX_STEPS or code not in (*ATOMIC_CELL_ORDERS, "atomic.fence"):
                raise ValueError("expected bounded atomic-only task")
            item = dict(id=f"op{len(ops)}", op=code, order=op["order"])
            if code != "atomic.fence":
                if inputs["reference"] not in refs:
                    raise ValueError("unknown slot origin")
                item["cell"] = refs[inputs["reference"]]
            for port in ("expected", "value"):
                if port in inputs:
                    if inputs[port] not in values:
                        raise ValueError("expected task argument or atomic result")
                    item[port] = values[inputs[port]]
            if "failure_order" in op:
                item["failure_order"] = op["failure_order"]
            if code not in ("atomic.store", "atomic.fence"):
                values[origin] = item["id"]
            ops.append(item)
        term = block["terminator"]
        if term["kind"] == "return":
            break
        prefix = ""
        if term["kind"] == "branch":
            condition = term["condition"].get("source")
            if condition not in conditions:
                raise ValueError("expected a local, statically known comparison")
            prefix = paths.choose(conditions[condition])
        elif term["kind"] != "jump":
            raise ValueError("unsupported shared terminator")
        block = table[term[prefix + "target"]]
        next_refs, next_values = {}, {}
        for port, param in zip(term[prefix + "arguments"], block["parameters"], strict=True):
            source = port.get("source")
            target = "param:" + param["name"]
            if source in refs and refs[source] not in next_refs.values():
                next_refs[target] = refs[source]
            elif source in values:
                next_values[target] = values[source]
            else:
                raise ValueError("unknown or aliased jump argument")
        refs, values = next_refs, next_values
    if term["kind"] != "return" or term["value"].get("source") not in values:
        raise ValueError("expected atomic return")
    result = values[term["value"]["source"]]
    if result not in [op["id"] for op in ops[start:]]:
        raise ValueError("return must originate from an atomic operation")
    return result


def execute(module, bindings):
    receipt = {"schema": "ailig.shared-cir-receipt/0.1",
               "memory_module_sha256": module["memory_module_sha256"],
               "bindings_sha256": canonical_hash(bindings),
               "execution": explore_shared(specialize(module, bindings))}
    return dict(receipt, receipt_sha256=canonical_hash(receipt))


if __name__ == "__main__":
    import sys
    try:
        if len(sys.argv) != 3:
            raise ValueError("expected SOURCE BINDINGS")
        source = Path(sys.argv[1]).read_text(encoding="utf-8")
        raw = Path(sys.argv[2]).read_bytes()
        data = json.loads(raw)
        if canonical_bytes(data) != raw:
            raise ValueError("expected canonical bindings")
        print(canonical_bytes(execute(g_memory_0_4.compile(source), data)).decode())
    except (ValueError, OSError, RecursionError) as error:
        sys.exit(str(error))
