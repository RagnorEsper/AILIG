"""Keep entire target functions and their transitive callees."""
from ailig import ai_typed_patch_0_4 as patch
from ailig.canonical import canonical_hash


def targets(op):
    return [op["callee"]] if "callee" in op else op.get("callees", [])


def section(snapshot, identity):
    return sections(snapshot, [identity])


def sections(snapshot, identities):
    """Merge overlapping function contexts in source order without granting edit rights."""
    linked = patch._replay(snapshot)
    ids = set(identities)
    nodes = {n["node_id"]: n for n in snapshot["nodes"]}
    if not ids or not ids.issubset(nodes):
        raise ValueError("unknown edit target")
    owners = {nodes[key]["function"] for key in ids}
    bodies = {b["function"]: b["blocks"] for b in linked["bodies"]}
    pending = list(owners)
    included = set()
    while pending:
        name = pending.pop()
        if name in included:
            continue
        included.add(name)
        pending.extend(t for b in bodies[name] for op in b["operations"] for t in targets(op))

    selected = []
    function = None
    kept = set()
    for number, line in enumerate(snapshot["source"].splitlines(), 1):
        text = line.strip()
        if text.startswith(("fn ", "export fn ")):
            function = text.split("(")[0].split()[-1]
        if function is None or function in included:
            selected.append(line)
            kept.add(number)
        if text == "end":
            function = None
    for node in nodes.values():
        if (node["function"] in included) != (node["line"] in kept):
            raise ValueError("source and CIR selection disagree")
    return dict(source="\n".join(selected)+"\n", callees=sorted(included - owners),
                lines=len(kept))


def ticket(snapshot, identity):
    view = section(snapshot, identity)
    return dict(base=snapshot["snapshot_sha256"], target=identity, view=canonical_hash(view))


def restore(snapshot, binding, statement, allowed):
    # Edit permission is supplied by the caller, never by the displayed context.
    if binding["target"] not in allowed or binding != ticket(snapshot,binding["target"]):
        raise ValueError("stale or unauthorized selection")
    edit = patch.build_patch(snapshot, {binding["target"]:statement})
    return edit, patch.apply(snapshot,edit,allowed)
