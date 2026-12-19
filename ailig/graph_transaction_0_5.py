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
    return _repair(snapshots, candidates, allowed, cases, None)


def repair_linked(root, snapshots, packages, expected_link, candidates, allowed, cases, *, intermediates=None):
    """Require examples for the fixed consumer and each editable leaf."""
    before = link_workspace(root, snapshots, packages, intermediates=intermediates)
    if before["link"]["link_sha256"] != expected_link:
        raise ValueError("stale consumer or dependency")
    consumer = before["link"]["linked"]["interface"]["module"]
    return _repair(snapshots, candidates, allowed, cases,
                   (consumer, root, packages, expected_link, intermediates))


def verify_linked_repair(report, *args, **kwargs):
    if not equal(repair_linked(*args, **kwargs), report):
        raise ValueError("linked repair replay mismatch")
    return report


def _repair(snapshots, candidates, allowed, cases, context):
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
    required = set(modules)
    if context is not None:
        consumer, root, packages, expected_link, intermediates = context
        if consumer in required:
            raise ValueError("ambiguous consumer module")
        required.add(consumer)
    if {case["module"] for case in cases} != required:
        raise ValueError("examples must cover every module")
    limits = build_structured_linked_execution_limits_0_3(16, 1024, 2048, 65536, 262144)
    attempts = []
    report = dict(schema="ailig.cfg-repair/0.5", base=revision, cases_sha256=canonical_hash(cases),
                  scope_sha256=canonical_hash(sorted(allowed)), limits=limits, attempts=attempts,
                  status="abstained")
    if context is not None:
        report.update(schema="ailig.cfg-linked-repair/0.5", expected_link=expected_link)
    for candidate in candidates:
        row = dict(candidate_sha256=canonical_hash(candidate), status="rejected", outcomes=[])
        attempts.append(row)
        try:
            transaction = apply(snapshots, candidate, allowed)
            result = transaction
            if context is not None:
                result = _relink(root, packages, expected_link, transaction, intermediates)
        except ValueError:
            continue
        compiled = {name: _replay(snap) for name, snap in
                    zip(sorted(modules), transaction["snapshots"], strict=True)}
        if context is not None:
            compiled[consumer] = result["workspace"]["link"]["linked"]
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


def link_workspace(root, snapshots, packages, *, intermediates=None):
    """Bind a fixed consumer to a bounded package graph rebuilt from pure sources."""
    from hashlib import sha256
    from ailig.source_alias_0_4 import valid_lines
    from ailig.structured_project_0_3 import build_structured_project_manifest_0_3, build_structured_project_0_3
    from ailig.structured_runtime_artifact_0_3 import build_structured_runtime_artifact_0_3
    from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3

    if type(root) is not str or len(root.encode()) > 65536 or not valid_lines(root):
        raise ValueError("invalid consumer")
    modules, _, revision = _index(snapshots)
    if (type(packages) is not dict or packages.keys() != modules.keys()
            or any(type(v) is not str for v in packages.values())
            or len(set(packages.values())) != len(packages)):
        raise ValueError("expected exactly one package per module")
    limits = build_structured_linked_execution_limits_0_3(16, 1024, 2048, 65536, 262144)
    resolved = {}

    for name, snap in sorted(modules.items()):
        linked = _replay(snap)
        if not linked["entrypoints"]:
            raise ValueError("expected at least one export per package")
        for body in linked["bodies"]:

            if any(op["op"] == "call.table" for block in body["blocks"] for op in block["operations"]):
                raise ValueError("indirect provider calls require qualified tables")
        source = snap["source"]
        manifest = build_structured_project_manifest_0_3(
            "provider", "src/main.ailig", sha256(source.encode()).hexdigest(),
            linked["entrypoints"][0], limits, [])
        artifact = build_structured_runtime_artifact_0_3(build_structured_project_0_3(manifest, source))
        if not equal(linked, artifact["linked"]):
            raise ValueError("provider mismatch")
        resolved[packages[name]] = artifact
    identity = canonical_hash(dict(root=root, revision=revision, packages=packages))
    if intermediates is None:
        intermediates = {}
    if (type(intermediates) is not dict or len(intermediates) + len(resolved) > 16
            or resolved.keys() & intermediates.keys()):
        raise ValueError("invalid intermediate inventory")
    for name, source in intermediates.items():
        if (type(name) is not str or type(source) is not str
                or len(source.encode()) > 65536 or not valid_lines(source)):
            raise ValueError("invalid intermediate source")
    if not intermediates:
        return _link_layer(root, identity, resolved)

    from ailig.g_structured_linker_0_3 import IMPORT

    visited, active, layers = set(), set(), {}

    def visit(source, key):
        imports = {m[1] for line in source.splitlines() if (m := IMPORT.fullmatch(line.strip()))}
        direct = {}
        for name in sorted(imports):
            if name in active:
                raise ValueError("dependency cycle")
            if name not in resolved:
                if name not in intermediates:
                    raise ValueError("unknown dependency")
                active.add(name)
                child = intermediates[name]
                layer = visit(child, canonical_hash(dict(package=name, source=child)))
                active.remove(name)
                linked = layer["link"]["linked"]
                if not linked["entrypoints"] or any(
                    op["op"] == "call.table" for body in linked["bodies"]
                    for block in body["blocks"] for op in block["operations"]
                ):
                    raise ValueError("unsupported intermediate interface or table")
                digest = layer["link"]["link_sha256"]
                layers[name] = digest
                resolved[name] = dict(linked=linked, artifact_sha256=digest)
            visited.add(name)
            direct[name] = resolved[name]
        if sum(len(v["linked"]["bodies"]) for v in direct.values()) > 64:
            raise ValueError("dependency expansion limit")
        return _link_layer(source, key, direct)

    workspace = visit(root, identity)
    if visited != set(packages.values()) | set(intermediates):
        raise ValueError("unreachable dependency")
    return dict(workspace, layers=layers)


