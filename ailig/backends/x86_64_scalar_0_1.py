"""Experimental M4 ELF64 emitter for scalar freestanding control flow."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from ailig import g_memory_0_4, g_profile_0_4, memory_cir_0_4, memory_operations_0_4
from ailig.call_graph_0_4 import order
from ailig.indirect_call_0_4 import targets
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.validator import ValidationError, canonical_bytes


TARGET_ABI_SHA256 = "817305f18e28c514b3096d084d0f88d854ee25f73d6b5cd7c141c9ece380e7a3"
DEFAULT_ENTRY_SYMBOL = "ailig_entry"
MAX_CIR_BYTES = 1 << 20
ARGUMENT_REGISTERS = ("%rdi", "%rsi", "%rdx", "%rcx", "%r8", "%r9")
SCALAR_LITERALS = frozenset({"const.u64", "const.u32", "const.bool"})
TRAPPING_INTEGER_OPS = frozenset({
    "u64.add.checked", "u64.sub.checked", "u64.mul.checked", "u64.div.checked",
    "u64.rem", "u64.shl", "u64.shr",
})
DIVISION = ("    cmpq $0, {right}", "    je {overflow}", "    xorq %rdx, %rdx", "    divq {right}")
SCALAR_RULES = {
    "u64.add.wrapping": ("    addq {right}, %rax",),
    "u64.add.saturating": ("    addq {right}, %rax", "    movq $-1, %rdx", "    cmovcq %rdx, %rax"),
    "u64.add.checked": ("    addq {right}, %rax", "    jc {overflow}"),
    "u64.sub.checked": ("    subq {right}, %rax", "    jc {overflow}"),
    "u64.mul.checked": ("    mulq {right}", "    jc {overflow}"),
    "u64.div.checked": DIVISION,
    "u64.rem": DIVISION + ("    movq %rdx, %rax",),
    "u64.shl": ("    movl {right}, %ecx", "    cmpl $64, %ecx", "    jae {overflow}", "    shlq %cl, %rax"),
    "u64.shr": ("    movl {right}, %ecx", "    cmpl $64, %ecx", "    jae {overflow}", "    shrq %cl, %rax"),
    "u64.sub.wrapping": ("    subq {right}, %rax",),
    "u64.sub.saturating": ("    subq {right}, %rax", "    movq $0, %rdx", "    cmovcq %rdx, %rax"),
    "u64.mul.wrapping": ("    imulq {right}, %rax",),
    "u64.mul.saturating": (
        "    mulq {right}", "    testq %rdx, %rdx", "    movq $-1, %rdx", "    cmovneq %rdx, %rax",
    ),
    "u64.and": ("    andq {right}, %rax",),
    "u64.or": ("    orq {right}, %rax",),
    "u64.xor": ("    xorq {right}, %rax",),
    "u64.eq": ("    cmpq {right}, %rax", "    sete %al", "    movzbl %al, %eax"),
    "u64.lt": ("    cmpq {right}, %rax", "    setb %al", "    movzbl %al, %eax"),
    "u64.le": ("    cmpq {right}, %rax", "    setbe %al", "    movzbl %al, %eax"),
    "u64.gt": ("    cmpq {right}, %rax", "    seta %al", "    movzbl %al, %eax"),
    "u64.ge": ("    cmpq {right}, %rax", "    setae %al", "    movzbl %al, %eax"),
}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _stack_layout(blocks):
    slots = {}
    slot = 0
    for name, block in blocks.items():
        block_slots = {}
        for parameter in block["parameters"]:
            block_slots["param:" + parameter["name"]] = f"{8 * slot}(%rsp)"
            slot += 1
        for operation in block["operations"]:
            block_slots[operation["id"] + ":value"] = f"{8 * slot}(%rsp)"
            slot += 1
        slots[name] = block_slots
    # CALL pushes a return address. Reserve a frame that realigns RSP before nested calls.
    frame_bytes = (8 * slot + 7) // 16 * 16 + 8
    return slots, frame_bytes


MEMORY_U64_BINARY = frozenset(("u64.add.wrapping", "u64.sub.wrapping", "u64.mul.wrapping", "u64.and", "u64.or", "u64.xor"))

def _buffer_assembly(body, signature, types, symbol, terminal_traps, laboratory_startup):
    """Straight-line memory 0.4. Keep pointer origins separate from scalar slots."""
    u64 = memory_operations_0_4.U64
    params = signature["parameters"]
    scalar_type = signature["result"]
    width = {"u64": 8, "u32": 4, "u8": 1}.get(scalar_type.get("name"))
    if width is None or (width != 8 and (len(params) != 2 or
            params[0].get("kind") != "reference" or params[0].get("target") != scalar_type)):
        raise ValueError("unsupported borrowed scalar width")
    if (len(params) not in (2, 3) or any(t != scalar_type for t in params[1:])
            or (len(params) == 3 and (params[0]["kind"] != "reference"
                or params[0]["target"]["kind"] != "array"))
            or signature["effects"] != ["memory"] or len(body["blocks"]) != 1):
        raise ValueError("buffer lowering requires one memory block and two arguments or a buffer and two u64s")
    if not terminal_traps:
        raise ValueError("buffer checks require terminal traps")
    block = body["blocks"][0]
    if block["terminator"]["kind"] != "return":
        raise ValueError("expected a straight-line buffer return")
    slots, frame = _stack_layout({block["name"]: block})
    slots = slots[block["name"]]
    if frame > 4096:
        raise ValueError("buffer frame exceeds 4096 bytes")
    lines = []
    scalars, refs, owned = {}, {}, set()
    trap = f"{symbol}_invalid_buffer"

    def reference(node):
        if node["kind"] != "reference" or node["access"] != "unique":
            raise ValueError("expected unique reference")
        target = node["target"]
        if target == scalar_type:
            return None
        if (target["kind"] == "array" and target["element"] == u64
                and 1 <= target["length"] <= 0x7fffffff):
            return target["length"]
        raise ValueError("expected u64 or fixed nonempty u64 array")

    def scalar(port):
        if types[port["type_sha256"]] != scalar_type:
            raise ValueError("expected u64 scalar")
        if "literal" in port:
            lines.append(f'    movabsq ${port["literal"]:#x}, %rax')
        elif port.get("source") in scalars:
            lines.append(f'    movq {scalars[port["source"]]}, %rax')
        else:
            raise ValueError("unknown scalar")

    def address(port):
        name = port.get("source")
        if name not in refs:
            raise ValueError("unknown or expired buffer reference")
        origin, length = refs[name]
        lines.append(f"    movq {slots[name]}, %rcx")
        return origin, length

    for index, param in enumerate(block["parameters"]):
        key = "param:" + param["name"]
        reg = ARGUMENT_REGISTERS[index]
        if params[index] == scalar_type:
            scalars[key] = slots[key]
        else:
            if laboratory_startup:
                raise ValueError("laboratory startup cannot supply a borrowed reference")
            length = reference(params[index])
            refs[key] = (key, length)
            lines.extend((f"    testq {reg}, {reg}", f"    jz {trap}",
                          f"    testq ${width-1}, {reg}", f"    jnz {trap}",
                          f"    movabsq ${(length or 1)*width-1}, %rax",
                          f"    addq {reg}, %rax", f"    jc {trap}"))
            if width == 4:
                lines.append("    movl %esi, %esi")
            elif width == 1:
                lines.append("    movzbl %sil, %esi")
        lines.append(f"    movq {reg}, {slots[key]}")

    for op in block["operations"]:
        code = op["op"]
        key = op["id"] + ":value"
        slot = slots[key]
        ports = {p["name"]: p for p in op["inputs"]}
        if width != 8 and code not in ("ref.load", "ref.store"):
            raise ValueError("narrow borrowed scalar supports only load and store")
        if code == "mem.alloc":
            length = reference(types[op["outputs"][0]["type_sha256"]])
            values = ports["value"].get("literal")
            if (op["storage"] != "stack" or op["representation"] != "native"
                    or length is None or not isinstance(values, list) or len(values) != length):
                raise ValueError("expected a literal stack array")
            start = frame
            frame += ((length + 1) // 2) * 16
            if frame > 4096:
                raise ValueError("buffer frame exceeds 4096 bytes")
            for i, value in enumerate(values):
                lines.extend((f"    movabsq ${value:#x}, %rax",
                              f"    movq %rax, {start+8*i}(%rsp)"))
            lines.extend((f"    leaq {start}(%rsp), %rax", f"    movq %rax, {slot}"))
            refs[key] = (key, length)
            owned.add(key)
        elif code in MEMORY_U64_BINARY:
            if width != 8 or any("source" not in ports[k] or ports[k]["source"] not in scalars
                                 for k in ("left", "right")):
                raise ValueError("buffer binary operation requires u64 scalar sources")
            scalar(ports["left"])
            lines.extend(rule.format(right=scalars[ports["right"]["source"]]) for rule in SCALAR_RULES[code])
            lines.append(f"    movq %rax, {slot}")
            scalars[key] = slot
        elif code == "ref.index":
            origin, length = address(ports["reference"])
            if length is None:
                raise ValueError("expected array reference")
            scalar(ports["index"])
            lines.extend((f"    cmpq ${length}, %rax", f"    jae {trap}",
                          "    leaq (%rcx,%rax,8), %rax", f"    movq %rax, {slot}"))
            refs[key] = (origin, None)
        elif code in ("ref.load", "ref.store"):
            _, length = address(ports["reference"])
            if length is not None:
                raise ValueError("index the array before scalar access")
            if code == "ref.store":
                scalar(ports["value"])
                lines.append({8: "    movq %rax, (%rcx)", 4: "    movl %eax, (%rcx)",
                              1: "    movb %al, (%rcx)"}[width])
            else:
                lines.extend(({8: "    movq (%rcx), %rax", 4: "    movl (%rcx), %eax",
                               1: "    movzbq (%rcx), %rax"}[width], f"    movq %rax, {slot}"))
                scalars[key] = slot
        elif code == "mem.free":
            root = ports["value"].get("source")
            if root not in owned:
                raise ValueError("cannot free a borrowed or expired buffer")
            owned.remove(root)
            refs = {k: v for k, v in refs.items() if v[0] != root}
        else:
            raise ValueError(f"unsupported buffer operation: {code}")
    if owned:
        raise ValueError("unreleased local buffer")
    scalar(block["terminator"]["value"])
    prefix = [".text", f".globl {symbol}", f".hidden {symbol}", f".type {symbol},@function",
              f"{symbol}:", f"    subq ${frame}, %rsp"]
    suffix = [f"    addq ${frame}, %rsp", "    ret", f"{trap}:", "    ud2",
              f".size {symbol},.-{symbol}", '.section .note.GNU-stack,"",@progbits']
    return ("\n".join(prefix + lines + suffix) + "\n").encode("ascii")


def _borrowed_module_provenance(bodies, signatures, types, entry):
    """Prove reference-result roots bottom-up. Block input loans are distinct
    per path; local masks detect aliases and entry masks summarize across joins."""
    u64 = memory_operations_0_4.U64
    ref = {"kind": "reference", "access": "unique", "region": "local", "target": u64}
    calls = {name: {op["callee"] for b in body["blocks"] for op in b["operations"]
                    if op["op"] == "call.memory"} for name, body in bodies.items()}
    returns = {}
    heap_frees = {}
    for name in order(calls, "$.bodies", "borrowed calls"):
        sig = signatures[name]
        if (sig["effects"] != ["memory"] or sig["parameters"] not in
                ([ref, u64], [ref, ref], [ref, ref, u64]) or sig["result"] not in (ref, u64)
                or (name == entry and sig["result"] != u64)):
            raise ValueError("unsupported borrowed callee signature")
        body = bodies[name]
        table = {b["name"]: b for b in body["blocks"]}
        edges = {b["name"]: [b["terminator"][k] for k in ("target", "true_target", "false_target")
                             if k in b["terminator"]] for b in body["blocks"]}
        start = body["entry_block"]
        incoming = {key: {} for key in table}
        incoming[start] = {"param:"+p["name"]: {i} for i,p in enumerate(table[start]["parameters"])
                           if types[p["type_sha256"]] == ref}
        allocations = {(b["name"], op["id"]): i+3 for i, (b,op) in enumerate(
            (b,op) for b in body["blocks"] for op in b["operations"] if op["op"] == "mem.alloc")}
        if len(allocations) > 5:
            raise ValueError("borrowed path allocation capacity")
        heap = any(op["op"] == "mem.alloc" and op["storage"] == "heap"
                   for b in body["blocks"] for op in b["operations"])
        if heap and (len(bodies) != 1 or name != entry or sig["parameters"] != [ref, u64]
                     or sig["result"] != u64):
            raise ValueError("heap ABI v1 requires one exported (ref,u64) function")
        heap_frees[name] = {}
        states = {start: (set(), {})}
        result_roots = set()
        for key in reversed(order(edges, "$.blocks", "borrowed provenance")):
            block = table[key]
            local = {"param:"+p["name"]: {i} for i,p in enumerate(block["parameters"])
                     if types[p["type_sha256"]] == ref}
            roots = {p: incoming[key].get(p,set()).copy() for p in local}
            live, owners = states[key]
            live = live.copy()
            owners = owners.copy()
            def check(src):
                if src not in roots or not roots[src] or not roots[src].issubset({0, 1} | live):
                    raise ValueError("borrowed reference lacks a live origin")
            for src in roots:
                check(src)
            for op in block["operations"]:
                code = op["op"]
                result = op["id"]+":value"
                ports = {p["name"]: p for p in op["inputs"]}
                if code == "mem.alloc":
                    expected = ("heap", "local", "native", "heap") if heap else (
                        "stack", "local", "native", None)
                    if (op["storage"], op["region"], op["representation"], op["capability"]) != expected:
                        raise ValueError("owned storage requires uniform local native storage and explicit heap capability")
                    identity = allocations[key, op["id"]]
                    local[result] = {identity}
                    roots[result] = {identity}
                    owners[result] = identity
                    live.add(identity)
                elif code == "mem.free":
                    src = ports["value"].get("source")
                    check(src)
                    if src not in owners or roots[src] != {owners[src]} or owners[src] not in live:
                        raise ValueError("free requires a live owned reference")
                    if heap:
                        heap_frees[name][key,op["id"]] = owners[src]-3
                    live.remove(owners[src])
                elif code in ("ref.load", "ref.store"):
                    check(ports["reference"].get("source"))
                if code != "call.memory":
                    continue
                callee = op["callee"]
                params = signatures[callee]["parameters"]
                if op["ownership"] != "borrow":
                    raise ValueError("borrowed path requires a borrow call")
                actual = {i:p.get("source") for i,p in enumerate(op["inputs"]) if params[i] == ref}
                seen = set()
                for arg in actual.values():
                    check(arg)
                    if arg not in local or seen.intersection(local[arg]):
                        raise ValueError("borrowed call aliases unique references")
                    seen.update(local[arg])
                if signatures[callee]["result"] == ref:
                    origin = returns[callee]
                    result = op["id"]+":value"
                    if not origin or not origin.issubset(actual):
                        raise ValueError("borrowed call result lacks a valid argument origin")
                    local[result] = set().union(*(local[actual[i]] for i in origin))
                    roots[result] = set().union(*(roots[actual[i]] for i in origin))
            term = block["terminator"]
            if term["kind"] == "return":
                if live:
                    raise ValueError("owned reference leaks at return")
                if sig["result"] == ref:
                    src = term["value"].get("source")
                    check(src)
                    result_roots.update(roots[src])
            targets = ([(term["target"],term["arguments"])] if term["kind"] == "jump" else
                       [(term["true_target"],term["true_arguments"]),
                        (term["false_target"],term["false_arguments"])] if term["kind"] == "branch" else [])
            for target, args in targets:
                seen = set()
                carried = {}
                for port, param in zip(args,table[target]["parameters"],strict=True):
                    if types[param["type_sha256"]] != ref:
                        continue
                    src = port.get("source")
                    check(src)
                    if src not in local or seen.intersection(local[src]):
                        raise ValueError("borrowed edge aliases unique references")
                    seen.update(local[src])
                    dest = "param:"+param["name"]
                    if src in owners:
                        carried[dest] = owners[src]
                    incoming[target].setdefault(dest,set()).update(roots[src])
                if set(carried.values()) != live:
                    raise ValueError("owned reference lost on edge")
                state = (live.copy(), carried)
                if target in states and states[target] != state:
                    raise ValueError("incompatible ownership at join")
                states[target] = state
        if sig["result"] == ref and not result_roots:
            raise ValueError("reference return missing origin")
        returns[name] = result_roots
    return heap_frees


def _borrowed_path_assembly(body, signature, types, symbol, terminal_traps, laboratory_startup, *, signatures=None, symbols=None, exported=True, stack_note=True, heap_frees=None):
    """Bounded DAG of scalar loans; disjoint slots make edge moves parallel-safe."""
    u64 = memory_operations_0_4.U64
    ref = {"kind": "reference", "access": "unique", "region": "local", "target": u64}
    boolean = {"kind": "primitive", "name": "bool"}
    blocks = body["blocks"]
    if (not terminal_traps or laboratory_startup or not blocks
            or body["entry_block"] != "entry" or blocks[0]["name"] != "entry"
            or [b["name"] for b in blocks] != sorted(b["name"] for b in blocks)
            or signature["effects"] != ["memory"] or signature["result"] not in (u64, ref)
            or signature["parameters"] not in ([ref, u64], [ref, ref], [ref, ref, u64])
            or (exported and signature["result"] != u64)):
        raise ValueError("borrowed path requires an ordered scalar loan DAG")
    if any(len(b["parameters"]) not in (2, 3) or len(b["operations"]) > 258-len(b["parameters"]) for b in blocks):
        raise ValueError("borrowed path capacity")
    if any(types[p["type_sha256"]] not in (u64, ref, boolean) for b in blocks for p in b["parameters"]):
        raise ValueError("borrowed path requires scalar or unique u64 reference ports")
    slots, _ = _stack_layout({b["name"]: b for b in blocks})
    count = sum(len(b["parameters"]) + len(b["operations"]) for b in blocks)
    storage = {(b["name"],op["id"]): f"{8*(count+i)}(%rsp)" for i,(b,op) in enumerate(
        (b,op) for b in blocks for op in b["operations"] if op["op"] == "mem.alloc")}
    heap = heap_frees is not None
    count += len(storage)
    grant = count*8
    if heap:
        symbol += "_heap_v1"
        count += 3
    frame = (8*count+7)//16*16+8
    if frame > 4096 or count > 510 or len(storage) > 5:
        raise ValueError("borrowed path frame capacity")
    trap = f"{symbol}_invalid_buffer"
    lines = [".text"]
    if exported:
        lines.extend((f".globl {symbol}", f".hidden {symbol}"))
    lines.extend((f".type {symbol},@function", f"{symbol}:", f"    subq ${frame}, %rsp"))
    for index, node in enumerate(signature["parameters"]):
        if node == ref:
            reg = ARGUMENT_REGISTERS[index]
            lines.extend((f"    testq {reg}, {reg}", f"    jz {trap}",
                          f"    testq $7, {reg}", f"    jnz {trap}",
                          "    movabsq $7, %rax", f"    addq {reg}, %rax", f"    jc {trap}"))
    if signature["parameters"][1] == ref:
        lines.extend(("    cmpq %rdi, %rsi", f"    je {trap}"))
    for index, param in enumerate(blocks[0]["parameters"]):
        lines.append(f'    movq {ARGUMENT_REGISTERS[index]}, {slots["entry"]["param:"+param["name"]]}')
    if heap:
        lines.extend(("    testq %rcx, %rcx", f"    jz {trap}",
                      "    testq %r8, %r8", f"    jz {trap}",
                      f"    movq %rdx, {grant}(%rsp)",
                      f"    movq %rcx, {grant+8}(%rsp)",
                      f"    movq %r8, {grant+16}(%rsp)"))
        lines.extend(f"    movq $0, {cell}" for cell in storage.values())
    indices = {b["name"]: i for i,b in enumerate(blocks)}
    for j, block in enumerate(blocks):
        loc = slots[block["name"]]
        available = {"param:"+p["name"]: types[p["type_sha256"]] for p in block["parameters"]}
        lines.append(f"{symbol}_block{j}:")
        def get(port, expected):
            name = port.get("source")
            if available.get(name) != expected:
                raise ValueError("borrowed path operand unavailable or mistyped")
            return loc[name]
        for op in block["operations"]:
            key = op["id"]+":value"
            ports = {p["name"]: p for p in op["inputs"]}
            if op["op"] == "call.memory":
                callee = op["callee"]
                if (signatures is None or callee not in signatures or op["ownership"] != "borrow"):
                    raise ValueError("borrowed path requires a declared borrow call")
                target = signatures[callee]
                if (target["effects"] != ["memory"] or target["result"] not in (u64, ref)
                        or target["parameters"] not in ([ref, u64], [ref, ref], [ref, ref, u64])):
                    raise ValueError("unsupported borrowed callee signature")
                left = get(ports["arg0000"], ref)
                right = get(ports["arg0001"], target["parameters"][1])
                if target["parameters"][1] == ref and left == right:
                    raise ValueError("borrowed call duplicates unique reference")
                lines.extend((f"    movq {left}, %rdi", f"    movq {right}, %rsi"))
                if len(target["parameters"]) == 3:
                    lines.append(f'    movq {get(ports["arg0002"],u64)}, %rdx')
                lines.extend((f"    call {symbols[callee]}", f"    movq %rax, {loc[key]}"))
                available[key] = target["result"]
            elif op["op"] == "const.value":
                port = ports["literal"]
                if types[port["type_sha256"]] != u64 or "literal" not in port:
                    raise ValueError("borrowed path constant requires u64 literal")
                lines.extend((f'    movabsq ${port["literal"]:#x}, %rax', f"    movq %rax, {loc[key]}"))
                available[key] = u64
            elif op["op"] in MEMORY_U64_BINARY or op["op"] in ("u64.eq", "u64.lt", "u64.le", "u64.gt", "u64.ge"):
                left, right = get(ports["left"],u64), get(ports["right"],u64)
                lines.append(f"    movq {left}, %rax")
                lines.extend(SCALAR_RULES[op["op"]][i].format(right=right, overflow=trap)
                             for i in range(len(SCALAR_RULES[op["op"]])))
                lines.append(f"    movq %rax, {loc[key]}")
                available[key] = u64 if op["op"] in MEMORY_U64_BINARY else boolean
            elif op["op"] == "mem.alloc":
                cell = storage[block["name"], op["id"]]
                initial = get(ports["value"],u64)
                if heap:
                    lines.extend((f"    movq {grant}(%rsp), %rdi",
                                  "    movq $8, %rsi", "    movq $8, %rdx",
                                  f"    call *{grant+8}(%rsp)",
                                  "    testq %rax, %rax", f"    jz {trap}",
                                  "    testq $7, %rax", f"    jnz {trap}",
                                  "    cmpq 0(%rsp), %rax", f"    je {trap}"))
                    for previous in storage.values():
                        lines.extend((f"    cmpq {previous}, %rax", f"    je {trap}"))
                    lines.extend((f"    movq %rax, {cell}", f"    movq %rax, {loc[key]}",
                                  f"    movq {initial}, %rcx", "    movq %rcx, (%rax)"))
                else:
                    lines.extend((f"    movq {initial}, %rax", f"    movq %rax, {cell}",
                                  f"    leaq {cell}, %rax", f"    movq %rax, {loc[key]}"))
                available[key] = ref
            elif op["op"] == "mem.free":
                pointer = get(ports["value"], ref)
                if heap:
                    cell = list(storage.values())[heap_frees[block["name"],op["id"]]]
                    lines.extend((f"    movq {grant}(%rsp), %rdi", f"    movq {pointer}, %rsi",
                                  "    movq $8, %rdx", "    movq $8, %rcx",
                                  f"    call *{grant+16}(%rsp)", "    testq %rax, %rax",
                                  f"    jnz {trap}", f"    movq $0, {cell}"))
            elif op["op"] in ("ref.load", "ref.store"):
                lines.append(f'    movq {get(ports["reference"],ref)}, %rcx')
                if op["op"] == "ref.load":
                    lines.extend(("    movq (%rcx), %rax", f"    movq %rax, {loc[key]}"))
                    available[key] = u64
                else:
                    lines.extend((f'    movq {get(ports["value"],u64)}, %rax', "    movq %rax, (%rcx)"))
            else:
                raise ValueError("unsupported borrowed path operation")
        term = block["terminator"]
        def edge(target_name, arguments):
            if target_name not in indices:
                raise ValueError("unknown borrowed target")
            target = blocks[indices[target_name]]
            seen = set()
            for port, param in zip(arguments, target["parameters"], strict=True):
                expected = types[param["type_sha256"]]
                src = get(port, expected)
                if expected == ref:
                    if src in seen:
                        raise ValueError("borrowed path duplicates unique reference")
                    seen.add(src)
                dest = slots[target["name"]]["param:"+param["name"]]
                lines.extend((f"    movq {src}, %rax", f"    movq %rax, {dest}"))
            lines.append(f"    jmp {symbol}_block{indices[target_name]}")
        if term["kind"] == "jump":
            edge(term["target"], term["arguments"])
        elif term["kind"] == "branch":
            lines.extend((f'    cmpq $0, {get(term["condition"],boolean)}',
                          f"    je {symbol}_block{j}_false"))
            edge(term["true_target"], term["true_arguments"])
            lines.append(f"{symbol}_block{j}_false:")
            edge(term["false_target"], term["false_arguments"])
        elif term["kind"] == "return":
            lines.extend((f'    movq {get(term["value"],signature["result"])}, %rax', f"    addq ${frame}, %rsp", "    ret"))
        else:
            raise ValueError("unsupported borrowed terminator")
    lines.extend((f"{trap}:", "    ud2", f".size {symbol},.-{symbol}"))
    if stack_note:
        lines.append('.section .note.GNU-stack,"",@progbits')
    return ("\n".join(lines)+"\n").encode("ascii")


def _byte_array_assembly(body, signature, types, symbol, terminal_traps, laboratory_startup):
    """Fixed byte arrays and explicit-length byte slices; no escaping loans."""
    u64 = memory_operations_0_4.U64
    byte = {"kind": "primitive", "name": "u8"}
    buffer = signature["parameters"][0]
    span = buffer["kind"] == "slice"
    length = 0 if span else buffer["target"]["length"]
    ref = {"kind": "reference", "region": "local", "access": "unique", "target": byte}
    arity = len(signature["parameters"])
    expected = {"kind": "slice", "element": byte} if span else {
        **ref, "target": {"kind": "array", "element": byte, "length": length}}
    if (not terminal_traps or laboratory_startup or (not span and not 1 <= length <= 0x7fffffff)
            or buffer != expected or arity not in ((2, 3) if span else (2,))
            or signature["parameters"] != [buffer] + [u64]*(arity-1) or signature["result"] != u64
            or signature["effects"] != ["memory"] or len(body["blocks"]) != 1):
        raise ValueError("unsupported native byte ABI")
    block = body["blocks"][0]
    if (block["name"] != "entry" or block["terminator"]["kind"] != "return"
            or not 1 <= len(block["operations"]) <= 258-arity):
        raise ValueError("byte array requires straight-line entry")
    slots, frame = _stack_layout({"entry": block})
    slots = slots["entry"]
    trap = f"{symbol}_invalid_buffer"
    extent = 8*(arity+len(block["operations"]))
    if span:
        frame = (extent+8+7)//16*16+8
    lines = [".text", f".globl {symbol}", f".hidden {symbol}", f".type {symbol},@function", f"{symbol}:",
             f"    subq ${frame}, %rsp"]
    if span:
        ready = f"{symbol}_span_ready"
        lines.extend(("    testq %rsi, %rsi", f"    jz {ready}",
                      "    testq %rdi, %rdi", f"    jz {trap}",
                      "    movq %rsi, %rax", "    decq %rax",
                      "    addq %rdi, %rax", f"    jc {trap}", f"{ready}:",
                      "    movq %rdi, 0(%rsp)", "    movq %rdx, 8(%rsp)",
                      f"    movq %rsi, {extent}(%rsp)"))
        if arity == 3:
            lines.append("    movq %rcx, 16(%rsp)")
    else:
        lines.extend(("    testq %rdi, %rdi", f"    jz {trap}",
                      "    testq $0, %rdi", f"    jnz {trap}", f"    movabsq ${length-1}, %rax",
                      "    addq %rdi, %rax", f"    jc {trap}",
                      "    movq %rdi, 0(%rsp)", "    movq %rsi, 8(%rsp)"))
    if any(op["op"] == "ref.store" for op in block["operations"]) and (
            not span or sum(op["op"] == "slice.index" for op in block["operations"]) != 1):
        raise ValueError("byte write requires a single derived loan")
    available = {"param:"+param["name"]: types[param["type_sha256"]] for param in block["parameters"]}
    def get(port, expected):
        src = port.get("source")
        if src not in available or available[src] != expected:
            raise ValueError("byte array requires typed SSA operands")
        return slots[src]
    for op in block["operations"]:
        code = op["op"]
        result = op["id"]+":value"
        ports = {p["name"]: p for p in op["inputs"]}
        if code == "const.value" and types[ports["literal"]["type_sha256"]] == u64:
            lines.append(f'    movabsq ${ports["literal"]["literal"]:#x}, %rax')
            tag = u64
        elif code == ("slice.index" if span else "ref.index"):
            base = ports["slice" if span else "reference"]
            bound = f"{extent}(%rsp)" if span else f"${length}"
            lines.extend((f'    movq {get(base,buffer)}, %rcx',
                          f'    movq {get(ports["index"],u64)}, %rax',
                          f"    cmpq {bound}, %rax", f"    jae {trap}", "    leaq (%rcx,%rax), %rax"))
            tag = ref
        elif span and code == "slice.length":
            get(ports["slice"],buffer)
            lines.append(f"    movq {extent}(%rsp), %rax")
            tag = u64
        elif span and code == "ref.store":
            lines.extend((f'    movq {get(ports["reference"],ref)}, %rcx',
                          f'    movq {get(ports["value"],byte)}, %rax', "    movb %al, (%rcx)"))
            continue
        elif span and code == "u64.to-u8.wrapping":
            lines.extend((f'    movq {get(ports["value"],u64)}, %rax', "    movzbq %al, %rax"))
            tag = byte
        elif code == "ref.load":
            lines.extend((f'    movq {get(ports["reference"],ref)}, %rcx', "    movzbq (%rcx), %rax"))
            tag = byte
        elif code == "u8.to-u64.wrapping":
            lines.append(f'    movq {get(ports["value"],byte)}, %rax')
            tag = u64
        elif code in MEMORY_U64_BINARY:
            lines.append(f'    movq {get(ports["left"],u64)}, %rax')
            lines.extend(rule.format(right=get(ports["right"],u64)) for rule in SCALAR_RULES[code])
            tag = u64
        else:
            raise ValueError("unsupported byte array operation")
        lines.append(f"    movq %rax, {slots[result]}")
        available[result] = tag
    lines.extend((f'    movq {get(block["terminator"]["value"],u64)}, %rax',
                  f"    addq ${frame}, %rsp", "    ret", f"{trap}:", "    ud2",
                  f".size {symbol},.-{symbol}", '.section .note.GNU-stack,"",@progbits'))
    return ("\n".join(lines)+"\n").encode("ascii")


def _heap_abi(module):
    return (module.get("schema") == "ailig.structured-memory-module/0.4"
            and any(op["op"] == "mem.alloc" and op["storage"] == "heap"
                    for body in module["bodies"] for block in body["blocks"]
                    for op in block["operations"]))


def _memory_assembly(module, entry_symbol, *, terminal_traps, laboratory_startup=False):
    module = memory_cir_0_4.validate(module)
    interface = module["interface"]
    if interface["profile"] != "freestanding" or len(module["entrypoints"]) != 1 or module["statics"]:
        raise ValueError("stack lowering requires one freestanding entry and no statics")
    types = {item["type_sha256"]: item["type"] for item in interface["types"]}
    signatures = {fn["name"]: types[fn["type_sha256"]] for fn in interface["functions"]}
    entry = module["entrypoints"][0]
    symbols = {body["function"]: f".Lmemory{index}" for index, body in enumerate(module["bodies"])}
    symbols[entry] = entry_symbol
    lines = [".text", f".globl {entry_symbol}", f".hidden {entry_symbol}"]
    bodies = {body["function"]: body for body in module["bodies"]}
    params = signatures[entry]["parameters"]
    if _heap_abi(module) and (len(bodies) != 1 or len(params) != 2 or
                              params[0].get("kind") != "reference" or params[1] != memory_operations_0_4.U64):
        raise ValueError("heap ABI v1 requires one exported (ref,u64) function")
    indexed = any(op["op"] == "ref.index" for block in bodies[entry]["blocks"]
                  for op in block["operations"])
    if params and (params[0] == {"kind":"slice","element":{"kind":"primitive","name":"u8"}} or
            (params[0]["kind"] == "reference" and params[0]["target"]["kind"] == "array"
             and params[0]["target"]["element"] == {"kind":"primitive","name":"u8"})):
        if len(bodies) != 1:
            raise ValueError("byte array requires one function")
        return _byte_array_assembly(bodies[entry], signatures[entry], types, entry_symbol,
                                    terminal_traps, laboratory_startup)
    if indexed or (params and params[0]["kind"] == "reference"):
        if len(bodies) != 1:
            if indexed or entry != "main" or any(
                    fn["export"] != (fn["name"] == entry) for fn in interface["functions"]):
                raise ValueError("borrowed module requires one exported main")
            _borrowed_module_provenance(bodies, signatures, types, entry)
            symbols = {name: entry_symbol if name == entry else f".L{entry_symbol}_fn{i}"
                       for i, name in enumerate(bodies)}
            return b"".join(_borrowed_path_assembly(body, signatures[name], types, symbols[name],
                            terminal_traps, laboratory_startup, signatures=signatures, symbols=symbols,
                            exported=name == entry, stack_note=False)
                            for name, body in bodies.items()) + b'.section .note.GNU-stack,"",@progbits\n'
        if (len(bodies[entry]["blocks"]) > 1 or (len(params) >= 2 and params[1]["kind"] == "reference")
                or (not indexed and any(op["op"] in ("const.value", "mem.alloc", "mem.free")
                                        for b in bodies[entry]["blocks"] for op in b["operations"]))):
            frees = _borrowed_module_provenance(bodies, signatures, types, entry)
            return _borrowed_path_assembly(bodies[entry], signatures[entry], types, entry_symbol,
                                           terminal_traps, laboratory_startup,
                                           heap_frees=frees[entry] if _heap_abi(module) else None)
        return _buffer_assembly(bodies[entry], signatures[entry], types, entry_symbol,
                                terminal_traps, laboratory_startup)
    calls = {name: {op["callee"] for block in body["blocks"] for op in block["operations"]
                    if op["op"] == "call.memory"} for name, body in bodies.items()}
    # Prove each callee's return origin before substituting its actual arguments.
    returns, compiled = {}, {}
    for function in order(calls, "$.bodies", "native stack calls"):
        compiled[function] = _memory_function(bodies[function], signatures[function], types,
                                              symbols, function == entry, terminal_traps, returns)
    for function in bodies:
        lines.extend(compiled[function])
    lines.append('.section .note.GNU-stack,"",@progbits')
    return ("\n".join(lines) + "\n").encode("ascii")


def _memory_function(body, signature, types, symbols, is_entry, terminal_traps, returns):
    u64 = memory_operations_0_4.U64
    unit = memory_operations_0_4.UNIT
    parameters = signature["parameters"]
    if is_entry and (parameters != [u64, u64] or signature["result"] != u64):
        raise ValueError("stack lowering requires a (u64, u64) -> u64 memory function")
    result = signature["result"]
    returns_reference = (result["kind"] == "reference" and result["access"] == "unique"
                         and result["target"] == u64)
    if (len(parameters) > len(ARGUMENT_REGISTERS)
            or (result not in (u64, unit) and not returns_reference)
            or signature["effects"] not in (["memory"], ["memory", "synchronization"])):
        raise ValueError("native stack functions require memory effects and scalar or borrowed results")
    for node in parameters:
        if node != u64 and (node["kind"] != "reference" or node["access"] != "unique"
                            or node["target"] != u64):
            raise ValueError("native stack parameters require u64 or unique u64 references")
    symbol = symbols[body["function"]]
    blocks = {b["name"]: b for b in body["blocks"]}
    labels = {name: f"{symbol}_block{index}" for index, name in enumerate(blocks)}
    slots, frame = _stack_layout(blocks)
    entry = body["entry_block"]
    edges = {}
    for name, block in blocks.items():
        term = block["terminator"]
        edges[name] = [term[key] for key in ("target", "true_target", "false_target") if key in term]
    traps = any(op["op"] in TRAPPING_INTEGER_OPS for b in blocks.values() for op in b["operations"])
    if traps and not terminal_traps:
        raise ValueError("trapping integer operation requires a terminal trap environment")

    lines = [f".type {symbol},@function", f"{symbol}:", f"    subq ${frame}, %rsp"]
    borrowed = {}
    for index, param in enumerate(blocks[entry]["parameters"]):
        source = "param:" + param["name"]
        slot = slots[entry][source]
        lines.append(f"    movq {ARGUMENT_REGISTERS[index]}, {slot}")
        if parameters[index] != u64:
            borrowed[source] = (slot, frozenset({slot}))
    lines.append(f"    jmp {labels[entry]}")

    # A loan tracks the slot holding its address and every possible storage
    # origin. Visit all predecessors before using the union of their origins.
    parameter_slots = {slots[entry]["param:" + param["name"]]: index
                       for index, param in enumerate(blocks[entry]["parameters"]) if parameters[index] != u64}
    incoming = {entry: ({}, borrowed)}
    for name in reversed(order(edges, "$.blocks", "native stack flow")):
        live, borrowed = incoming[name]
        lines.append(labels[name] + ":")
        lines.extend(_memory_block(blocks[name], types, symbols, symbol, signature,
                                   slots, labels, blocks, incoming, live.copy(), borrowed.copy(),
                                   returns, parameter_slots, body["function"]))
    lines.extend((f"{symbol}_return:", f"    addq ${frame}, %rsp", "    ret"))
    if traps:
        lines.extend((f"{symbol}_overflow:", "    ud2"))
    lines.append(f".size {symbol},.-{symbol}")
    return lines


def _memory_block(block, types, symbols, symbol, signature, slots, labels, blocks,
                  incoming, live, borrowed, returns, parameter_slots, function):
    u64 = memory_operations_0_4.U64
    locations = slots[block["name"]]
    lines = []
    scalars = {}
    for param in block["parameters"]:
        key = "param:" + param["name"]
        if key not in live and key not in borrowed:
            scalars[key] = locations[key]

    def reference_origins(source):
        if source in live:
            return frozenset({live[source]})
        return borrowed[source][1]

    def load_scalar(port):
        if "literal" in port:
            lines.append(f'    movabsq ${port["literal"]:#x}, %rax')
        else:
            lines.append(f'    movq {scalars[port["source"]]}, %rax')

    for op in block["operations"]:
        opcode = op["op"]
        result = f'{op["id"]}:value'
        slot = locations[result]
        ports = {port["name"]: port for port in op["inputs"]}
        if opcode == "atomic.fence":
            _, _, lowering = ATOMIC_U64_RULES["fence", op["order"]]
            lines.extend(f"    {instruction}" for instruction in lowering)
        elif opcode == "mem.alloc":
            node = types[op["outputs"][0]["type_sha256"]]
            if (op["storage"] != "stack" or node["kind"] != "reference"
                    or node["access"] != "unique" or node["target"] != u64):
                raise ValueError("native memory requires an owned stack u64")
            load_scalar(ports["value"])
            lines.append(f"    movq %rax, {slot}")
            live[result] = slot
        elif opcode == "call.memory":
            if op["ownership"] != "borrow":
                raise ValueError("native stack calls require borrowed arguments")
            seen_references = set()
            actuals = {}
            for port, register in zip(op["inputs"], ARGUMENT_REGISTERS[:len(op["inputs"])], strict=True):
                node = types[port["type_sha256"]]
                source = port.get("source")
                if node == u64:
                    load_scalar(port)
                    lines.append(f"    movq %rax, {register}")
                elif source in live or source in borrowed:
                    origins = reference_origins(source)
                    if seen_references.intersection(origins):
                        raise ValueError("native stack calls cannot alias unique references")
                    seen_references.update(origins)
                    actuals[port["name"]] = origins
                    if source in live:
                        lines.append(f"    leaq {live[source]}, {register}")
                    else:
                        lines.append(f"    movq {borrowed[source][0]}, {register}")
                else:
                    raise ValueError("native stack call requires a live u64 reference")
            lines.append(f'    call {symbols[op["callee"]]}')
            if op["callee"] in returns:
                # Preserve storage identity without transferring the owner's free right.
                origins = frozenset().union(*(actuals[f"arg{i:04d}"] for i in returns[op["callee"]]))
                lines.append(f"    movq %rax, {slot}")
                borrowed[result] = (slot, origins)
            elif types[op["outputs"][0]["type_sha256"]] == u64:
                lines.append(f"    movq %rax, {slot}")
                scalars[result] = slot
        elif opcode in {"ref.load", "ref.store", "mem.free"} or opcode in memory_operations_0_4.ATOMIC_CELL_ORDERS:
            reference = ports["value" if opcode == "mem.free" else "reference"].get("source")
            if reference in live:
                location = live[reference]
            elif reference in borrowed:
                if opcode == "mem.free":
                    raise ValueError("native stack functions cannot free a borrowed reference")
                lines.append(f"    movq {borrowed[reference][0]}, %rdi")
                location = "(%rdi)"
            else:
                raise ValueError("stack reference is not a live local allocation")
            if opcode in memory_operations_0_4.ATOMIC_CELL_ORDERS:
                _, output, lowering = ATOMIC_U64_RULES[opcode.removeprefix("atomic."), op["order"]]
                if "expected" in ports:
                    load_scalar(ports["expected"])
                    lines.append("    movq %rax, %rcx")
                    load_scalar(ports["value"])
                    lines.append("    movq %rax, %rdx")
                elif "value" in ports:
                    load_scalar(ports["value"])
                    # Bitwise fetch lowering uses r11 as its CAS scratch register.
                    lines.append("    movq %rax, %rcx")
                lines.extend(
                    "    " + instruction.replace("(%rdi)", location).replace("%rsi", "%rcx")
                    for instruction in lowering
                )
                if output == "u64":
                    lines.append(f"    movq %rax, {slot}")
                    scalars[result] = slot
            elif opcode == "ref.load":
                lines.extend((f"    movq {location}, %rax", f"    movq %rax, {slot}"))
                scalars[result] = slot
            elif opcode == "ref.store":
                load_scalar(ports["value"])
                lines.append(f"    movq %rax, {location}")
            else:
                del live[reference]
                for alias in [key for key, (_, roots) in borrowed.items() if location in roots]:
                    del borrowed[alias]
        elif opcode == "const.unit":
            continue
        elif opcode in SCALAR_LITERALS or opcode == "const.value":
            node = types[op["outputs"][0]["type_sha256"]]
            if node["kind"] != "primitive" or node["name"] not in ("u64", "u32", "bool"):
                raise ValueError("unsupported native stack literal")
            load_scalar(ports["literal"])
            lines.append(f"    movq %rax, {slot}")
            scalars[result] = slot
        elif opcode in SCALAR_RULES or opcode == "u64.not":
            if opcode == "u64.not":
                load_scalar(ports["value"])
                lines.append("    notq %rax")
            else:
                # A fresh output slot is safe scratch for immediate right operands.
                # In particular, division and shifts clobber rdx and rcx.
                right = ports["right"]
                if "literal" in right:
                    load_scalar(right)
                    lines.append(f"    movq %rax, {slot}")
                    operand = slot
                else:
                    operand = scalars[right["source"]]
                load_scalar(ports["left"])
                lines.extend(rule.format(right=operand, overflow=f"{symbol}_overflow")
                             for rule in SCALAR_RULES[opcode])
            lines.append(f"    movq %rax, {slot}")
            scalars[result] = slot
        else:
            raise ValueError(f"unsupported native stack operation: {opcode}")

    def emit_edge(target, arguments):
        owned, loans = {}, {}
        forwarded, origins = set(), set()
        for arg, param in zip(arguments, blocks[target]["parameters"], strict=True):
            source = arg["source"]
            dest = "param:" + param["name"]
            if source in scalars:
                lines.extend((f"    movq {scalars[source]}, %rax",
                              f"    movq %rax, {slots[target][dest]}"))
                continue
            if source not in live and source not in borrowed:
                raise ValueError("native stack edge requires a live reference")
            roots = reference_origins(source)
            if origins.intersection(roots):
                raise ValueError("native stack edge cannot alias unique references")
            origins.update(roots)
            forwarded.add(source)
            if source in live:
                owned[dest] = live[source]
            else:
                pointer = slots[target][dest]
                lines.extend((f"    movq {borrowed[source][0]}, %rax", f"    movq %rax, {pointer}"))
                loans[dest] = (pointer, roots)
        if live.keys() - forwarded:
            raise ValueError("native stack edge drops a live allocation")
        if target in incoming:
            prior_owned, prior_loans = incoming[target]
            if prior_owned != owned or prior_loans.keys() != loans.keys():
                raise ValueError("native stack reference provenance differs at join")
            for dest, (pointer, roots) in loans.items():
                loans[dest] = (pointer, roots | prior_loans[dest][1])
        incoming[target] = (owned, loans)
        lines.append(f"    jmp {labels[target]}")

    term = block["terminator"]
    if term["kind"] == "return":
        if signature["result"] == u64:
            load_scalar(term["value"])
        elif signature["result"]["kind"] == "reference":
            loan = borrowed.get(term["value"].get("source"))
            if loan is None or not loan[1].issubset(parameter_slots):
                raise ValueError("cannot return a frame-local or expired reference")
            pointer, roots = loan
            returns.setdefault(function, set()).update(parameter_slots[root] for root in roots)
            lines.append(f"    movq {pointer}, %rax")
        lines.append(f"    jmp {symbol}_return")
    elif term["kind"] == "jump":
        emit_edge(term["target"], term["arguments"])
    else:
        load_scalar(term["condition"])
        other = labels[block["name"]] + "_false"
        lines.extend(("    testq %rax, %rax", f"    je {other}"))
        emit_edge(term["true_target"], term["true_arguments"])
        lines.append(other + ":")
        emit_edge(term["false_target"], term["false_arguments"])
    return lines


def _provider(raw):
    module = validate_structured_linked_module_0_3(json.loads(raw.decode("utf-8")))
    if canonical_bytes(module) != raw:
        raise ValueError("expected canonical provider CIR JSON")
    if (module["interface"]["profile"] != "freestanding"
            or len(module["bodies"]) != 1 or len(module["entrypoints"]) != 1):
        raise ValueError("provider CIR requires one freestanding exported function")
    body = module["bodies"][0]
    signature = module["interface"]["functions"][0]["type_sha256"]
    cir_hash = _sha(raw)
    identity = _sha(canonical_bytes([cir_hash, body["function"], TARGET_ABI_SHA256]))
    return body, signature, f"ailig_provider_{identity}", cir_hash


ATOMIC_SCHEMA = "ailig.atomic-u64-cir/0.1"
ATOMIC_SEQUENCE_SCHEMA = "ailig.atomic-u64-sequence-cir/0.1"
def _atomic_bitwise_fetch(instruction):
    return (
        "movq (%rdi), %rax",
        "1: movq %rax, %r11",
        f"{instruction} %rsi, %r11",
        "lock cmpxchgq %r11, (%rdi)",
        "jne 1b",
    )


ATOMIC_U64_RULES = {
    ("load", "acquire"): (["atomic-cell-u64-wb"], "u64", ("movq (%rdi), %rax",)),
    ("load", "seq_cst"): (["atomic-cell-u64-wb"], "u64", ("mfence", "movq (%rdi), %rax")),
    ("store", "release"): (["atomic-cell-u64-wb", "u64"], "unit", ("movq %rsi, (%rdi)",)),
    ("store", "seq_cst"): (
        ["atomic-cell-u64-wb", "u64"], "unit", ("xchgq %rsi, (%rdi)",),
    ),
    ("exchange", "seq_cst"): (
        ["atomic-cell-u64-wb", "u64"], "u64", ("movq %rsi, %rax", "xchgq %rax, (%rdi)"),
    ),
    ("compare-exchange", "seq_cst"): (
        ["atomic-cell-u64-wb", "u64", "u64"], "u64",
        ("movq %rsi, %rax", "lock cmpxchgq %rdx, (%rdi)"),
    ),
    ("fetch-add", "seq_cst"): (
        ["atomic-cell-u64-wb", "u64"], "u64", ("movq %rsi, %rax", "lock xaddq %rax, (%rdi)"),
    ),
    ("fetch-sub", "seq_cst"): (
        ["atomic-cell-u64-wb", "u64"], "u64",
        ("movq %rsi, %rax", "negq %rax", "lock xaddq %rax, (%rdi)"),
    ),
    **{
        (operation, "seq_cst"): (["atomic-cell-u64-wb", "u64"], "u64", _atomic_bitwise_fetch(instruction))
        for operation, instruction in (("fetch-and", "andq"), ("fetch-or", "orq"), ("fetch-xor", "xorq"))
    },
    ("fence", "seq_cst"): ([], "unit", ("mfence",)),
}


# The x86-64 implementation may be stronger than the declared order.
# Keep all orders explicit in CIR and reuse the existing instruction proofs.
ATOMIC_ORDER_ALIASES = {
    "load": ("acquire", ("relaxed",)),
    "store": ("release", ("relaxed",)),
    "fence": ("seq_cst", ("acquire", "release", "acq_rel")),
    **{
        opcode: ("seq_cst", ("relaxed", "acquire", "release", "acq_rel"))
        for opcode in ("compare-exchange", "exchange", "fetch-add", "fetch-sub", "fetch-and", "fetch-or", "fetch-xor")
    },
}
ATOMIC_U64_RULES.update({
    (opcode, order): ATOMIC_U64_RULES[opcode, implementation_order]
    for opcode, (implementation_order, orders) in ATOMIC_ORDER_ALIASES.items()
    for order in orders
})


def _atomic_rule(operation):
    opcode, order = operation["opcode"], operation["order"]
    rule = ATOMIC_U64_RULES.get((opcode, order)) if isinstance(opcode, str) and isinstance(order, str) else None
    if rule is None:
        raise ValueError("unsupported atomic operation or memory order")
    if opcode == "compare-exchange":
        if "failure_order" not in operation and order != "seq_cst":
            raise ValueError("compare-exchange requires an explicit failure memory order")
        failure_order = operation.get("failure_order", "seq_cst")
        if failure_order not in memory_operations_0_4.COMPARE_EXCHANGE_FAILURE_ORDERS[order]:
            raise ValueError("invalid compare-exchange failure memory order")
    elif "failure_order" in operation:
        raise ValueError("failure memory order applies only to compare-exchange")
    return rule


ATOMIC_SEQUENCE_SCALAR_OPS = frozenset({
    "u64.add.wrapping", "u64.sub.wrapping", "u64.mul.wrapping",
    "u64.and", "u64.or", "u64.xor",
})


ATOMIC_SOURCE_SCHEMAS = {
    "ailig atomic 0.1": ATOMIC_SCHEMA,
    "ailig atomic sequence 0.1": ATOMIC_SEQUENCE_SCHEMA,
}


def _compile_atomic_source(text, source_name):
    lines = [
        (number, line.strip()) for number, line in enumerate(text.splitlines(), 1)
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if len(lines) < 5 or lines[0][1] not in ATOMIC_SOURCE_SCHEMAS:
        raise ValueError("expected atomic header, profile, signature, effect and operation")
    schema = ATOMIC_SOURCE_SCHEMAS[lines[0][1]]
    sequence = schema == ATOMIC_SEQUENCE_SCHEMA
    if len(lines) > (68 if sequence else 5):
        raise ValueError("atomic source operation count exceeds the format limit")
    profile, signature, effect = (line for _, line in lines[1:4])
    profile_match = re.fullmatch(r"profile ([a-z]+)", profile)
    signature_match = re.fullmatch(r"signature \(([a-z0-9, -]*)\) -> ([a-z0-9]+)", signature)
    effect_match = re.fullmatch(r"effect ([a-z]+)", effect)
    if any(match is None for match in (profile_match, signature_match, effect_match)):
        raise ValueError("malformed atomic source declaration")
    arguments, result = signature_match.groups()
    operations = []
    for number, line in lines[4:]:
        scalar = re.fullmatch(r"scalar (u64\.[a-z.]+) ([a-z]+)", line) if sequence else None
        if scalar is not None:
            operations.append({"opcode": scalar[1], "value": scalar[2]})
            continue
        match = re.fullmatch(r"atomic ([a-z-]+) ([a-z_]+)(?: ([a-z]+)(?: ([a-z]+))?)?(?: cell([01]))?(?: failure=([a-z_]+))?", line)
        if match is None:
            raise ValueError(f"malformed atomic operation on line {number}")
        opcode, order, operand, replacement, cell, failure_order = match.groups()
        operation = {"opcode": opcode, "order": order}
        if operand is not None:
            if not sequence:
                raise ValueError(f"explicit operands require sequence source on line {number}")
            if replacement is None:
                operation["value"] = operand
            else:
                operation.update(expected=operand, value=replacement)
        if cell is not None:
            if not sequence:
                raise ValueError(f"explicit cells require sequence source on line {number}")
            operation["cell"] = int(cell)
        if failure_order is not None:
            operation["failure_order"] = failure_order
        operations.append(operation)
    cir = {
        "schema": schema,
        "profile": profile_match[1],
        "parameters": [value.strip() for value in arguments.split(",")] if arguments else [],
        "result": result,
        "effects": [effect_match[1]],
    }
    if sequence:
        cir["operations"] = operations
    else:
        cir.update(operations[0])
    mapping = {
        "schema": "ailig.g-atomic-source-map/0.1",
        "source_name": source_name,
        "source_sha256": _sha(text.encode("utf-8")),
        "cir_sha256": _sha(canonical_bytes(cir)),
        "spans": [
            {"kind": kind, "line": number}
            for kind, (number, _) in zip(
                ("header", "profile", "signature", "effect") + ("operation",) * len(operations),
                lines, strict=True
            )
        ],
    }
    mapping["source_map_sha256"] = _sha(canonical_bytes(mapping))
    return cir, mapping


def _atomic_assembly(cir, entry_symbol, *, terminal_traps):
    fields = {"schema", "profile", "opcode", "order", "parameters", "result", "effects"}
    if set(cir) - {"failure_order"} != fields:
        raise ValueError("unexpected atomic CIR fields")
    if cir["profile"] != "freestanding" or cir["effects"] != ["synchronization"]:
        raise ValueError("atomic CIR requires the freestanding profile and synchronization effect")
    parameters, result, instructions = _atomic_rule(cir)
    if cir["parameters"] != parameters or cir["result"] != result:
        raise ValueError("atomic CIR signature does not match the operation")
    cells = ("%rdi",) if parameters else ()
    return _atomic_function(entry_symbol, instructions, cells if terminal_traps else ())


def _sequence_instructions(cir, spills=None):
    boundaries = []
    if set(cir) != {"schema", "profile", "parameters", "result", "effects", "operations"}:
        raise ValueError("unexpected atomic sequence CIR fields")
    cell_type = "atomic-cell-u64-wb"
    signature = cir["parameters"]
    two_cells = signature == [cell_type, cell_type, "u64"]
    if (cir["profile"] != "freestanding" or cir["effects"] != ["synchronization"]
            or (not two_cells and signature != [cell_type, "u64"]) or cir["result"] != "u64"):
        raise ValueError("atomic sequence requires a freestanding cell/u64 synchronization signature")
    operations = cir["operations"]
    if not isinstance(operations, list) or not 1 <= len(operations) <= 64:
        raise ValueError("atomic sequence requires 1–64 operations")

    instructions = (
        ["movq %rdx, %r8", "movq %rdi, %r9", "movq %rsi, %r10"]
        if two_cells else ["movq %rsi, %r8"]
    )
    has_previous = False
    for index, operation in enumerate(operations):
        if not isinstance(operation, dict) or not isinstance(operation.get("opcode"), str):
            raise ValueError("invalid atomic sequence operation")
        opcode = operation["opcode"]
        if opcode in ATOMIC_SEQUENCE_SCALAR_OPS:
            if set(operation) != {"opcode", "value"} or operation["value"] not in ("argument", "previous"):
                raise ValueError("invalid scalar sequence operands")
            if not has_previous:
                raise ValueError("scalar operation requires a previous result")
            right = "%r8" if operation["value"] == "argument" else "%rax"
            instructions.extend(line.format(right=right) for line in SCALAR_RULES[opcode])
            continue
        if "order" not in operation:
            raise ValueError("invalid atomic sequence operation")
        parameters, result, lowering = _atomic_rule(operation)
        operands = {
            0: (), 1: (), 2: (("value", "%rsi"),),
            3: (("expected", "%rsi"), ("value", "%rdx")),
        }[len(parameters)]
        fields = {"opcode", "order"} | {name for name, _ in operands}
        if "failure_order" in operation:
            fields.add("failure_order")
        if two_cells and parameters:
            fields.add("cell")
            cell = operation.get("cell")
            if type(cell) is not int or cell not in (0, 1):
                raise ValueError("two-cell atomic operation requires cell 0 or 1")
            instructions.append(f"movq {('%r9', '%r10')[cell]}, %rdi")
        if set(operation) != fields:
            raise ValueError("unexpected atomic sequence operands")
        for name, register in operands:
            value = operation[name]
            if value == "argument":
                instructions.append(f"movq %r8, {register}")
            elif value == "previous" and has_previous:
                instructions.append(f"movq %rax, {register}")
            else:
                raise ValueError("atomic write requires the argument or an available previous result")
        instructions.extend(lowering)
        if spills and index in spills:
            instructions.append(f"movq %rax, {spills[index]}(%rsp)")
        boundaries.append(len(instructions))
        has_previous |= result == "u64"
    if not has_previous:
        raise ValueError("atomic sequence requires a u64 result")
    cells = ("%rdi", "%rsi") if two_cells else ("%rdi",)
    return instructions, cells, boundaries


def _atomic_sequence_assembly(cir, entry_symbol, *, terminal_traps):
    instructions, cells, _ = _sequence_instructions(cir)
    return _atomic_function(entry_symbol, instructions, cells if terminal_traps else ())


def _dynamic_assembly(cir, entry_symbol, terminal_traps):
    from ailig.shared_cir_0_4 import _prepare
    from ailig.shared_memory_0_4 import lower_shared

    if (set(cir) != {"schema", "module", "bindings", "task"}
            or type(cir["task"]) is not int or cir["task"] not in (0, 1)):
        raise ValueError("invalid dynamic task envelope")
    base, alternatives = _prepare(cir["module"], cir["bindings"], True)
    if len(alternatives[0]) * len(alternatives[1]) > 256:
        raise ValueError("dynamic path pair budget exceeded")
    if any(not guards for paths in alternatives for _, guards in paths):
        raise ValueError("expected a dynamic comparison in each task")
    task = cir["task"]
    # Validate every combination, compiling each local sequence only once.
    sources = {}
    for left, a in enumerate(alternatives[0]):
        for right, b in enumerate(alternatives[1]):
            program = dict(base, tasks=[a[0], b[0]])
            sources[(left, right)[task]] = lower_shared(program)[task]

    paths = []
    saved = set()
    for i, (plan, guards) in enumerate(alternatives[task]):
        positions = {op["id"]: n for n, op in enumerate(plan["operations"])}
        cursor = -1
        decisions = []
        for guard in guards:
            origins = {v: positions[v] for v in guard["operands"] if isinstance(v, str)}
            cursor = max(cursor, *origins.values())
            saved.update(pos for pos in origins.values() if pos < cursor)
            decisions.append((cursor, origins, guard))
        paths.append((_compile_atomic_source(sources[i], "task.ailig")[0], decisions))

    # An inner predicate may refer to an observation older than the outer one.
    # Use uniform offsets across paths so shared prefixes remain identical.
    spills = {origin: 8 * i for i, origin in enumerate(sorted(saved))}
    frame = (len(spills) * 8 + 15) & ~15
    branches = []
    for sequence, decisions in paths:
        instructions, cells, boundaries = _sequence_instructions(sequence, spills)
        start = 0
        segments = []
        for cursor, origins, guard in decisions:
            stop = boundaries[cursor]
            offsets = {v: spills[pos] for v, pos in origins.items() if pos < cursor}
            segments.append((instructions[start:stop], guard, offsets))
            start = stop
        segments.append((instructions[start:], None, None))
        branches.append(segments)

    argument = cir["bindings"]["tasks"][task]["argument"]
    arg = "%rdx" if len(cells) == 2 else "%rsi"
    code = [f"movabsq ${argument}, %r11", f"cmpq %r11, {arg}", "jne .Lbad_binding"]
    if len(cells) == 2:
        code.extend(["cmpq %rdi, %rsi", "je .Lbad_binding"])
    if frame:
        code.append(f"subq ${frame}, %rsp")
    _emit_decisions(code, branches)
    code.extend([".Lbad_binding:", "ud2", ".Ldone:"])
    if frame:
        code.append(f"addq ${frame}, %rsp")
    return _atomic_function(entry_symbol, code, cells if terminal_traps else ())


def _emit_decisions(code, paths):
    block, guard, offsets = paths[0][0]
    code.extend(block)
    if guard is None:
        if len(paths) != 1:
            raise ValueError("ambiguous dynamic leaf")
        code.append("jmp .Ldone")
        return
    arms = {False: [], True: []}
    for path in paths:
        prefix, test, slot = path[0]
        if (prefix != block or slot != offsets or test is None
                or test != dict(guard, expected=test["expected"])):
            raise ValueError("inconsistent dynamic prefix")
        arms[test["expected"]].append(path[1:])
    if not all(arms.values()):
        raise ValueError("missing dynamic alternative")
    registers = []
    for value, scratch in zip(guard["operands"], ("%rcx", "%r11"), strict=True):
        if value in offsets:
            code.append(f"movq {offsets[value]}(%rsp), {scratch}")
        elif isinstance(value, str):
            registers.append("%rax")
            continue
        else:
            code.append(f"movabsq ${value}, {scratch}")
        registers.append(scratch)
    label = f".Lmatched_{len(code)}"
    jump = "je" if guard["opcode"] == "u64.eq" else "jb"
    code.extend([f"cmpq {registers[1]}, {registers[0]}", f"{jump} {label}"])
    _emit_decisions(code, arms[False])
    code.append(label + ":")
    _emit_decisions(code, arms[True])


def _atomic_function(entry_symbol, instructions, checked_cells):
    guard = []
    for cell in checked_cells:
        guard.extend((f"testq {cell}, {cell}", "je .Linvalid_cell",
                      f"testq $7, {cell}", "jne .Linvalid_cell"))
    trap = [".Linvalid_cell:", "    ud2"] if checked_cells else []

    lines = [
        ".text", f".globl {entry_symbol}", f".hidden {entry_symbol}",
        f".type {entry_symbol},@function", f"{entry_symbol}:",
        *(f"    {instruction}" for instruction in (*guard, *instructions)),
        "    ret", *trap, f".size {entry_symbol},.-{entry_symbol}", '.section .note.GNU-stack,"",@progbits',
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def _record_assembly(body, signature, symbol, symbols, signatures):
    """Lower a nested unsigned record projection to an M3 hidden return slot."""
    from ailig.physical_layout_0_4 import build

    def layout(node):
        return build(dict(profile='freestanding', type=node, representation='native',
                          target=dict(pointer_bits=64, endianness='little', maximum_alignment=16)))['layout']

    def fields(node, desc, base=0):
        if node['kind'] == 'primitive' and node['name'] in ('u8', 'u16', 'u32', 'u64'):
            return base, desc['size_bytes']
        if node['kind'] != 'record' or not 1 <= len(node['fields']) <= 32:
            raise ValueError('expected unsigned scalars or records with 1..32 fields')
        return {field['name']: fields(field['type'], item['layout'], base + item['offset_bytes'])
                for field, item in zip(node['fields'], desc['fields'], strict=True)}

    def leaves(tree):
        if isinstance(tree, tuple):
            yield tree
        else:
            for child in tree.values():
                yield from leaves(child)

    def copies(value, destination):
        if isinstance(destination, tuple):
            if not isinstance(value, tuple) or value[1] != destination[1]:
                raise ValueError('aggregate copy width mismatch')
            yield value[0], destination[0], value[1]
        else:
            if not isinstance(value, dict) or value.keys() != destination.keys():
                raise ValueError('aggregate field mismatch')
            for name, child in destination.items():
                yield from copies(value[name], child)

    if signature['effects'] or signature['abi'] != 'ailig' or len(body['blocks']) != 1:
        raise ValueError('record emission requires one pure entry block')
    source, = signature['parameters']
    if source['kind'] != 'record':
        raise ValueError('expected one record parameter')
    result = signature['result']
    input_layout, shape = layout(source), layout(result)
    if max(input_layout['size_bytes'], shape['size_bytes']) > 4096:
        raise ValueError('aggregate entry exceeds 4096-byte lowering limit')
    inputs = fields(source, input_layout)
    block = body['blocks'][0]
    param, = block['parameters']
    term = block['terminator']
    if term['kind'] != 'return':
        raise ValueError('expected direct aggregate return')
    lines = ['.text']
    if not symbol.startswith('.L'):
        lines.extend([f'.globl {symbol}', f'.hidden {symbol}'])
    lines.extend([f'.type {symbol},@function', symbol + ':'])
    for register, desc in (('%rsi', input_layout), ('%rdi', shape)):
        lines.extend([f'testq {register}, {register}', 'jz 9f'])
        if desc['alignment'] > 1:
            lines.extend([f"testq ${desc['alignment'] - 1}, {register}", 'jnz 9f'])
    lines.extend(['movq %rdi, %rax', 'subq %rsi, %rax',
                  f"cmpq ${input_layout['size_bytes']}, %rax", 'jb 9f',
                  'movq %rsi, %rax', 'subq %rdi, %rax',
                  f"cmpq ${shape['size_bytes']}, %rax", 'jb 9f'])
    occupied = {i for start, width in leaves(inputs) for i in range(start, start + width)}
    for i in range(input_layout['size_bytes']):
        if i not in occupied:
            lines.extend([f'cmpb $0, {i}(%rsi)', 'jne 9f'])
    ops = block['operations']
    if ops and ops[0]['op'] == 'call.pure':
        previous = 'param:' + param['name']
        capacity = input_layout['size_bytes']
        for op in ops:
            if (op['op'] != 'call.pure' or len(op['inputs']) != 1
                    or op['inputs'][0].get('source') != previous):
                raise ValueError('expected a linear sequence of record calls')
            previous = op['id'] + ':value'
            target = signatures[op['callee']]
            capacity = max(capacity, layout(target['result'])['size_bytes'])
        if capacity > 4096 or term['value'].get('source') != previous:
            raise ValueError('expected bounded record calls returning the last result')
        # The saved destination aligns RSP. Alternate disjoint argument/result
        # slots, moving ownership of each intermediate to the next call.
        stride = (capacity + 15) & ~15
        lines.extend(['pushq %rdi', f'subq ${2 * stride}, %rsp', 'movq %rsp, %rdi',
                      f"movl ${input_layout['size_bytes']}, %ecx", 'cld', 'rep movsb'])
        src, dst = 0, stride
        for op in ops:
            lines.extend([f'leaq {src}(%rsp), %rsi', f'leaq {dst}(%rsp), %rdi',
                          'call ' + symbols[op['callee']]])
            src, dst = dst, src
        lines.extend([f'leaq {src}(%rsp), %rsi', f'movq {2 * stride}(%rsp), %rdi',
                      f"movl ${shape['size_bytes']}, %ecx", 'rep movsb',
                      f'addq ${2 * stride + 8}, %rsp'])
    else:
        values = {'param:' + param['name']: inputs}
        tag = None
        for op in block['operations']:
            ref = op['id'] + ':value'
            ports = {p['name']: values[p['source']] for p in op['inputs'] if 'source' in p}
            if len(ports) != len(op['inputs']):
                raise ValueError('expected record projections or constructors')
            if op['op'] == 'record.get':
                values[ref] = ports['value'][op['selector']]
            elif op['op'] == 'record.make':
                values[ref] = ports
            elif op['op'] in ('option.some', 'option.none') and term['value']['source'] == ref:
                tag = int(op['op'] == 'option.some')
                values[ref] = ports.get('payload')
            else:
                raise ValueError('unsupported operation in record projection')
        returned = values[term['value']['source']]
        if result['kind'] == 'record':
            destination = fields(result, shape)
        elif result['kind'] == 'option' and tag is not None:
            destination = fields(result['value'], layout(result['value']), shape['payload_offset_bytes'])
        else:
            raise ValueError('unsupported aggregate return')
        # Slots are distinct by ABI contract. Initialize all padding and inactive bytes.
        lines.extend([f"movb $0, {i}(%rdi)" for i in range(shape['size_bytes'])])
        if tag is not None:
            lines.append(f'movl ${tag}, (%rdi)')
        for src, dst, width in (() if tag == 0 else copies(returned, destination)):
            reg = {1: '%al', 2: '%ax', 4: '%eax', 8: '%rax'}[width]
            lines.extend([f'mov {src}(%rsi), {reg}', f'mov {reg}, {dst}(%rdi)'])
    lines.extend(['ret', '9:', 'ud2', f'.size {symbol},.-{symbol}',
                  '.section .note.GNU-stack,"",@progbits'])
    return ('\n'.join(lines) + '\n').encode('ascii')


def _assembly(raw, *, terminal_traps, entry_symbol, split_function, partition,
              provider_raw, export_provider, laboratory_startup=False):
    cir = json.loads(raw.decode("utf-8"))
    if canonical_bytes(cir) != raw:
        raise ValueError("expected canonical linked CIR JSON")
    if laboratory_startup and (
        split_function is not None or export_provider or not isinstance(cir, dict)
        or cir.get("schema") not in ("ailig.structured-linked-module/0.3", "ailig.structured-memory-module/0.4")
    ):
        raise ValueError("laboratory startup requires a complete (u64, u64) -> u64 entry")
    if isinstance(cir, dict) and cir.get("schema") == "ailig.shared-dynamic-native/0.1":
        if split_function is not None or export_provider:
            raise ValueError("dynamic task does not support split emission")
        return _dynamic_assembly(cir, entry_symbol, terminal_traps), None
    if isinstance(cir, dict) and cir.get("schema") in (ATOMIC_SCHEMA, ATOMIC_SEQUENCE_SCHEMA):
        if split_function is not None or export_provider:
            raise ValueError("atomic CIR does not support split emission")
        lower = _atomic_assembly if cir["schema"] == ATOMIC_SCHEMA else _atomic_sequence_assembly
        return lower(cir, entry_symbol, terminal_traps=terminal_traps), None
    if isinstance(cir, dict) and cir.get("schema") == "ailig.structured-memory-module/0.4":
        if split_function is not None or export_provider:
            raise ValueError("native stack lowering does not support split emission")
        return _memory_assembly(cir, entry_symbol, terminal_traps=terminal_traps,
                                laboratory_startup=laboratory_startup), None
    linked = validate_structured_linked_module_0_3(cir)
    interface = linked["interface"]
    if interface["profile"] != "freestanding" or len(linked["entrypoints"]) != 1:
        raise ValueError("expected one freestanding entrypoint")
    entrypoint = linked["entrypoints"][0]
    types = {item["type_sha256"]: item["type"] for item in interface["types"]}
    u64 = {"kind": "primitive", "name": "u64"}
    u32 = {"kind": "primitive", "name": "u32"}
    signatures = {f["name"]: types[f["type_sha256"]] for f in interface["functions"]}
    if signatures[entrypoint]["result"]["kind"] in ("record", "option"):
        if not terminal_traps or split_function or export_provider or laboratory_startup:
            raise ValueError("aggregate entry requires standalone emission and terminal traps")
        # Repeated calls to the same helper count separately even in a DAG.
        edges = {body["function"]: [op["callee"] for block in body["blocks"]
                                    for op in block["operations"] if op["op"] == "call.pure"]
                 for body in linked["bodies"]}
        costs = {}
        for name in order(edges):
            costs[name] = 1 + sum(costs[callee] for callee in edges[name])
            if costs[name] > 4096:
                raise ValueError("record call expansion exceeds 4096 invocations")
        symbols = {name: f".Lrecord{i}" for i, name in enumerate(sorted(signatures))}
        symbols[entrypoint] = entry_symbol
        return b"".join(_record_assembly(body, signatures[body["function"]],
                                         symbols[body["function"]], symbols, signatures)
                         for body in linked["bodies"]), None
    for function in interface["functions"]:
        signature = types[function["type_sha256"]]
        if signature["abi"] != "ailig" or signature["effects"]:
            raise ValueError("scalar emission requires the ailig ABI and an empty effect set")
        parameters = signature["parameters"]
        if signature["result"] != u64:
            raise ValueError("expected scalar u64 function result")
        if function["name"] == entrypoint:
            if laboratory_startup and parameters != [u64, u64]:
                raise ValueError("laboratory startup requires (u64, u64) -> u64")
            if parameters not in ([u64, u64], [u32, u64]):
                raise ValueError("expected entry signature (u64, u64) or (u32, u64) -> u64")
        elif any(parameter != u64 for parameter in parameters):
            raise ValueError("expected scalar u64 function parameters")

    symbols = {
        body["function"]: f".Lfunction{index}"
        for index, body in enumerate(linked["bodies"])
    }
    bodies = linked["bodies"]
    exports = {entrypoint: entry_symbol}
    imports = {}
    binding = None
    if export_provider:
        provider_body, signature, symbol, provider_hash = _provider(raw)
        exports = {entrypoint: symbol}
        binding = {
            "symbol": symbol, "function": provider_body["function"],
            "signature_sha256": signature, "provider_cir_sha256": provider_hash,
            "partition": "provider",
        }
    if split_function is not None:
        selected = next((body for body in bodies if body["function"] == split_function), None)
        if selected is None or split_function == entrypoint:
            raise ValueError("split function must be an internal function")
        operations = [
            op for body in bodies for block in body["blocks"] for op in block["operations"]
        ]
        if any(op["op"].startswith("call.") for block in selected["blocks"] for op in block["operations"]):
            raise ValueError("split function must be a leaf")
        if any(op["op"] == "call.table" and split_function in targets(op) for op in operations):
            raise ValueError("split function may only be called directly")
        if not any(op["op"] == "call.pure" and op["callee"] == split_function for op in operations):
            raise ValueError("split function must have a direct caller")

        declaration = next(fn for fn in interface["functions"] if fn["name"] == split_function)
        identity = _sha(canonical_bytes([_sha(raw), split_function, TARGET_ABI_SHA256]))
        external_symbol = f"ailig_split_{identity}"
        binding = {
            "symbol": external_symbol,
            "function": split_function,
            "signature_sha256": declaration["type_sha256"],
            "partition": partition,
        }
        if provider_raw is not None:
            provider_body, provider_signature, external_symbol, provider_hash = _provider(provider_raw)
            if provider_signature != declaration["type_sha256"]:
                raise ValueError("provider signature differs from caller declaration")
            if any(provider_body[key] != selected[key] for key in ("entry_block", "blocks")):
                raise ValueError("provider body differs from caller CIR reference")
            binding.update(symbol=external_symbol, provider_cir_sha256=provider_hash)
        if partition == "caller":
            imports[split_function] = external_symbol
            bodies = [body for body in bodies if body is not selected]
        else:
            exports = {split_function: external_symbol}
            bodies = [selected]

    lines = [".text"]
    for symbol in exports.values():
        lines.extend((f".globl {symbol}", f".hidden {symbol}"))
    for symbol in imports.values():
        lines.append(f".hidden {symbol}")
    for body in bodies:
        lines.extend(_function_lines(
            body, symbols, imports, export_symbol=exports.get(body["function"]),
            terminal_traps=terminal_traps,
        ))
    lines.append('.section .note.GNU-stack,"",@progbits')
    return ("\n".join(lines) + "\n").encode("ascii"), binding


def _function_lines(body, symbols, imports, *, export_symbol, terminal_traps, bootstrap=False):
    symbol = symbols[body["function"]]
    blocks = {block["name"]: block for block in body["blocks"]}
    opcodes = {op["op"] for block in blocks.values() for op in block["operations"]}
    needs_integer_trap = bool(opcodes & TRAPPING_INTEGER_OPS) or (bootstrap and "u64.to-u32.checked" in opcodes)
    uses_table = "call.table" in opcodes
    if needs_integer_trap and not terminal_traps:
        if "u64.add.checked" in opcodes:
            raise ValueError("checked addition requires a terminal trap environment")
        raise ValueError("trapping integer operation requires a terminal trap environment")
    if uses_table and not terminal_traps:
        raise ValueError("indirect selector requires a terminal trap environment")

    labels = {name: f"{symbol}_block{index}" for index, name in enumerate(blocks)}
    slots, frame_bytes = _stack_layout(blocks)
    entry = body["entry_block"]
    lines = [f".type {export_symbol},@function", f"{export_symbol}:"] if export_symbol else []
    lines.extend((f"{symbol}:", f"    subq ${frame_bytes}, %rsp"))
    for index, param in enumerate(blocks[entry]["parameters"]):
        destination = slots[entry]["param:" + param["name"]]
        if index < len(ARGUMENT_REGISTERS):
            lines.append(f"    movq {ARGUMENT_REGISTERS[index]}, {destination}")
        else:
            incoming = frame_bytes + 8 + 8 * (index - len(ARGUMENT_REGISTERS))
            lines.extend((f"    movq {incoming}(%rsp), %rax", f"    movq %rax, {destination}"))
    lines.append(f"    jmp {labels[entry]}")

    for name, block in blocks.items():
        locations = slots[name]
        lines.append(labels[name] + ":")
        for index, operation in enumerate(block["operations"]):
            opcode = operation["op"]
            if operation["effects"]:
                raise ValueError(f"unsupported effectful scalar operation: {opcode}")
            result = locations[operation["id"] + ":value"]
            if opcode in SCALAR_LITERALS:
                # The CIR validator establishes the type and range of the literal.
                literal = int(operation["inputs"][0]["literal"])
                lines.extend((f"    movabsq ${literal:#x}, %rax", f"    movq %rax, {result}"))
                continue
            ports = {item["name"]: locations.get(item.get("source")) for item in operation["inputs"]}
            if None in ports.values():
                raise ValueError("expected parameters or prior values as scalar operands")
            if opcode == "call.pure":
                arguments = [ports[name] for name in sorted(ports)]
                callee = operation["callee"]
                lines.extend(_call(imports.get(callee, symbols[callee]), arguments, external=callee in imports))
            elif opcode == "call.table":
                label = f"{labels[name]}_table{index}"
                arguments = [ports[port] for port in sorted(ports) if port != "selector"]
                callees = [symbols[target] for target in targets(operation)]
                lines.extend(_call_table(
                    callees, arguments, ports["selector"], label, f"{symbol}_bad_selector"
                ))
            elif bootstrap and opcode == "u64.to-u32.checked":
                lines.extend((f'    movq {ports["value"]}, %rax', "    movl %eax, %edx",
                              "    cmpq %rdx, %rax", f"    jne {symbol}_overflow"))
            elif bootstrap and opcode == "bool.not":
                lines.extend((f'    movq {ports["value"]}, %rax', "    xorq $1, %rax"))
            elif bootstrap and opcode in ("bool.and", "bool.or"):
                instruction = "andq" if opcode == "bool.and" else "orq"
                lines.extend((f'    movq {ports["left"]}, %rax', f'    {instruction} {ports["right"]}, %rax'))
            elif opcode == "u64.not":
                lines.extend((f'    movq {ports["value"]}, %rax', "    notq %rax"))
            else:
                instructions = SCALAR_RULES.get(opcode)
                if instructions is None or set(ports) != {"left", "right"}:
                    raise ValueError(f"unsupported scalar operation: {opcode}")
                lines.append(f'    movq {ports["left"]}, %rax')
                lines.extend(
                    line.format(right=ports["right"], overflow=f"{symbol}_overflow")
                    for line in instructions
                )
            lines.append(f"    movq %rax, {result}")

        terminator = block["terminator"]
        if terminator["kind"] == "return":
            value = locations[terminator["value"]["source"]]
            lines.extend((f"    movq {value}, %rax", f"    jmp {symbol}_return"))
        elif terminator["kind"] == "jump":
            target = terminator["target"]
            lines.extend(_edge(blocks[target], terminator["arguments"], locations, slots[target], labels[target]))
        elif terminator["kind"] == "branch":
            condition = locations[terminator["condition"]["source"]]
            false_edge = labels[name] + "_false"
            lines.extend((f"    cmpq $0, {condition}", f"    je {false_edge}"))
            target = terminator["true_target"]
            lines.extend(_edge(blocks[target], terminator["true_arguments"], locations, slots[target], labels[target]))
            lines.append(false_edge + ":")
            target = terminator["false_target"]
            lines.extend(_edge(blocks[target], terminator["false_arguments"], locations, slots[target], labels[target]))

        else:
            raise ValueError("unsupported scalar terminator")

    lines.extend((f"{symbol}_return:", f"    addq ${frame_bytes}, %rsp", "    ret"))
    if needs_integer_trap:
        lines.extend((f"{symbol}_overflow:", "    ud2"))
    if uses_table:
        lines.extend((f"{symbol}_bad_selector:", "    ud2"))
    if export_symbol:
        lines.append(f".size {export_symbol},.-{export_symbol}")
    return lines


def _call(callee, arguments, *, external=False):
    for register, source in zip(ARGUMENT_REGISTERS, arguments):
        yield f"    movq {source}, {register}"
    stack_arguments = arguments[len(ARGUMENT_REGISTERS):]
    outgoing = (8 * len(stack_arguments) + 15) // 16 * 16
    if outgoing:
        # Keep the stack aligned and address caller slots via the old RSP.
        yield "    movq %rsp, %r11"
        yield f"    subq ${outgoing}, %rsp"
        for index, source in enumerate(stack_arguments):
            yield f"    movq {source.replace('%rsp', '%r11')}, %rax"
            yield f"    movq %rax, {8 * index}(%rsp)"
    if external:
        # E8 rel32 starts one byte before the relocation field.
        yield "    .byte 0xe8"
        yield f"    .reloc ., R_X86_64_PC32, {callee}-4"
        yield "    .long 0"
    else:
        yield f"    call {callee}"
    if outgoing:
        yield f"    addq ${outgoing}, %rsp"


def _call_table(callees, arguments, selector, label, trap):
    # The ABI leaves upper register bits unspecified for a u32 argument.
    for index in range(len(callees)):
        yield f"    cmpl ${index}, {selector}"
        yield f"    je {label}_target{index}"
    yield f"    jmp {trap}"
    for index, callee in enumerate(callees):
        yield f"{label}_target{index}:"
        yield from _call(callee, arguments)
        yield f"    jmp {label}_done"
    yield f"{label}_done:"


def _edge(target, arguments, source_slots, target_slots, label):
    # Validated CIR 0.3 is acyclic, so the source and destination blocks have
    # disjoint slots. Argument order is the target block parameter order.
    for argument, parameter in zip(arguments, target["parameters"], strict=True):
        source = source_slots[argument["source"]]
        destination = target_slots["param:" + parameter["name"]]
        yield f"    movq {source}, %rax"
        yield f"    movq %rax, {destination}"
    yield f"    jmp {label}"


def emit(
    cir_path, target_path, assembler, assembler_sha256, output, *,
    terminal_traps=False, entry_symbol=DEFAULT_ENTRY_SYMBOL, split_function=None, partition=None,
    source=False, provider_cir=None, export_provider=False, laboratory_startup=False,
):
    inputs = (cir_path, target_path, assembler, provider_cir)
    if any(output.resolve() == p.resolve() for p in inputs if p is not None):
        raise ValueError("distinct output required")
    if type(terminal_traps) is not bool:
        raise ValueError("terminal trap configuration must be boolean")
    if not isinstance(entry_symbol, str) or not re.fullmatch(r"ailig_[A-Za-z0-9_]{1,58}", entry_symbol):
        raise ValueError("expected an ELF entry symbol with the ailig_ prefix and 1–58 ASCII letters, digits or underscores")
    if (split_function is None) != (partition is None) or partition not in (None, "caller", "callee"):
        raise ValueError("split function and caller/callee partition must be specified together")
    if provider_cir is not None and (partition != "caller" or export_provider):
        raise ValueError("provider CIR requires a split caller partition")
    if export_provider and split_function is not None:
        raise ValueError("provider export cannot be combined with split emission")
    provider_raw = None
    if provider_cir is not None:
        with provider_cir.open("rb") as stream:
            provider_raw = stream.read(MAX_CIR_BYTES + 1)
        if len(provider_raw) > MAX_CIR_BYTES:
            raise ValueError("provider CIR exceeds the input limit")
    with cir_path.open("rb") as stream:
        raw = stream.read(MAX_CIR_BYTES + 1)
    if len(raw) > MAX_CIR_BYTES:
        raise ValueError("linked CIR exceeds the input limit")
    source_map = None
    if source:
        text = raw.decode("utf-8")
        first_line = next((line.strip() for line in text.splitlines()
                           if line.strip() and not line.lstrip().startswith("#")), "")
        if first_line in ATOMIC_SOURCE_SCHEMAS:
            module, source_map = _compile_atomic_source(text, cir_path.name)
        elif first_line == "ailig memory 0.4":
            module = g_memory_0_4.compile(text)
            source_map = g_memory_0_4.source_map(text, cir_path.name)
        else:
            module = g_profile_0_4.compile(text)[2]
            source_map = g_profile_0_4.source_map(text, cir_path.name)
        raw = canonical_bytes(module)
        if len(raw) > MAX_CIR_BYTES:
            raise ValueError("compiled CIR exceeds the input limit")
    assembly, binding = _assembly(
        raw, terminal_traps=terminal_traps, entry_symbol=entry_symbol,
        split_function=split_function, partition=partition,
        provider_raw=provider_raw, export_provider=export_provider,
        laboratory_startup=laboratory_startup,
    )
    target = _sha(target_path.read_bytes())
    if target != TARGET_ABI_SHA256:
        raise ValueError("target ABI descriptor does not match M3 revision 0.1")
    assembler = assembler.resolve(strict=True)
    with assembler.open("rb") as stream:
        tool_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if tool_hash != assembler_sha256:
        raise ValueError("assembler digest mismatch")

    env = {"LC_ALL": "C"}
    version = subprocess.check_output([assembler, "--version"], env=env, timeout=10)
    tool_version = version.decode("utf-8").splitlines()[0]
    if not tool_version.startswith("GNU assembler "):
        raise ValueError("expected GNU assembler")
    with TemporaryDirectory(dir=output.parent) as directory:
        root = Path(directory)
        source, obj = root / "input.s", root / "output.o"
        source.write_bytes(assembly)
        result = subprocess.run(
            [assembler, "--64", "--fatal-warnings", "-o", obj, source],
            env=env, capture_output=True, timeout=30,
        )
        if result.returncode:
            raise ValueError("assembler failed: " + result.stderr.decode("utf-8", errors="replace").strip())
        data = obj.read_bytes()
        if data[:7] != b"\x7fELF\x02\x01\x01" or data[16:20] != b"\x01\x00\x3e\x00":
            raise ValueError("assembler did not produce a little-endian ELF64 AMD64 relocatable object")
        evidence = {
            "schema": "ailig.m4-scalar-emission/0.1",
            "target_abi_sha256": target,
            "cir_sha256": _sha(raw),
            "backend_sha256": _sha(Path(__file__).read_bytes()),
            "assembler_sha256": tool_hash,
            "assembler_version": tool_version,
            "assembly_sha256": _sha(assembly),
            "terminal_traps": terminal_traps,
            "entry_symbol": (binding["symbol"] if partition == "callee" or export_provider
                             else entry_symbol + "_heap_v1" if _heap_abi(json.loads(raw))
                             else entry_symbol),
            "object_sha256": _sha(data),
        }
        if source_map is not None:
            evidence["source_sha256"] = source_map["source_sha256"]
            evidence["source_map"] = source_map
        if binding is not None:
            evidence["split_binding"] = binding
        os.replace(obj, output)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cir", type=Path)
    parser.add_argument("--target-abi", type=Path, required=True)
    parser.add_argument("--assembler", type=Path, required=True)
    parser.add_argument("--assembler-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--terminal-traps", action="store_true")
    parser.add_argument("--entry-symbol", default=DEFAULT_ENTRY_SYMBOL)
    parser.add_argument("--source", action="store_true", help="compile AILIG source instead of reading canonical CIR")
    parser.add_argument("--split-function")
    parser.add_argument("--partition", choices=("caller", "callee"))
    parser.add_argument("--provider-cir", type=Path)
    parser.add_argument("--export-provider", action="store_true")
    args = parser.parse_args()
    try:
        evidence = emit(
            args.cir, args.target_abi, args.assembler, args.assembler_sha256,
            args.output, terminal_traps=args.terminal_traps, entry_symbol=args.entry_symbol,
            split_function=args.split_function, partition=args.partition, source=args.source,
            provider_cir=args.provider_cir, export_provider=args.export_provider,
        )
    except (OSError, ValueError, ValidationError, subprocess.SubprocessError, RecursionError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
