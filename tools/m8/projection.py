"""Read-only, replayable operation provenance for pure AILIG-G snapshots."""
import json
import sys

from ailig.ai_typed_patch_0_4 import select
from ailig.canonical import canonical_hash
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.memory_json_0_4 import equal


def project(snapshot, node_ids):
    context = select(snapshot, node_ids)
    mapping = build_g_structured_source_map_0_3(snapshot["source"], snapshot["source_name"])
    positions = {(e["function"], e["block"], e["identity"]): e
                 for e in mapping["entries"] if e["kind"] == "operation"}
    rows = []
    for node in context["nodes"]:
        key = node["function"], node["block"], node["operation"]
        pos = positions[key]
        cir = node["cir"]
        targets = [cir["callee"]] if "callee" in cir else cir.get("callees", [])
        rows.append(dict(node_id=node["node_id"], revision_sha256=node["revision_sha256"],
                         function=key[0], block=key[1], operation=key[2], opcode=cir["op"],
                         origin={k: pos[k] for k in ("line", "column", "end_column")},
                         statement=node["statement"], direct_effects=cir["effects"],
                         targets=targets, inputs=cir["inputs"], outputs=cir["outputs"]))
    report = dict(schema="ailig.audit-projection/0.5", read_only=True, nodes=rows,
                  source_name=snapshot["source_name"], source_sha256=mapping["source_sha256"],
                  snapshot_sha256=snapshot["snapshot_sha256"], context_sha256=context["context_sha256"],
                  linked_sha256=mapping["linked_sha256"])
    return dict(report, projection_sha256=canonical_hash(report))


def verify(snapshot, node_ids, report):
    expected = project(snapshot, node_ids)
    if not equal(expected, report):
        raise ValueError("projection replay mismatch")
    return expected


def diagnose(source, source_name):
    from hashlib import sha256
    from ailig.ai_typed_patch_0_4 import build_snapshot, MAX_SOURCE_BYTES
    from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
    from ailig.g_structured_parser_0_3 import compile_g_structured_0_3

    if type(source) is not str or type(source_name) is not str:
        raise ValueError("source and source_name must be strings")
    data = source.encode("utf-8")
    report = dict(schema="ailig.graph-diagnostics/0.5", source_name=source_name,
                  source_sha256=sha256(data).hexdigest(), status="rejected",
                  read_only=True, diagnostics=[], snapshot_sha256=None)

    def reject(phase, code, line=0, column=0):
        report["diagnostics"].append(dict(severity="error", phase=phase, code=code,
                                          line=line, column=column))

    if not source_name or len(source_name.encode()) > 4096 or "\\" in source_name:
        reject("input", "invalid_source_name")
    elif len(data) > MAX_SOURCE_BYTES or any(c in source for c in "\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
        reject("input", "invalid_source_bounds")
    else:
        try:
            compile_g_structured_0_3(source)
        except BoundedSyntaxError as error:
            reject("frontend", error.code, error.line, error.column)
        else:
            try:
                snap = build_snapshot(source, source_name)
            except ValueError:
                reject("snapshot", "snapshot_rejected")
            else:
                report.update(status="accepted", snapshot_sha256=snap["snapshot_sha256"])
    return dict(report, report_sha256=canonical_hash(report))


def verify_diagnostics(source, source_name, report):
    expected = diagnose(source, source_name)
    if not equal(expected, report):
        raise ValueError("diagnostics replay mismatch")
    return expected


def main():
    try:
        raw = sys.stdin.buffer.read(4194305)
        if len(raw) > 4194304:
            raise ValueError("request too large")
        req = json.loads(raw.decode("utf-8"))
        if type(req) is not dict:
            raise ValueError("expected object")
        if req["command"] == "diagnose":
            output = diagnose(req["source"], req["source_name"])
        elif req["command"] == "verify_diagnostics":
            output = verify_diagnostics(req["source"], req["source_name"], req["report"])
        elif req["command"] == "project":
            output = project(req["snapshot"], req["node_ids"])
        elif req["command"] == "verify":
            output = verify(req["snapshot"], req["node_ids"], req["report"])
        else:
            raise ValueError("unknown command")
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        print(json.dumps(dict(error="invalid_projection", message=str(exc))), file=sys.stderr)
        return 1
    print(json.dumps(output, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