def _link_layer(root, identity, resolved):
    from ailig.g_structured_linker_0_3 import link_g_structured_packages_0_3
    from ailig.structured_package_store_0_3 import build_structured_package_lock_0_3

    provider_functions = {name + "." + body["function"] for name, artifact in resolved.items()
                          for body in artifact["linked"]["bodies"]}
    dependencies = [dict(name=k, artifact_sha256=v["artifact_sha256"]) for k, v in sorted(resolved.items())]
    lock = build_structured_package_lock_0_3(identity, dependencies)
    link = link_g_structured_packages_0_3(root, lock, resolved)
    imports = [i["symbol"] for i in link["imports"]]
    if len(imports) != len(set(imports)) or {i["package"] for i in link["imports"]} != resolved.keys():
        raise ValueError("duplicate or missing import")
    for body in link["linked"]["bodies"]:
        if body["function"] in provider_functions:
            continue
        for block in body["blocks"]:
            for op in block["operations"]:
                targets = [op["callee"]] if "callee" in op else op.get("callees", [])
                for target in targets:
                    if target in provider_functions and target not in imports:
                        raise ValueError("undeclared dependency")
    return dict(lock=lock, link=link)


def apply_linked(root, snapshots, packages, expected_link, patch, allowed, *, intermediates=None):
    """Check the consumer and providers before and after an in-memory edit."""
    before = link_workspace(root, snapshots, packages, intermediates=intermediates)
    if before["link"]["link_sha256"] != expected_link:
        raise ValueError("stale consumer or dependency")
    result = apply(snapshots, patch, allowed)
    return _relink(root, packages, expected_link, result, intermediates)


def _relink(root, packages, expected_link, result, intermediates):
    after = link_workspace(root, result["snapshots"], packages, intermediates=intermediates)
    receipt = _signed(dict(schema="ailig.cfg-link-receipt/0.5", before=expected_link,
                           after=after["link"]["link_sha256"],
                           transaction=result["receipt"]["receipt_sha256"]), "receipt_sha256")
    return dict(transaction=result, workspace=after, receipt=receipt)


