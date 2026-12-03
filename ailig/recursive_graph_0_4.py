"""Finite named graph bindings with typed relative-index indirection."""
from copy import deepcopy
import re
from ailig.validator import ValidationError, canonical_bytes

OPERATIONS = frozenset({"graph.length", "graph.empty", "graph.append", "graph.ref", "graph.get", "graph.set"})
PORTS = {"graph.length": ["graph"], "graph.empty": [], "graph.append": ["graph", "node"], "graph.ref": ["graph", "index"], "graph.get": ["graph", "reference"], "graph.set": ["graph", "node", "reference"]}
KINDS = {"graph", "graph-ref"}


def fail(message):
    raise ValidationError("$.graph", message)


def transform(body, edge):
    count = 0
    edges = 0
    def visit(node, depth):
        nonlocal count, edges
        count += 1
        if count > 128 or depth > 16 or not isinstance(node, dict):
            fail("graph body exceeds structural policy")
        kind = node.get("kind")
        if kind == "graph-edge":
            edges += 1
            if edges > 16: fail("graph body exceeds 16 edge positions")
            if set(node) != {"kind"}:
                fail("graph edge members differ")
            return deepcopy(edge)
        if kind not in {"primitive", "bytes", "string", "array", "tuple", "record", "variant", "option", "result"}:
            fail("unsupported graph body constructor")
        result = dict(node)
        if kind in {"array", "option"}:
            if kind == "array" and (type(node.get("length")) is not int or not 0 <= node["length"] <= 256):
                fail("graph array length exceeds 256")
            key = "element" if kind == "array" else "value"
            result[key] = visit(node.get(key), depth + 1)
        elif kind == "tuple":
            if not isinstance(node.get("elements"), list) or len(node["elements"]) > 128:
                fail("invalid graph tuple")
            result["elements"] = [visit(n, depth + 1) for n in node["elements"]]
        elif kind in {"record", "variant"}:
            key = "fields" if kind == "record" else "cases"
            if not isinstance(node.get(key), list) or len(node[key]) > 128 or any(not isinstance(n, dict) for n in node[key]):
                fail("invalid graph members")
            result[key] = [{**n, "type": visit(n.get("type"), depth + 1)} for n in node[key]]
        elif kind == "result":
            for key in ("ok", "error"):
                result[key] = visit(node.get(key), depth + 1)
        return result
    return visit(body, 0)


def body_width(node):
    kind = node["kind"]
    if kind == "graph-edge": return 4
    if kind == "primitive":
        name = node["name"]
        if name == "bool": return 1
        if name == "char": return 4
        if re.fullmatch(r"[uif](?:8|16|32|64|128)", name): return int(name[1:]) // 8
        fail("unsupported graph primitive")
    if kind == "bytes": return node["max_bytes"]
    if kind == "string": return node["max_utf8_bytes"]
    if kind == "array": return node["length"] * body_width(node["element"])
    if kind == "tuple": return sum(body_width(n) for n in node["elements"])
    if kind == "record": return sum(body_width(n["type"]) for n in node["fields"])
    if kind == "variant": return 1 + max((body_width(n["type"]) for n in node["cases"]), default=0)
    if kind == "option": return 1 + body_width(node["value"])
    if kind == "result": return 1 + max(body_width(node["ok"]), body_width(node["error"]))
    fail("unsupported graph width")


def validate_type(node):
    if not isinstance(node, dict) or set(node) != {"kind", "name", "capacity", "body"} or node.get("kind") not in KINDS:
        fail("graph binding members differ")
    if not isinstance(node["name"], str) or re.fullmatch(r"[a-z][a-z0-9._-]{0,95}", node["name"]) is None:
        fail("invalid graph name")
    if type(node["capacity"]) is not int or not 1 <= node["capacity"] <= 64:
        fail("graph capacity outside 1..64")
    if not isinstance(node["body"], dict) or node["body"].get("kind") not in {"record", "variant"}:
        fail("graph body must be a record or variant")
    ordinary = transform(node["body"], {"kind": "primitive", "name": "u32"})
    from ailig.validator import _validate_type_node
    _validate_type_node(ordinary, "pure", "$.graph.body", version=3)
    if len(canonical_bytes(node["body"])) > 4096 or body_width(node["body"]) > 1024:
        fail("graph body exceeds byte policy")
    return node


