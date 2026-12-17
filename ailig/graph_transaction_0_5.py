"""Atomic in-memory terminator edits on a bounded set of pure modules."""
from copy import deepcopy

from ailig.ai_typed_patch_0_4 import _compile_snapshot, _replay, _signed
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.memory_json_0_4 import equal
from ailig.canonical import canonical_hash


def _index(snapshots):
    if type(snapshots) is not list or not 1 <= len(snapshots) <= 16:
        raise ValueError("expected 1..16 snapshots")
    modules, sites = {}, {}
    for snap in snapshots:
        linked = _replay(snap)
        name = linked["interface"]["module"]
        if name in modules:
            raise ValueError("duplicate module")
        modules[name] = snap
        mapping = build_g_structured_source_map_0_3(snap["source"], snap["source_name"])
        for row in mapping["entries"]:
            if row["kind"] == "terminator":
                sites[name, row["function"], row["block"]] = row["line"] - 1
    revision = canonical_hash({k: v["snapshot_sha256"] for k, v in modules.items()})
    return modules, sites, revision


def propose(snapshots, replacements):
    """Map (module, function, block) to a single new terminator."""
    _, sites, revision = _index(snapshots)
    return _proposal(sites, revision, replacements)


def _proposal(sites, revision, replacements):
    if type(replacements) is not dict or not 1 <= len(replacements) <= 64:
        raise ValueError("expected 1..64 edits")
    if not replacements.keys() <= sites.keys():
        raise ValueError("unknown terminator")
    edits = []
    for site, statement in sorted(replacements.items()):
        if (type(statement) is not str or len(statement.encode()) > 8192
                or statement.strip() != statement or statement.splitlines() != [statement]
                or not statement.startswith(("jump ", "branch ", "return "))):
            raise ValueError("expected one terminator")
        edits.append(dict(site=list(site), statement=statement))
    return _signed(dict(schema="ailig.cfg-patch/0.5", base=revision, edits=edits), "patch_sha256")


def apply(snapshots, patch, allowed):
    """Caller supplies allowed sites separately. No state is published on failure."""
    modules, sites, revision = _index(snapshots)
    if type(patch) is not dict or patch.get("base") != revision:
        raise ValueError("stale transaction")
    edits = patch.get("edits")
    if type(edits) is not list or not 1 <= len(edits) <= 64:
        raise ValueError("invalid edits")
    for edit in edits:
        if (type(edit) is not dict or type(edit.get("site")) is not list
                or len(edit["site"]) != 3 or any(type(x) is not str for x in edit["site"])):
            raise ValueError("invalid site")
    try:
        changes = {tuple(e["site"]): e["statement"] for e in edits}
    except (KeyError, TypeError) as exc:
        raise ValueError("malformed edit") from exc
    if not equal(_proposal(sites, revision, changes), patch):
        raise ValueError("transaction replay mismatch")
    if type(allowed) not in (set, frozenset) or not changes.keys() <= allowed:
        raise ValueError("outside caller scope")

    pending = {}
    for site, statement in changes.items():
        name = site[0]
        if name not in pending:
            pending[name] = modules[name]["source"].split("\n")
        lines = pending[name]
        index = sites[site]
        old = lines[index]
        lines[index] = old[:len(old) - len(old.lstrip())] + statement

    result = deepcopy(modules)
    for name, lines in pending.items():
        old = modules[name]
        new, linked = _compile_snapshot("\n".join(lines), old["source_name"])
        if not equal(old["nodes"], new["nodes"]) or linked["interface"]["module"] != name:
            raise ValueError("operation or module changed")
        if old["linked_sha256"] == new["linked_sha256"]:
            raise ValueError("empty module change")
        result[name] = new
    after = canonical_hash({k: v["snapshot_sha256"] for k, v in result.items()})
    receipt = _signed(dict(schema="ailig.cfg-receipt/0.5", before=revision, after=after,
                           patch_sha256=patch["patch_sha256"], modules=sorted(pending)),
                      "receipt_sha256")
    return {"snapshots": [result[k] for k in sorted(result)], "receipt": receipt}