def _rename_source(source, names):
    """Move whole declarations to canonical order, preserving comments and literals."""
    import re
    from ailig.g_structured_parser_0_3 import FUNCTION, LET

    lines = source.split("\n")
    sections = {}
    active = None
    for i, raw in enumerate(lines):
        line = raw.strip()
        header = FUNCTION.fullmatch(line)
        if header:
            old = header[2]
            active = names.get(old, old)
            start = i
            offset = len(raw) - len(raw.lstrip()) + header.start(2)
            lines[i] = raw[:offset] + active + raw[offset + len(old):]
        elif line == "end" and active is not None:
            sections[active] = lines[start:i + 1]
            lines[start] = None
            for j in range(start + 1, i + 1):
                lines[j] = False
            active = None
        elif active is not None and (let := LET.fullmatch(line)):
            match = re.match(r"call(?:\.table)?\s+(\S+)", let[3])
            if match:
                targets = ",".join(names.get(t, t) for t in match[1].split(","))
                offset = len(raw) - len(raw.lstrip()) + let.start(3) + match.start(1)
                lines[i] = raw[:offset] + targets + raw[offset + len(match[1]):]
    ordered = iter(sorted(sections))
    return "\n".join("\n".join(sections[next(ordered)]) if row is None else row
                     for row in lines if row is not False)


def rename_private(snapshot, expected_revision, names, allowed):
    """Simultaneous scoped rename. Preserve typed bodies modulo function names."""
    import re
    from ailig.g_bounded_parser_0_3 import IDENTIFIER

    before = _replay(snapshot)
    if snapshot["snapshot_sha256"] != expected_revision:
        raise ValueError("stale rename")
    if type(names) is not dict or not 1 <= len(names) <= 64:
        raise ValueError("invalid rename count")
    if type(allowed) not in (set, frozenset) or not names.keys() <= allowed:
        raise ValueError("outside rename scope")
    functions = before["interface"]["functions"]
    private = {f["name"] for f in functions if not f["export"]}
    if not names.keys() <= private or any(
        type(v) is not str or not re.fullmatch(IDENTIFIER, v) or k == v for k, v in names.items()
    ):
        raise ValueError("invalid private rename")
    if len({names.get(f["name"], f["name"]) for f in functions}) != len(functions):
        raise ValueError("function name collision")

    source = _rename_source(snapshot["source"], names)
    updated, after = _compile_snapshot(source, snapshot["source_name"])
    expected = deepcopy(functions)
    for f in expected:
        f["name"] = names.get(f["name"], f["name"])
    expected.sort(key=lambda f: f["name"])
    if (not equal(expected, after["interface"]["functions"])
            or not equal(before["interface"]["types"], after["interface"]["types"])
            or before["entrypoints"] != after["entrypoints"]):
        raise ValueError("interface drift")
    bodies = {b["function"]: b for b in after["bodies"]}
    for body in before["bodies"]:
        new = bodies[names.get(body["function"], body["function"])]
        blocks = deepcopy(body["blocks"])
        for block in blocks:
            for op in block["operations"]:
                if "callee" in op:
                    op["callee"] = names.get(op["callee"], op["callee"])
                if "callees" in op:
                    op["callees"] = [names.get(t, t) for t in op["callees"]]
        if body["entry_block"] != new["entry_block"] or not equal(blocks, new["blocks"]):
            raise ValueError("control or operand drift")

    ids = {(n["function"], n["block"], n["operation"]): n["node_id"] for n in updated["nodes"]}
    lineage = {n["node_id"]: ids[names.get(n["function"], n["function"]), n["block"], n["operation"]]
               for n in snapshot["nodes"]}
    receipt = _signed(dict(schema="ailig.rename/0.5", before=expected_revision,
                           after=updated["snapshot_sha256"], names=dict(names), nodes=lineage),
                      "receipt_sha256")
    return dict(snapshot=updated, receipt=receipt)


def replay_renames(original, current, receipts, plan):
    """Verify a bounded history against an independent ordered plan and live state."""
    if (type(receipts) is not list or not 1 <= len(receipts) <= 16
            or type(plan) is not list or len(plan) != len(receipts)):
        raise ValueError("invalid rename history length")
    _replay(original)
    state = original
    lineage = {node["node_id"]: node["node_id"] for node in original["nodes"]}
    for step, receipt in zip(plan, receipts):
        if type(step) is not dict or step.keys() != {"names", "allowed"}:
            raise ValueError("invalid rename step")
        result = rename_private(state, state["snapshot_sha256"], step["names"], step["allowed"])
        expected = result["receipt"]
        if not equal(expected, receipt):
            raise ValueError("rename receipt mismatch")
        lineage = {old: expected["nodes"][mid] for old, mid in lineage.items()}
        state = result["snapshot"]
    if not equal(state, current):
        raise ValueError("rename head mismatch")
    return lineage


