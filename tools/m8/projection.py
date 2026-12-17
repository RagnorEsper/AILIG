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


def main():
    try:
        raw = sys.stdin.buffer.read(4194305)
        if len(raw) > 4194304:
            raise ValueError("request too large")
        req = json.loads(raw.decode("utf-8"))
        if type(req) is not dict:
            raise ValueError("expected object")
        args = req["snapshot"], req["node_ids"]
        if req["command"] == "project":
            output = project(*args)
        elif req["command"] == "verify":
            output = verify(*args, req["report"])
        else:
            raise ValueError("unknown command")
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        print(json.dumps(dict(error="invalid_projection", message=str(exc))), file=sys.stderr)
        return 1
    print(json.dumps(output, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
