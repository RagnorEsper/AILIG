"""Bounded SC and x86-64 TSO oracles for two atomic sequence sources."""
from collections import Counter
from itertools import combinations
from math import comb

from ailig.backends.x86_64_scalar_0_1 import (
    ATOMIC_SEQUENCE_SCHEMA, ATOMIC_SEQUENCE_SCALAR_OPS, _compile_atomic_source, _atomic_rule,
)
from ailig.memory_operations_0_4 import ATOMIC_FETCH_OPERATIONS
from ailig.systems_integer_0_4 import evaluate
from ailig.validator import canonical_hash

CELL = "atomic-cell-u64-wb"
MAX_STEPS = 16
MAX_SCHEDULES = 4096


def _task(source, count):
    if not isinstance(source, str) or len(source.encode()) > 65536:
        raise ValueError("expected up to 64 KiB of atomic source")
    cir, _ = _compile_atomic_source(source, "task.ailig")
    if (cir["schema"] != ATOMIC_SEQUENCE_SCHEMA or cir["profile"] != "freestanding"
            or cir["parameters"] != [CELL] * count + ["u64"] or cir["result"] != "u64"
            or cir["effects"] != ["synchronization"]):
        raise ValueError("expected matching shared cell signatures")
    previous = False
    for op in cir["operations"]:
        code = op["opcode"]
        fields = {"opcode"}
        operands = []
        if code in ATOMIC_SEQUENCE_SCALAR_OPS:
            if not previous:
                raise ValueError("scalar step requires previous result")
            operands.append("value")
        else:
            if op.get("order") != "seq_cst":
                raise ValueError("only seq_cst schedules are supported")
            fields.add("order")
            if code != "fence" and count == 2:
                fields.add("cell")
            if code == "compare-exchange":
                if op.get("failure_order", "seq_cst") != "seq_cst":
                    raise ValueError("CAS failure must be seq_cst")
                if "failure_order" in op:
                    fields.add("failure_order")
                operands.extend(("expected", "value"))
            elif code in ("store", "exchange") or "atomic." + code in ATOMIC_FETCH_OPERATIONS:
                operands.append("value")
            elif code not in ("load", "fence"):
                raise ValueError("unknown atomic operation")
        if fields.union(operands) != set(op):
            raise ValueError("unexpected atomic operands or cell selection")
        for field in operands:
            if op[field] != "argument" and not (previous and op[field] == "previous"):
                raise ValueError("unavailable operand")
        previous |= code not in ("store", "fence")
    if not previous:
        raise ValueError("task has no u64 result")
    return cir


def _step(op, cells, previous, argument):
    code = op["opcode"]
    if code == "fence":
        return previous
    value = argument if op.get("value") == "argument" else previous
    if code in ATOMIC_SEQUENCE_SCALAR_OPS:
        return evaluate("u64", code[4:], previous, value)
    index = op.get("cell", 0)
    old = cells[index]
    if code in ("store", "exchange"):
        cells[index] = value
    elif code == "compare-exchange":
        expected = argument if op["expected"] == "argument" else previous
        if old == expected:
            cells[index] = value
    elif code != "load":
        cells[index] = evaluate("u64", ATOMIC_FETCH_OPERATIONS["atomic." + code], old, value)
    return previous if code == "store" else old


def explore(sources, initial, arguments):
    """Initialize privately, share only for atomic steps and observe after both joins."""
    if not isinstance(sources, list) or len(sources) != 2:
        raise ValueError("expected two tasks")
    if (not isinstance(initial, list) or len(initial) not in (1, 2)
            or not isinstance(arguments, list) or len(arguments) != 2
            or any(type(x) is not int or not 0 <= x < 2**64 for x in initial + arguments)):
        raise ValueError("expected one or two u64 cells and two u64 arguments")
    tasks = [_task(source, len(initial)) for source in sources]
    steps = [task["operations"] for task in tasks]
    first = len(steps[0])
    total = first + len(steps[1])
    if total > MAX_STEPS or comb(total, first) > MAX_SCHEDULES:
        raise ValueError("schedule budget exceeded")
    counts = Counter()
    witnesses = {}
    for positions in combinations(range(total), first):
        schedule = [1] * total
        for pos in positions:
            schedule[pos] = 0
        cells = initial.copy()
        results = [None, None]
        cursor = [0, 0]
        for task in schedule:
            op = steps[task][cursor[task]]
            results[task] = _step(op, cells, results[task], arguments[task])
            cursor[task] += 1
        key = (*results, *cells)
        counts[key] += 1
        witnesses.setdefault(key, schedule)
    report = {
        "schema": "ailig.shared-sc/0.1", "tasks_sha256": [canonical_hash(t) for t in tasks],
        "initial": initial.copy(), "arguments": arguments.copy(), "schedules": sum(counts.values()),
        "outcomes": [{"results": list(k[:2]), "cells": list(k[2:]), "count": counts[k],
                      "witness": witnesses[k]} for k in sorted(counts)],
    }
    return {**report, "report_sha256": canonical_hash(report)}