def rollback_renames(original, current, receipts, plan):
    """Restore the exact prior source in memory only after full replay."""
    replay_renames(original, current, receipts, plan)
    return deepcopy(original)


def workspace_revision(snapshots):
    """Validate the snapshot set and return its order-independent revision."""
    return _index(snapshots)[2]


def _function_ranges(source):
    from ailig.g_structured_parser_0_3 import FUNCTION

    lines = source.split("\n")
    ranges = {}
    active = None
    for i, raw in enumerate(lines):
        if header := FUNCTION.fullmatch(raw.strip()):
            active = header[2]
            start = i
        elif active is not None and raw.strip() == "end":
            ranges[active] = (start, i + 1)
            active = None
    return lines, ranges


def _move_sections(source, destination, names):
    lines, ranges = _function_ranges(source)
    target, existing = _function_ranges(destination)
    inserts = {}
    for name in sorted(names):
        start, end = ranges[name]
        pos = min((i for key, (i, _) in existing.items() if key > name),
                  default=max(j for _, j in existing.values()))
        inserts.setdefault(pos, []).extend(lines[start:end])
        lines[start:end] = [None] * (end - start)
    for pos in sorted(inserts, reverse=True):
        target[pos:pos] = inserts[pos]
    return "\n".join(row for row in lines if row is not None), "\n".join(target)


def move_private(snapshots, expected_revision, source, destination, names, allowed):
    """Move a closed group of private functions between two pure modules."""
    modules, _, revision = _index(snapshots)
    if revision != expected_revision:
        raise ValueError("stale move")
    if (type(source) is not str or type(destination) is not str or source == destination
            or not {source, destination} <= modules.keys()):
        raise ValueError("invalid move endpoints")
    if (type(names) not in (set, frozenset) or not 1 <= len(names) <= 64
            or any(type(name) is not str for name in names)
            or type(allowed) not in (set, frozenset)
            or not {(source, destination, name) for name in names} <= allowed):
        raise ValueError("invalid move scope")

    def owner(module, name):
        return destination if module == source and name in names else module

    def signatures(linked):
        return {f["name"]: f for f in linked["interface"]["functions"]}

    endpoints = (source, destination)
    before = {key: _replay(modules[key]) for key in endpoints}
    private = {k for k, f in signatures(before[source]).items() if not f["export"]}
    if not names <= private or names & signatures(before[destination]).keys():
        raise ValueError("missing, exported or conflicting function")
    expected = {key: {} for key in endpoints}
    for key, linked in before.items():
        declarations = signatures(linked)
        for body in linked["bodies"]:
            name = body["function"]
            new_key = owner(key, name)
            expected[new_key][name] = (declarations[name], body["entry_block"], body["blocks"])
            for block in body["blocks"]:
                for op in block["operations"]:
                    targets = [op["callee"]] if "callee" in op else op.get("callees", [])
                    if any(owner(key, t) != new_key for t in targets):
                        raise ValueError("move crosses a call boundary")

    sources = _move_sections(*(modules[key]["source"] for key in endpoints), names)
    result = deepcopy(modules)
    for key, text in zip(endpoints, sources, strict=True):
        result[key], linked = _compile_snapshot(text, modules[key]["source_name"])
        declarations = signatures(linked)
        actual = {b["function"]: (declarations[b["function"]], b["entry_block"], b["blocks"])
                  for b in linked["bodies"]}
        if (linked["interface"]["module"] != key or before[key]["entrypoints"] != linked["entrypoints"]
                or actual != expected[key]):
            raise ValueError("move changed typed functions")

    ids = {(key, n["function"], n["block"], n["operation"]): n["node_id"]
           for key, snap in result.items() for n in snap["nodes"]}
    lineage = {n["node_id"]: ids[owner(key, n["function"]), n["function"], n["block"], n["operation"]]
               for key, snap in modules.items() for n in snap["nodes"]}
    if len(set(lineage.values())) != len(ids) or len(lineage) != len(ids):
        raise ValueError("incomplete operation mapping")
    after = canonical_hash({k: v["snapshot_sha256"] for k, v in result.items()})
    receipt = _signed(dict(schema="ailig.move/0.5", before=revision, after=after, source=source,
                           destination=destination, names=sorted(names), nodes=lineage), "receipt_sha256")
    return dict(snapshots=[result[k] for k in sorted(result)], receipt=receipt)


