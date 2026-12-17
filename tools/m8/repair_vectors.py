"""Generate deterministic conformance inputs with the Python reference."""
import json
from pathlib import Path

from ailig import cfg_benchmark_0_5 as bench
from ailig import graph_transaction_0_5 as cfg
from ailig.ai_typed_patch_0_4 import build_snapshot, _replay

PATH = Path(__file__).resolve().parents[2] / "ailig/conformance/graph_repairs_0_5.json"


def linked():
    source = """ailig 0.3
module arithmetic
profile pure
export fn compute(value:u64) -> u64
  block entry(value:u64)
    let twice:u64 = u64.add.checked value value
    return twice
end
"""
    consumer = """ailig 0.3
module consumer
profile pure
import lib.compute(value:u64) -> u64
export fn main(value:u64) -> u64
  block entry(value:u64)
    let result:u64 = call lib.compute value
    return result
end
"""
    base = [build_snapshot(source)]
    packages = {"arithmetic": "lib"}
    site = ("arithmetic", "compute", "entry")
    ty = next(t["type_sha256"] for t in _replay(base[0])["interface"]["types"]
              if t["type"].get("name") == "u64")
    patch = cfg.propose(base, {site: "return value"})
    for name, target in (("linked", 21), ("consumer-veto", 42)):
        cases = [dict(module=module, entrypoint=fn, arguments=[dict(type_sha256=ty, value=21)],
                      expected=dict(type_sha256=ty, value=value))
                 for module, fn, value in [("arithmetic", "compute", 21), ("consumer", "main", target)]]
        root = consumer.replace("lib.compute", "middle.main")
        layers = {"middle": consumer.replace("module consumer", "module relay")}
        digest = cfg.link_workspace(root, base, packages, intermediates=layers)["link"]["link_sha256"]
        request = dict(command="repair_linked", root=root, snapshots=base, packages=packages,
                       expected_link=digest, intermediates=layers, candidates=[patch],
                       allowed=[list(site)], cases=cases)
        report = cfg.repair_linked(root, base, packages, digest, [patch], {site}, cases, intermediates=layers)
        yield name, request, report


def vectors():
    rows = {}
    for name, req, held in bench.tasks():
        # Conformance exercises all examples. No held-out performance claim.
        req["cases"] += held
        scope = {tuple(site) for site in req["allowed"]}
        report = cfg.repair(req["snapshots"], req["candidates"], scope, req["cases"])
        rows[name] = dict(request=req, report_sha256=report["report_sha256"])
    for name, req, report in linked():
        rows[name] = dict(request=req, report_sha256=report["report_sha256"])
    return dict(schema="ailig.repair-vectors/0.5", tasks=rows)


if __name__ == "__main__":
    print(json.dumps(vectors(), indent=2, sort_keys=True))