def reference_type(node):
    return {**node, "kind": "graph-ref"}


def view_type(node):
    validate_type(node)
    return transform(node["body"], reference_type(node))


def width(node):
    return 4 if node["kind"] == "graph-ref" else 4 + node["capacity"] * body_width(node["body"])


def indices(value, node):
    kind = node["kind"]
    if kind == "graph-edge": yield value["index"]
    elif kind == "array":
        for item in value: yield from indices(item, node["element"])
    elif kind == "tuple":
        for item, child in zip(value, node["elements"], strict=True): yield from indices(item, child)
    elif kind == "record":
        for field in node["fields"]: yield from indices(value[field["name"]], field["type"])
    elif kind == "variant":
        child = next(c["type"] for c in node["cases"] if c["name"] == value["case"])
        yield from indices(value["value"], child)
    elif kind == "option" and value["case"] == "some": yield from indices(value["value"], node["value"])
    elif kind == "result": yield from indices(value["value"], node[value["case"]])


def validate_value(value, node):
    if node["kind"] == "graph-ref":
        if not isinstance(value, dict) or set(value) != {"index"} or type(value["index"]) is not int or not 0 <= value["index"] < node["capacity"]:
            fail("graph reference index outside capacity")
        return value
    if not isinstance(value, dict) or set(value) != {"nodes"} or not isinstance(value["nodes"], list) or len(value["nodes"]) > node["capacity"]:
        fail("graph nodes exceed capacity or shape")
    from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
    view = view_type(node)
    for item in value["nodes"]:
        validate_typed_runtime_value_0_3(item, view, _depth=1)
        if any(index >= len(value["nodes"]) for index in indices(item, node["body"])):
            fail("dangling graph edge")
    return value


def signature(opcode, names, incoming, out_names, outgoing):
    if opcode not in OPERATIONS or names != PORTS[opcode] or out_names != ["value"] or len(outgoing) != 1:
        return False
    graph = outgoing[0] if opcode == "graph.empty" else incoming[0] if incoming else {}
    if graph.get("kind") != "graph": return False
    ref = reference_type(graph)
    view = view_type(graph)
    inputs = {"graph.length": [graph], "graph.empty": [], "graph.append": [graph, view], "graph.ref": [graph, {"kind":"primitive","name":"u32"}], "graph.get": [graph, ref], "graph.set": [graph, view, ref]}
    result = {"kind":"primitive","name":"u32"} if opcode == "graph.length" else ref if opcode == "graph.ref" else view if opcode == "graph.get" else graph
    return incoming == inputs[opcode] and outgoing == [result]


def execute(opcode, named, node):
    if opcode == "graph.empty": return {"nodes": []}
    graph = named["graph"]
    validate_value(graph, node)
    if opcode == "graph.length": return len(graph["nodes"])
    if opcode == "graph.append":
        if len(graph["nodes"]) == node["capacity"]: fail("graph capacity exhausted")
        result = {"nodes": deepcopy(graph["nodes"]) + [deepcopy(named["node"])]}
        return validate_value(result, node)
    index = named["index"] if opcode == "graph.ref" else named["reference"]["index"]
    if type(index) is not int or not 0 <= index < len(graph["nodes"]): fail("graph reference is absent")
    if opcode == "graph.ref": return {"index": index}
    if opcode == "graph.get": return deepcopy(graph["nodes"][index])
    if opcode == "graph.set":
        result = deepcopy(graph);result["nodes"][index] = deepcopy(named["node"])
        return validate_value(result, node)
    fail("unknown graph operation")


def contains(node):
    pending = [node]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            if value.get("kind") in KINDS: return True
            pending.extend(value.values())
        elif isinstance(value, list): pending.extend(value)
    return False