def _fields(obj, expected):
    if type(obj) is not dict or set(obj) != set(expected):
        raise ValueError("invalid structured sharing fields")


def lower_shared(program):
    """Lower typed shared slots to the two ABI functions, without aliasing unique refs."""
    from ailig.memory_operations_0_4 import ATOMIC_CELL_ORDERS, identifier

    _fields(program, ("schema", "profile", "effects", "cells", "tasks"))
    tso = program["schema"] == "ailig.shared-tasks-x86-tso/0.1"
    if (program["schema"] not in ("ailig.shared-tasks/0.1", "ailig.shared-tasks-x86-tso/0.1") or program["profile"] != "freestanding"
            or program["effects"] != ["memory", "synchronization"]):
        raise ValueError("unsupported shared profile or effects")
    cells, tasks = program["cells"], program["tasks"]
    if type(cells) is not list or len(cells) not in (1, 2) or type(tasks) is not list or len(tasks) != 2:
        raise ValueError("expected one or two cells and two tasks")
    names = []
    for cell in cells:
        _fields(cell, ("name", "type", "initial"))
        if (cell["type"] != CELL or not identifier(cell["name"]) or cell["name"] in names
                or type(cell["initial"]) is not int or not 0 <= cell["initial"] < 2**64):
            raise ValueError("invalid or duplicate shared cell")
        names.append(cell["name"])
    sources = []
    for task in tasks:
        _fields(task, ("argument", "operations", "return"))
        if type(task["argument"]) is not int or not 0 <= task["argument"] < 2**64:
            raise ValueError("expected u64 argument")
        ops = task["operations"]
        if type(ops) is not list or not 1 <= len(ops) <= MAX_STEPS:
            raise ValueError("invalid task size")
        lines = ["ailig atomic sequence 0.1", "profile freestanding",
                 "signature (" + ", ".join([CELL] * len(cells) + ["u64"]) + ") -> u64",
                 "effect synchronization"]
        previous = None
        ids = {"argument"}
        for op in ops:
            if type(op) is not dict or not identifier(op.get("id")) or op["id"] in ids:
                raise ValueError("duplicate or invalid task operation")
            ids.add(op["id"])
            code = op.get("op")
            if not isinstance(code, str) or code not in (*ATOMIC_CELL_ORDERS, "atomic.fence"):
                raise ValueError("shared slots allow atomic operations only")
            fields = {"id", "op", "order"}
            order = op.get("order")
            if not tso and order != "seq_cst":
                raise ValueError("only seq_cst supported")
            rule = {"opcode": code[7:], "order": order}
            words = ["atomic", code[7:], order]
            if code == "atomic.compare-exchange":
                fields.update(("expected", "failure_order"))
                if not tso and op.get("failure_order") != "seq_cst":
                    raise ValueError("expected explicit seq_cst failure order")
                rule["failure_order"] = op.get("failure_order")
            _atomic_rule(rule)
            if code not in ("atomic.load", "atomic.fence"):
                fields.add("value")
            for port in ("expected", "value"):
                if port in fields:
                    source = op.get(port)
                    if source == "argument":
                        words.append("argument")
                    elif previous is not None and source == previous:
                        words.append("previous")
                    else:
                        raise ValueError("operand must be argument or latest u64 result")
            if code != "atomic.fence":
                fields.add("cell")
                if op.get("cell") not in names:
                    raise ValueError("unknown shared cell")
                if len(names) == 2:
                    words.append("cell" + str(names.index(op["cell"])))
            if "failure_order" in fields:
                words.append("failure=" + op["failure_order"])
            _fields(op, fields)
            if code not in ("atomic.store", "atomic.fence"):
                previous = op["id"]
            lines.append(" ".join(words))
        if previous is None or task["return"] != previous:
            raise ValueError("return must name latest u64 result")
        sources.append("\n".join(lines) + "\n")
    n, m = (len(t["operations"]) for t in tasks)
    if n + m > MAX_STEPS or comb(n + m, n) > MAX_SCHEDULES:
        raise ValueError("schedule budget exceeded")
    return sources


