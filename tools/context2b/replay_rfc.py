"""Validate multi-module symbol repairs with both structured runtimes."""
import json
import tempfile
from hashlib import sha256
from pathlib import Path

from tools.modules.replay import (
    StructuredPackageStore03, build_structured_project_manifest_0_3,
    build_structured_package_lock_0_3, compare, compile_both, require,
)
from tools.context2b.rfc import (
    OUT, ROOT, NAMES, SCENARIOS, baseline, damaged, edit, correct, prompt,
    exhaustive, probes,
)


def validate(modules, tests):
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        store = StructuredPackageStore03(tmp/"store")
        deps = {name: compile_both(tmp, modules[name]) for name in NAMES}
        for artifact in deps.values():
            store.publish(artifact)
        base = deps[NAMES[0]]
        typ = next(t["type_sha256"] for t in base["linked"]["interface"]["types"]
                   if t["type"].get("name") == "u64")
        cases = []
        for mode, name in enumerate(NAMES):
            for (word,), expected in tests[name]:
                args = [dict(type_sha256=typ, value=v) for v in (mode, word)]
                cases.append(dict(name=f"case{len(cases):04}", arguments=args,
                                  expected=dict(status="succeeded", value=expected)))
        src = modules[ROOT]
        manifest = build_structured_project_manifest_0_3("codec", "pipeline.ailig",
            sha256(src.encode()).hexdigest(), "main", base["limits"], cases)
        lock = build_structured_package_lock_0_3(manifest["manifest_sha256"], [
            dict(name=k, artifact_sha256=v["artifact_sha256"]) for k, v in sorted(deps.items())])
        return compare(tmp, src, deps, manifest, lock)


def verify():
    tests = exhaustive()
    for name, vectors in probes().items():
        for (word,), char in vectors:
            require(tests[name][word][1] == char, "RFC mismatch")
    print(validate(baseline(), tests)["tests"], "reference checks", flush=True)
    for i in range(len(SCENARIOS)):
        try:
            validate(damaged(i), tests)
        except ValueError as exc:
            failed = exc.args[0]
            if not (isinstance(failed, list) and failed and
                    all(key.startswith("case") for key in failed)):
                raise
            modes = {int(key[4:])//256 for key in failed}
            require(modes == {m for m, _, _ in SCENARIOS[i]}, "missing witness")
            print(i, len(failed), "failures", flush=True)
        else:
            raise ValueError("undetected fault")


def audit(records):
    arms = ("full", "selected", "exhaustive", "verified")
    order = [(k//2, arms[(k+k//2)%2]) if k < 12 else (k%6, arms[k//6])
             for k in range(len(arms)*len(SCENARIOS))]
    return audit_ordered(records, order, arms)


def audit_ordered(records, order, arms, render=prompt):
    stats = {arm: dict(first=0, solved=0, attempts=0, tokens=0, more=0,
                       reasoning=0, cached=0) for arm in arms}
    require(len(records) == len(arms)*len(SCENARIOS), "missing trials")
    for (i, arm), rows in zip(order, records, strict=True):
        result = stats[arm]
        require(1 <= len(rows) <= 2, "attempt count")
        for j, row in enumerate(rows):
            previous = rows[0]["answer"] if j else None
            digest = sha256(render(i, arm, previous).encode()).hexdigest()
            require(row["prompt_sha256"] == digest and row["index"] == i
                    and row["arm"] == arm, "request drift")
            u = row["usage"]
            require(u["input_tokens"] >= u["cached_input_tokens"] >= 0 and
                    u["output_tokens"] >= u["reasoning_output_tokens"] >= 0, "invalid usage")
            result["attempts"] += 1
            result["tokens"] += u["input_tokens"] + u["output_tokens"]
            result["cached"] += u["cached_input_tokens"]
            result["reasoning"] += u["reasoning_output_tokens"]
            result["more"] += int(row["answer"] == "MORE")
            if not correct(i, row["answer"]):
                require(len(rows) == 2, "missing retry")
                continue
            require(j == len(rows)-1, "extra retry")
            fixed = damaged(i)
            bad = {(NAMES[m], var): value for m, var, value in SCENARIOS[i]}
            for line in row["answer"].splitlines():
                name, var, value = line.split()
                edit(fixed, name, var, bad[name, var], int(value))
            require(fixed == baseline(), "repair mismatch")
            result["first"] += int(j == 0)
            result["solved"] += 1
    return stats


if __name__ == "__main__":
    print(audit(json.loads(OUT.read_text())))
    verify()