def verify_move(report, *args, **kwargs):
    expected = move_private(*args, **kwargs)
    if not equal(expected, report):
        raise ValueError("move replay mismatch")
    return expected


def edit_exports(snapshot, expected_revision, changes, allowed):
    """Change visibility only, with independent direction-specific authorization."""
    before = _replay(snapshot)
    if snapshot["snapshot_sha256"] != expected_revision:
        raise ValueError("stale interface")
    if (type(changes) is not dict or not 1 <= len(changes) <= 64 or type(allowed) is not dict
            or any(type(k) is not str or type(v) is not bool for k, v in allowed.items())):
        raise ValueError("invalid export plan")
    declarations = deepcopy(before["interface"]["functions"])
    functions = {f["name"]: f for f in declarations}
    lines, positions = _function_ranges(snapshot["source"])
    for name, export in changes.items():
        if type(name) is not str or type(export) is not bool or allowed.get(name) is not export:
            raise ValueError("outside export scope")
        if name not in functions or functions[name]["export"] == export:
            raise ValueError("unknown or unchanged function")
        functions[name]["export"] = export
        index = positions[name][0]
        raw = lines[index]
        header = raw.lstrip()
        lines[index] = raw[:len(raw) - len(header)] + ("export " + header if export else header[7:])
    entries = sorted(name for name, f in functions.items() if f["export"])
    if not entries:
        raise ValueError("last export")
    updated, after = _compile_snapshot("\n".join(lines), snapshot["source_name"])

    def bodies(module):
        return {b["function"]: [b["entry_block"], b["blocks"]] for b in module["bodies"]}

    if (not equal(declarations, after["interface"]["functions"])
            or not equal(snapshot["nodes"], updated["nodes"])
            or not equal(bodies(before), bodies(after))
            or not equal(entries, after["entrypoints"])
            or before["interface"]["module"] != after["interface"]["module"]
            or not equal(before["interface"]["types"], after["interface"]["types"])):
        raise ValueError("interface drift")
    receipt = _signed(dict(schema="ailig.exports/0.5", before=expected_revision,
                           after=updated["snapshot_sha256"], changes=dict(changes),
                           previous=before["entrypoints"], current=entries), "receipt_sha256")
    return dict(snapshot=updated, receipt=receipt)


def verify_exports(report, snapshot, expected_revision, changes, allowed):
    expected = edit_exports(snapshot, expected_revision, changes, allowed)
    if not equal(expected, report):
        raise ValueError("export replay mismatch")
    return expected


def edit_linked_exports(root, snapshots, packages, expected_link, changes, allowed, *, intermediates=None):
    """Stage visibility changes and preserve the compiled consumer exactly."""
    before = link_workspace(root, snapshots, packages, intermediates=intermediates)["link"]
    if expected_link != before["link_sha256"]:
        raise ValueError("stale consumer or dependency")
    modules, _, _ = _index(snapshots)
    if (type(changes) is not dict or not changes or type(allowed) is not dict
            or not changes.keys() <= modules.keys() or not changes.keys() <= allowed.keys()):
        raise ValueError("invalid provider scope")
    receipts = {}
    for name in sorted(changes):
        old = modules[name]
        result = edit_exports(old, old["snapshot_sha256"], changes[name], allowed[name])
        modules[name] = result["snapshot"]
        receipts[name] = result["receipt"]
    updated = [deepcopy(modules[k]) for k in sorted(modules)]
    workspace = link_workspace(root, updated, packages, intermediates=intermediates)
    if not equal(before["linked"], workspace["link"]["linked"]):
        raise ValueError("compiled consumer changed")
    receipt = _signed(dict(schema="ailig.linked-exports/0.5", before=expected_link,
                           after=workspace["link"]["link_sha256"], providers=receipts),
                      "receipt_sha256")
    return dict(snapshots=updated, workspace=workspace, receipt=receipt)


def verify_linked_exports(report, *args, **kwargs):
    expected = edit_linked_exports(*args, **kwargs)
    if not equal(expected, report):
        raise ValueError("linked export replay mismatch")
    return expected