def explore_shared(program):
    sources = lower_shared(program)
    if program["schema"] == "ailig.shared-tasks-x86-tso/0.1":
        return _explore_tso(program, sources)
    result = explore(sources, [c["initial"] for c in program["cells"]],
                     [t["argument"] for t in program["tasks"]])
    receipt = {"schema": "ailig.shared-tasks-receipt/0.1",
               "program_sha256": canonical_hash(program), "exploration": result}
    return {**receipt, "receipt_sha256": canonical_hash(receipt)}


def _replace(pair, index, value):
    return (pair[0], value) if index else (value, pair[1])


def _transitions(state, steps, arguments):
    pc, memory, results, buffers = state
    for i in range(2):
        queue = buffers[i]
        if queue:
            addr, value = queue[0]
            flushed = list(memory)
            flushed[addr] = value
            yield f"flush{i}", (pc, tuple(flushed), results, _replace(buffers, i, queue[1:]))
        if pc[i] == len(steps[i]):
            continue
        op = steps[i][pc[i]]
        code, addr = op["opcode"], op.get("cell", 0)
        cells, result = list(memory), results[i]
        if code == "store" and op["order"] != "seq_cst":
            value = arguments[i] if op["value"] == "argument" else result
            queue += ((addr, value),)
        elif code == "load" and op["order"] != "seq_cst":
            result = next((v for a, v in reversed(queue) if a == addr), memory[addr])
        elif queue:
            # Current backend emits MFENCE, XCHG or locked RMW on these paths.
            continue
        else:
            result = _step(op, cells, result, arguments[i])
        yield f"step{i}", (_replace(pc, i, pc[i] + 1), tuple(cells),
                           _replace(results, i, result), _replace(buffers, i, queue))


def _explore_tso(program, sources, advance=None, max_states=65536):
    tasks = [_compile_atomic_source(s, "task.ailig")[0] for s in sources]
    steps = [t["operations"] for t in tasks]
    arguments = [t["argument"] for t in program["tasks"]]
    initial = tuple(c["initial"] for c in program["cells"])
    # Paths reaching the same state at the same depth have identical continuations.
    start = ((0, 0), initial, (None, None), ((), ()))
    frontier = {(start, ((), ())): (1, ())}
    counts, witnesses, states = Counter(), {}, 0
    while frontier:
        states += len(frontier)
        if states > max_states:
            raise ValueError("TSO state budget exceeded")
        following = {}
        for (state, live), (count, path) in frontier.items():
            pc, memory, results, buffers = state
            if pc == (len(steps[0]), len(steps[1])) and not any(buffers):
                key = results + memory
                counts[key] += count
                witnesses.setdefault(key, list(path))
                continue
            for action, target in _transitions(state, steps, arguments):
                next_live = live
                if advance is not None and action.startswith("step"):
                    task = int(action[-1])
                    observations = advance(task, pc[task], target[2][task], live[task])
                    if observations is None:
                        continue
                    next_live = _replace(live, task, observations)
                target = (target, next_live)
                previous, witness = following.get(target, (0, path + (action,)))
                following[target] = (previous + count, witness)
        frontier = following
    report = {"schema": "ailig.shared-x86-tso/0.1", "tasks_sha256": [canonical_hash(t) for t in tasks],
              "initial": list(initial), "arguments": arguments, "states": states,
              "schedules": sum(counts.values()),
              "outcomes": [{"results": list(k[:2]), "cells": list(k[2:]), "count": counts[k],
                            "witness": witnesses[k]} for k in sorted(counts)]}
    receipt = {"schema": "ailig.shared-tasks-x86-tso-receipt/0.1",
               "program_sha256": canonical_hash(program),
               "exploration": dict(report, report_sha256=canonical_hash(report))}
    return dict(receipt, receipt_sha256=canonical_hash(receipt))
