"""Experimental fixed-width systems integer extension; outside the shared freeze."""
from ailig.validator import ValidationError

KINDS = tuple(f"{s}{w}" for s in "ui" for w in (8, 16, 32, 64, 128))
BINARY = ("and", "or", "xor", "shl", "shr", "rem") + tuple(
    f"{op}.{mode}" for op in ("add", "sub", "mul") for mode in ("wrapping", "saturating"))
OPERATIONS = {f"{k}.{op}" for k in KINDS for op in BINARY + ("not",)} | {
    f"{k}.to-{target}.{mode}" for k in KINDS for target in KINDS
    for mode in ("checked", "wrapping", "saturating")}


def bounds(kind):
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValidationError("$.kind", "unsupported integer type")
    width = int(kind[1:])
    return (-(1 << (width-1)), (1 << (width-1))-1) if kind[0] == "i" else (0, (1 << width)-1)


def integer(kind, value, path):
    lo, hi = bounds(kind)
    if type(value) is not int or not lo <= value <= hi:
        raise ValidationError(path, "integer outside type")
    return value


def narrow(kind, value, mode):
    if mode not in {"checked", "saturating", "wrapping"}:
        raise ValidationError("$.mode", "unsupported conversion mode")
    lo, hi = bounds(kind)
    if mode == "checked":
        if not lo <= value <= hi:
            raise ValidationError("$.execution", "integer conversion overflow")
        return value
    if mode == "saturating": return min(hi, max(lo, value))
    width = int(kind[1:]); value %= 1 << width
    return value - (1 << width) if kind[0] == "i" and value > hi else value


def evaluate(kind, operation, left, right=0):
    bounds(kind)
    if not isinstance(operation, str) or f"{kind}.{operation}" not in OPERATIONS:
        raise ValidationError("$.operation", "unsupported integer operation")
    left = integer(kind, left, "$.left")
    if operation.startswith("to-"):
        target, mode = operation[3:].split(".")
        return narrow(target, left, mode)
    if operation == "not": return narrow(kind, ~left, "wrapping")
    if operation in {"shl", "shr"}:
        integer("u32", right, "$.right")
        if right >= int(kind[1:]):
            raise ValidationError("$.right", "shift count outside width")
        return narrow(kind, left << right if operation == "shl" else left >> right, "wrapping")
    right = integer(kind, right, "$.right")
    if operation == "rem":
        if right == 0: raise ValidationError("$.right", "remainder by zero")
        q = abs(left) // abs(right)
        if (left < 0) != (right < 0): q = -q
        return left - q * right
    if operation in {"and", "or", "xor"}:
        v = {"and": lambda: left & right, "or": lambda: left | right,
             "xor": lambda: left ^ right}[operation]()
        return narrow(kind, v, "wrapping")
    op, mode = operation.split(".")
    value = {"add": lambda: left + right, "sub": lambda: left - right,
             "mul": lambda: left * right}[op]()
    return narrow(kind, value, mode)


def types(opcode):
    if opcode not in OPERATIONS: raise ValidationError("$.op", "unsupported integer operation")
    kind, suffix = opcode.split(".", 1)
    node = lambda k: {"kind": "primitive", "name": k}
    if suffix.startswith("to-"): return [node(kind)], node(suffix[3:].split(".")[0])
    if suffix == "not": return [node(kind)], node(kind)
    return [node(kind), node("u32" if suffix in {"shl", "shr"} else kind)], node(kind)


def signature(opcode, names, inputs, out_names, outputs, path):
    incoming, outgoing = types(opcode)
    if (names != (["value"] if len(incoming) == 1 else ["left", "right"])
            or inputs != incoming or out_names != ["value"] or outputs != [outgoing]):
        raise ValidationError(path, "systems integer signature mismatch")


def execute(opcode, inputs):
    incoming, _ = types(opcode)
    kind, suffix = opcode.split(".", 1)
    if len(incoming) == 1: return evaluate(kind, suffix, inputs["value"])
    return evaluate(kind, suffix, inputs["left"], inputs["right"])
