"""Sequential paired trial of RFC verification with and without local reuse."""
import json
from tools.context2b import rfc, timing

OUT = timing.OUT.with_name("cache_trial.json")


def schedule(seed):
    for i, arm in timing.schedule(seed):
        yield i, "reuse" if arm == "verified" else "fresh"


def prepare(i, arm, previous=None):
    return rfc.prompt(i, "verified", previous, reuse=arm == "reuse")


def check_counts(data, order):
    # Independent model of the cold cache. This trial fits below the eviction limit.
    seen = set()
    digests = {}
    for (i, arm), rows in zip(order, data["records"], strict=True):
        for attempt, row in enumerate(rows):
            keys = set()
            if arm == "reuse" and attempt == 0:
                keys = {(k, v) for k, v in rfc.damaged(i).items() if k != rfc.ROOT}
            rfc.require(row["hits"] == len(keys & seen) and row["misses"] == len(keys - seen),
                        "local cache drift")
            seen.update(keys)
            rfc.require(len(seen) <= rfc._passes.cache_info().maxsize, "eviction not modeled")
            if attempt == 0:
                digest = row["prompt_sha256"]
                rfc.require(digests.setdefault(i, digest) == digest, "unequal paired prompts")


def summarize(data):
    from tools.context2b.replay_rfc import audit_ordered
    order = list(schedule(data["seed"]))
    records = data["records"]
    check_counts(data, order)
    rfc._passes.cache_clear()
    try:
        stats = audit_ordered(records, order, ("fresh", "reuse"), render=prepare)
    finally:
        rfc._passes.cache_clear()
    return timing.durations_by_arm(stats, order, records)


if __name__ == "__main__":
    print(json.dumps(summarize(json.loads(OUT.read_text())), indent=2))
