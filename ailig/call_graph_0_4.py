"""Iterative DAG admission and bottom-up dependency order for reference analysis."""
from heapq import heapify, heappop, heappush
from ailig.validator import ValidationError

MAX_CALL_DEPTH = 64


def order(edges, path="$.bodies", subject="structured call graph"):
    parents = {name: [] for name in edges}
    remaining = {name: len(children) for name, children in edges.items()}
    for parent, children in edges.items():
        for child in children:
            if child not in parents:
                raise ValidationError(path, "graph target is missing")
            parents[child].append(parent)
    ready = [name for name in edges if not remaining[name]]
    heapify(ready)
    ordered = []
    while ready:
        child = heappop(ready)
        ordered.append(child)
        for parent in parents[child]:
            remaining[parent] -= 1
            if not remaining[parent]: heappush(ready, parent)
    if len(ordered) != len(edges):
        raise ValidationError(path, subject + " must be acyclic")
    return ordered


def validate(edges):
    depth = {}
    for name in order(edges):
        depth[name] = 1 + max((depth[child] for child in edges[name]), default=0)
        if depth[name] > MAX_CALL_DEPTH:
            raise ValidationError("$.bodies", "reference interpreter call depth exceeds 64")
    return depth


def blocks(body):
    edges = {}
    for block in body["blocks"]:
        term = block["terminator"]
        edges[block["name"]] = ([term["target"]] if term["kind"]=="jump" else [term["true_target"], term["false_target"]] if term["kind"]=="branch" else [])
    return order(edges, "$.blocks", "block graph")


def functions(bodies, roots=None):
    edges = {name: set() for name in bodies}
    for name, body in bodies.items():
        for block in body["blocks"]:
            for op in block["operations"]:
                if op["op"]=="call.pure": edges[name].add(op["callee"])
                elif op["op"]=="call.table": edges[name].update(op["callees"])
    if roots is not None:
        needed = set()
        pending = list(roots)
        while pending:
            name = pending.pop()
            if name in needed: continue
            needed.add(name)
            pending.extend(edges[name])
        edges = {name: edges[name] for name in needed}
    return order(edges)
