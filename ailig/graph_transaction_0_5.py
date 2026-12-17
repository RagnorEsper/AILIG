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


def repair(snapshots, candidates, allowed, cases):
    """Try scoped edits in order against caller-owned typed examples."""
    from ailig.canonical import canonical_bytes
    from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
    from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3

    modules, sites, revision = _index(snapshots)
    if type(allowed) not in (set, frozenset) or not allowed <= sites.keys():
        raise ValueError("invalid scope")
    if type(candidates) is not list or len(candidates) > 8:
        raise ValueError("expected at most eight candidates")
    if type(cases) is not list or not 1 <= len(cases) <= 32 or len(canonical_bytes(cases)) > 65536:
        raise ValueError("invalid example budget")
    for case in cases:
        if (type(case) is not dict or set(case) != {"module", "entrypoint", "arguments", "expected"}
                or type(case["module"]) is not str or type(case["entrypoint"]) is not str
                or type(case["arguments"]) is not list or type(case["expected"]) is not dict
                or set(case["expected"]) != {"type_sha256", "value"}):
            raise ValueError("invalid example")
    if {case["module"] for case in cases} != modules.keys():
        raise ValueError("examples must cover every module")
    limits = build_structured_linked_execution_limits_0_3(16, 1024, 2048, 65536, 262144)
    attempts = []
    report = dict(schema="ailig.cfg-repair/0.5", base=revision, cases_sha256=canonical_hash(cases),
                  scope_sha256=canonical_hash(sorted(allowed)), limits=limits, attempts=attempts,
                  status="abstained")
    for candidate in candidates:
        row = dict(candidate_sha256=canonical_hash(candidate), status="rejected", outcomes=[])
        attempts.append(row)
        try:
            result = apply(snapshots, candidate, allowed)
        except ValueError:
            continue
        compiled = {name: _replay(snap) for name, snap in
                    zip(sorted(modules), result["snapshots"], strict=True)}
        for case in cases:
            outcome = execute_structured_linked_module_outcome_0_3(
                compiled[case["module"]], case["entrypoint"], case["arguments"], limits)
            row["outcomes"].append(outcome["outcome_sha256"])
            if outcome["status"] != "succeeded" or not equal(case["expected"], outcome["receipt"]["result"]):
                row["status"] = "example-failed"
                break
        else:
            row["status"] = "accepted"
            report.update(status="examples-passed", result=result)
            break
    return _signed(report, "report_sha256")


def verify_repair(report, snapshots, candidates, allowed, cases):
    """Recompute all attempted changes and outcomes without publishing changes."""
    if not equal(repair(snapshots, candidates, allowed, cases), report):
        raise ValueError("repair replay mismatch")
    return report
