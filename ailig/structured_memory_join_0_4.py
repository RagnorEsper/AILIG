"""Static temporal-state proof across structured control-flow joins 0.4."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from ailig.structured_memory_schedule_0_4 import validate_structured_memory_schedule_0_4
from ailig.validator import ValidationError, canonical_hash


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _initial_state(memory: dict[str, Any], declared: Any = None) -> dict[str, Any]:
    if declared is None:
        return {
        "regions": {item["name"]: {"state": "absent", "initialized": False} for item in memory["regions"]},
        "loans": {item["name"]: "inactive" for item in memory["loans"]},
        "occurrences": {},
        }
    if not isinstance(declared, dict) or set(declared) != {"regions", "loans"} or not isinstance(declared["regions"], list) or not isinstance(declared["loans"], list): _fail("$.initial_state", "temporal initial state members differ")
    expected_regions = [item["name"] for item in memory["regions"]]; expected_loans = [item["name"] for item in memory["loans"]]
    if [item.get("name") for item in declared["regions"]] != expected_regions or [item.get("name") for item in declared["loans"]] != expected_loans: _fail("$.initial_state", "temporal initial state must cover memory model in order")
    regions = {}; loans = {}
    for index, item in enumerate(declared["regions"]):
        if not isinstance(item, dict) or set(item) != {"name", "state", "initialized"} or item["state"] not in {"absent", "alive", "released"} or not isinstance(item["initialized"], bool): _fail(f"$.initial_state.regions[{index}]", "invalid region state")
        if item["state"] == "absent" and item["initialized"]: _fail(f"$.initial_state.regions[{index}]", "absent region cannot be initialized")
        regions[item["name"]] = {"state": item["state"], "initialized": item["initialized"]}
    model_loans = {item["name"]: item for item in memory["loans"]}
    for index, item in enumerate(declared["loans"]):
        if not isinstance(item, dict) or set(item) != {"name", "state"} or item["state"] not in {"inactive", "active", "released"}: _fail(f"$.initial_state.loans[{index}]", "invalid loan state")
        if item["state"] == "active" and regions[model_loans[item["name"]]["region"]]["state"] != "alive": _fail(f"$.initial_state.loans[{index}]", "active loan requires alive region")
        loans[item["name"]] = item["state"]
    for region in expected_regions:
        active = [model_loans[name]["access"] for name, state in loans.items() if state == "active" and model_loans[name]["region"] == region and model_loans[name]["access"] != "raw"]
        if active.count("unique") > 1 or ("unique" in active and len(active) > 1): _fail("$.initial_state.loans", "active safe loans alias region")
    return {"regions": regions, "loans": loans, "occurrences": {}}


def _authority(state: dict[str, Any]) -> dict[str, Any]:
    return {"regions": state["regions"], "loans": state["loans"]}


def _state_receipt(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "regions": [{"name": name, **member} for name, member in sorted(state["regions"].items())],
        "loans": [{"name": name, "state": member} for name, member in sorted(state["loans"].items())],
    }


def _apply(memory: dict[str, Any], state: dict[str, Any], operation: dict[str, Any], path: str) -> None:
    regions = {item["name"]: item for item in memory["regions"]}; loans = {item["name"]: item for item in memory["loans"]}; opcode = operation["op"]
    if opcode in {"memory.create", "memory.release-region"}:
        name = operation["region"]
        if name not in regions: _fail(f"{path}.region", "unknown region")
        current = state["regions"][name]
        if opcode == "memory.create":
            if current["state"] != "absent": _fail(f"{path}.region", "region is already created")
            current["state"] = "alive"; current["initialized"] = regions[name]["initialization"] != "uninitialized"
        else:
            if current["state"] != "alive": _fail(f"{path}.region", "region is not alive")
            if regions[name]["lifetime"] not in {"lexical", "dynamic"}: _fail(f"{path}.region", "region lifetime cannot be released")
            if any(state["loans"][loan] == "active" and descriptor["region"] == name for loan, descriptor in loans.items()): _fail(f"{path}.region", "region has active loans")
            current["state"] = "released"
        return
    name = operation["loan"]
    if name not in loans: _fail(f"{path}.loan", "unknown loan")
    loan = loans[name]; region = loan["region"]
    if opcode == "memory.borrow":
        if state["regions"][region]["state"] != "alive": _fail(f"{path}.loan", "region is not alive")
        if state["loans"][name] == "active": _fail(f"{path}.loan", "loan is already active")
        if state["loans"][name] == "released": _fail(f"{path}.loan", "loan is already released")
        active = [candidate["access"] for identity, candidate in loans.items() if candidate["region"] == region and state["loans"][identity] == "active" and candidate["access"] != "raw"]
        if (loan["access"] == "unique" and active) or (loan["access"] == "shared" and "unique" in active): _fail(f"{path}.loan", "active safe loans alias region")
        state["loans"][name] = "active"; return
    if opcode in {"memory.read", "memory.write"}:
        if state["loans"][name] != "active": _fail(f"{path}.loan", "loan is not active")
        if state["regions"][region]["state"] != "alive": _fail(f"{path}.loan", "region is not alive")
        if loan["access"] == "raw":
            required = "memory.volatile-read" if regions[region]["storage"] == "device" and opcode == "memory.read" else "memory.volatile-write" if regions[region]["storage"] == "device" else "memory.pointer-dereference"
            if required not in memory["unsafe_operations"]: _fail(f"{path}.loan", f"raw access requires {required}")
        if opcode == "memory.read":
            if not state["regions"][region]["initialized"]: _fail(f"{path}.loan", "read from uninitialized region")
        else:
            if loan["access"] not in {"unique", "raw"}: _fail(f"{path}.loan", "write requires unique or raw loan")
            state["regions"][region]["initialized"] = True
        return
    if opcode == "memory.release-loan":
        if state["loans"][name] != "active": _fail(f"{path}.loan", "loan is not active")
        state["loans"][name] = "released"; return
    _fail(f"{path}.op", "unsupported temporal memory operation")


def prove_structured_memory_joins_0_4(value: Any, *, _declared_initial_state: Any = None, _require_closed: bool = True) -> dict[str, Any]:
    schedule = validate_structured_memory_schedule_0_4(value); module = schedule["module"]; memory = schedule["memory"]
    bodies = {body["function"]: body for body in module["bodies"]}; placements: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for index, placement in enumerate(schedule["placements"]): placements.setdefault((placement["function"], placement["block"], placement["event"], placement["anchor"], placement["occurrence"]), []).append({"index": index, **placement})
    joins: list[dict[str, Any]] = []; calls: list[dict[str, Any]] = []

    def event(function: str, block: str, phase: str, anchor: str, state: dict[str, Any]) -> None:
        key = f"{function}\0{block}\0{anchor}"; occurrence = state["occurrences"].get(key, 0)
        for placement in sorted(placements.get((function, block, phase, anchor, occurrence), []), key=lambda item: item["order"]): _apply(memory, state, placement["operation"], f"$.placements[{placement['index']}].operation")

    def trace_item(function: str, block: str, anchor: str, state: dict[str, Any]) -> None:
        key = f"{function}\0{block}\0{anchor}"; state["occurrences"][key] = state["occurrences"].get(key, 0) + 1

    def run_function(function: str, initial: dict[str, Any], stack: tuple[str, ...]) -> list[dict[str, Any]]:
        if function in stack: _fail("$.module", "recursive temporal call graph is unsupported")
        body = bodies[function]; blocks = {block["name"]: block for block in body["blocks"]}; incoming: dict[str, list[tuple[str, dict[str, Any]]]] = {}; queue = [(body["entry_block"], deepcopy(initial), "<entry>")]; exits = []; processed = set()
        predecessors = {name: set() for name in blocks}
        for source, candidate in blocks.items():
            terminator = candidate["terminator"]
            if terminator["kind"] == "jump": predecessors[terminator["target"]].add(source)
            elif terminator["kind"] == "branch": predecessors[terminator["true_target"]].add(source); predecessors[terminator["false_target"]].add(source)
        while queue:
            block_name, state, predecessor = queue.pop(0); prior = incoming.setdefault(block_name, [])
            prior.append((predecessor, deepcopy(state)))
            if block_name in processed or ({item[0] for item in prior} != (predecessors[block_name] or {"<entry>"})): continue
            expected = _authority(prior[0][1])
            if any(_authority(candidate) != expected for _, candidate in prior[1:]): _fail(f"$.module.bodies[{function}].blocks[{block_name}]", "temporal states differ at control-flow join")
            arrival_predecessors = sorted({item[0] for item in prior})
            if len(arrival_predecessors) > 1: joins.append({"function": function, "block": block_name, "predecessors": arrival_predecessors, "state": _state_receipt(prior[0][1])})
            processed.add(block_name); block = blocks[block_name]; states = []
            for _, candidate in prior:
                if candidate not in states: states.append(candidate)
            for operation in block["operations"]:
                next_states = []
                for current in states:
                    event(function, block_name, "before-operation", operation["id"], current)
                    variants = run_function(operation["callee"], current, (*stack, function)) if operation["op"] == "call.pure" else [current]
                    if operation["op"] == "call.pure": calls.append({"caller": function, "block": block_name, "operation": operation["id"], "callee": operation["callee"]})
                    for variant in variants: event(function, block_name, "after-operation", operation["id"], variant); trace_item(function, block_name, operation["id"], variant); next_states.append(variant)
                states = next_states
            terminator = block["terminator"]; kind = terminator["kind"]
            for current in states:
                event(function, block_name, "before-terminator", kind, current); event(function, block_name, "after-terminator", kind, current); trace_item(function, block_name, kind, current)
                if kind == "return": exits.append(current)
                elif kind == "jump": queue.append((terminator["target"], current, block_name))
                else:
                    queue.append((terminator["true_target"], deepcopy(current), block_name)); queue.append((terminator["false_target"], current, block_name))
        return exits

    all_exits = []
    initial = _initial_state(memory, _declared_initial_state)
    for entrypoint in module["entrypoints"]: all_exits.extend(run_function(entrypoint, initial, ()))
    for state in all_exits if _require_closed else []:
        for name, loan in state["loans"].items():
            if loan == "active": _fail("$.placements", f"loan {name} escapes entrypoint")
        for name, region in state["regions"].items():
            descriptor = next(item for item in memory["regions"] if item["name"] == name)
            if region["state"] == "alive" and descriptor["lifetime"] in {"lexical", "dynamic"}: _fail("$.placements", f"region {name} escapes entrypoint")
    unsigned = {"schema": "ailig.structured-memory-join-proof/0.4", "schedule_sha256": schedule["schedule_sha256"], "entrypoints": module["entrypoints"], "joins": joins, "calls": calls, "exit_states": [_state_receipt(state) for state in all_exits], "read_only": True}
    return {**unsigned, "proof_sha256": canonical_hash(unsigned)}
