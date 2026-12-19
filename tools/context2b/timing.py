"""Balanced paired comparison of full and verified RFC 4648 prompts."""
import json
from random import Random

from tools.context2b.rfc import OUT as RFC, SCENARIOS, require

OUT = RFC.with_name("timing.json")
ARMS = ("full", "verified")


def schedule(seed):
    rng = Random(seed)
    indices = list(range(len(SCENARIOS)))
    rng.shuffle(indices)
    first = set(rng.sample(indices, len(indices)//2))
    for i in indices:
        for arm in ARMS if i in first else reversed(ARMS):
            yield i, arm


def summarize(data):
    from tools.context2b.replay_rfc import audit_ordered
    order = list(schedule(data["seed"]))
    records = data["records"]
    stats = audit_ordered(records, order, ARMS)
    return durations_by_arm(stats, order, records)


def durations_by_arm(stats, order, records):
    from statistics import median
    for arm in stats:
        trials = [rows for (_, name), rows in zip(order, records, strict=True) if name == arm]
        all_rows = [row for rows in trials for row in rows]
        for row in all_rows:
            require(all(type(row[key]) is int and row[key] > 0
                        for key in ("prep_ns", "cli_ns", "total_ns")), "invalid duration")
            require(row["total_ns"] >= row["prep_ns"] + row["cli_ns"], "inconsistent duration")
        for field in ("prep_ns", "cli_ns", "total_ns"):
            stats[arm][field] = sum(row[field] for row in all_rows)
        durations = [sum(row["total_ns"] for row in rows) for rows in trials]
        stats[arm]["median_ms"] = median(durations) / 1e6
    return stats


if __name__ == "__main__":
    print(json.dumps(summarize(json.loads(OUT.read_text())), indent=2))


def measure_reuse(data):
    """Time local preparation alone and compare with the captured request hashes."""
    from hashlib import sha256
    from time import perf_counter_ns
    from tools.context2b.rfc import _passes, prompt
    samples = []
    order = list(schedule(data["seed"]))
    for reuse in (False, True):
        _passes.cache_clear()
        for (i, arm), rows in zip(order, data["records"], strict=True):
            if arm != "verified":
                continue
            start = perf_counter_ns()
            text = prompt(i, arm, reuse=reuse)
            elapsed = perf_counter_ns() - start
            digest = sha256(text.encode()).hexdigest()
            require(digest == rows[0]["prompt_sha256"], "prepared request changed")
            samples.append(dict(index=i, reuse=reuse, prep_ns=elapsed, digest=digest))
    _passes.cache_clear()
    return samples
