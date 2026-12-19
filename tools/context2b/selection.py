"""Select a target block, adjacent signatures and transitive callees."""
from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_hash


def targets(op):
    return [op["callee"]] if "callee" in op else op.get("callees", [])


def section(snapshot, identity):
    linked = patch._replay(snapshot)
    node = next((n for n in snapshot["nodes"] if n["node_id"] == identity), None)
    if node is None:
        raise ValueError("unknown edit target")
    owner, block = node["function"], node["block"]
    bodies = {b["function"]: b["blocks"] for b in linked["bodies"]}
    focus = next(b for b in bodies[owner] if b["name"] == block)
    pending = [name for op in focus["operations"] for name in targets(op)]
    included = set()
    while pending:
        name = pending.pop()
        if name in included:
            continue
        included.add(name)
        pending.extend(t for b in bodies[name] for op in b["operations"] for t in targets(op))
    neighbors = set()
    for b in bodies[owner]:
        term = b["terminator"]
        edges = {term[k] for k in ("target","true_target","false_target") if k in term}
        if b["name"] == block:
            neighbors.update(edges)
        if block in edges:
            neighbors.add(b["name"])

    selected = []
    function = current = None
    kept = set()
    for number, line in enumerate(snapshot["source"].splitlines(),1):
        text = line.strip()
        if text.startswith(("fn ", "export fn ")):
            function = text.split("(")[0].split()[-1]
            current = None
        elif text.startswith("block "):
            current = text.split("(")[0].split()[-1]
        if (not function or function in included or
                (function == owner and (current in (None,block) or text == "end"
                 or (text.startswith("block ") and current in neighbors)))):
            selected.append(line)
            kept.add(number)
        if text == "end":
            function = current = None
    if node["line"] not in kept:
        raise ValueError("missing target")
    for n in snapshot["nodes"]:
        required = n["function"] in included or (n["function"], n["block"]) == (owner,block)
        if required != (n["line"] in kept):
            raise ValueError("source and CIR selection disagree")
    source = "\n".join(selected)+"\n"
    return dict(source=source, callees=sorted(included), lines=len(kept))


def ticket(snapshot, identity):
    view = section(snapshot, identity)
    return dict(base=snapshot["snapshot_sha256"], target=identity, view=canonical_hash(view))


def restore(snapshot, binding, statement, allowed):
    # Edit permission is supplied by the caller, never by the displayed context.
    if binding["target"] not in allowed or binding != ticket(snapshot,binding["target"]):
        raise ValueError("stale or unauthorized selection")
    edit = patch.build_patch(snapshot, {binding["target"]:statement})
    return edit, patch.apply(snapshot,edit,allowed)
