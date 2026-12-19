"""Check the semantic projection used by the initial M3 lowering fixtures."""

import re


# fixture opcode -> (requires terminal traps, required rule)
RULES = {
    "int.add.checked": (True, "integer-add-with-overflow-trap"),
    "int.add.wrapping": (False, "integer-add-truncate"),
    "int.add.saturating": (False, "integer-add-clamp"),
    "call.direct": (False, "direct-ailig-call"),
    "call.table": (True, "closed-table-call-with-bounds-trap"),
    "abort": (True, "terminal-trap"),
}


def check_steps(projected_cir, plan, *, terminal_traps):
    """Compare ordered CIR sites with the corresponding planned rules."""
    if type(terminal_traps) is not bool:
        raise ValueError("terminal trap configuration must be boolean")
    if len(projected_cir) != len(plan):
        raise ValueError("missing or extra lowering step")
    seen = set()
    for source, step in zip(projected_cir, plan, strict=True):
        site, opcode = source
        if site in seen:
            raise ValueError(f"duplicate CIR site: {site}")
        seen.add(site)
        if opcode not in RULES:
            raise ValueError(f"unsupported opcode at {site}")
        requires_trap, rule = RULES[opcode]
        if tuple(step) != (site, rule):
            raise ValueError(f"incorrect lowering rule at {site}")
        if requires_trap and not terminal_traps:
            raise ValueError(f"terminal trap configuration required at {site}")


def check_link(exports, imports):
    """Match symbol and semantic signature identities under one fixed target ABI."""
    by_symbol = {}
    for symbol, signature in exports:
        if symbol in by_symbol:
            raise ValueError(f"duplicate export: {symbol}")
        _check_signature(signature)
        by_symbol[symbol] = signature
    for symbol, signature in imports:
        _check_signature(signature)
        if symbol not in by_symbol:
            raise ValueError(f"unresolved import: {symbol}")
        if by_symbol[symbol] != signature:
            raise ValueError(f"incompatible signature: {symbol}")


def _check_signature(signature):
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
        raise ValueError("invalid signature identity")


# This adapter only accepts the straight-line, effect-free fixture subset.
# All other CIR forms fail before their lowering can be checked.
_CIR_ADDITIONS = {
    f"{sign}{width}.add.{mode}": f"int.add.{mode}"
    for sign in ("u", "i")
    for width in (8, 16, 32, 64)
    for mode in ("checked", "wrapping", "saturating")
}
_CIR_OPCODES = {**_CIR_ADDITIONS, "call.pure": "call.direct", "call.table": "call.table"}


def check_linked_cir(linked, plan, *, terminal_traps, source=None, source_map=None):
    """Validate linked CIR and compare its complete fixture operation records."""
    from ailig.memory_json_0_4 import equal
    from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3

    linked = validate_structured_linked_module_0_3(linked)
    if linked["interface"]["profile"] != "freestanding":
        raise ValueError("M3 target requires freestanding CIR")
    if (source is None) != (source_map is None):
        raise ValueError("source and source map must be supplied together")
    if source_map is not None:
        from ailig.g_profile_0_4 import validate_source_map

        mapping = validate_source_map(source_map, source)
        if mapping["linked_sha256"] != linked["linked_sha256"]:
            raise ValueError("source map belongs to another linked module")
    projected = []
    operations = []
    for body in linked["bodies"]:
        blocks = body["blocks"]
        if len(blocks) != 1 or blocks[0]["terminator"]["kind"] != "return":
            raise ValueError("fixture lowering requires one block with a return terminator")
        block = blocks[0]
        for operation in block["operations"]:
            site = f'{body["function"]}:{block["name"]}:{operation["id"]}'
            opcode = _CIR_OPCODES.get(operation["op"])
            if opcode is None or operation["effects"]:
                raise ValueError(f"unsupported CIR operation at {site}")
            projected.append((site, opcode))
            operations.append(operation)
    if len(plan) != len(operations):
        raise ValueError("missing or extra lowering step")
    for (site, _), operation, step in zip(projected, operations, plan, strict=True):
        if not isinstance(step, dict) or set(step) != {"site", "rule", "operation"}:
            raise ValueError(f"invalid plan step at {site}")
        if not equal(operation, step["operation"]):
            raise ValueError(f"plan operation differs from CIR at {site}")
    check_steps(
        projected,
        [(step["site"], step["rule"]) for step in plan],
        terminal_traps=terminal_traps,
    )
