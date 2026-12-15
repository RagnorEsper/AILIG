"""Bounded sequential-consistency oracle for two atomic sequence sources."""
from collections import Counter
from itertools import combinations
from math import comb

from ailig.backends.x86_64_scalar_0_1 import (
    ATOMIC_SEQUENCE_SCHEMA, ATOMIC_SEQUENCE_SCALAR_OPS, _compile_atomic_source,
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
