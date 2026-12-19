"""Run a new, explicitly requested live trial. Never invoked by CI."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess
import tempfile
from time import perf_counter_ns

from tools.context2b import cache_trial, rfc


def response(raw):
    events = [json.loads(line) for line in raw.splitlines()]
    rfc.require(events and events[-1]["type"] == "turn.completed", "incomplete Codex turn")
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    rfc.require(items and all(item["type"] == "agent_message" for item in items),
                "unexpected tool use or empty answer")
    return items[-1]["text"].strip(), events[-1]["usage"]


def run_pair_member(index, arm, directory):
    rows = []
    previous = None
    command = ["codex", "exec", "-c", "project_doc_max_bytes=0", "-c",
               'model_reasoning_effort="medium"', "--skip-git-repo-check",
               "--ephemeral", "--sandbox", "read-only", "--json", "-"]
    for _ in range(2):
        before = rfc._passes.cache_info()
        start = perf_counter_ns()
        text = cache_trial.prepare(index, arm, previous)
        ready = perf_counter_ns()
        raw = subprocess.run(command, cwd=directory, input=text.encode(),
                             capture_output=True, timeout=180, check=True).stdout
        end = perf_counter_ns()
        answer, usage = response(raw)
        success = rfc.correct(index, answer)
        elapsed = perf_counter_ns() - start
        after = rfc._passes.cache_info()
        rows.append(dict(index=index, arm=arm, hits=after.hits-before.hits,
                         misses=after.misses-before.misses, answer=answer, usage=usage,
                         prompt_sha256=sha256(text.encode()).hexdigest(),
                         prep_ns=ready-start, cli_ns=end-ready, total_ns=elapsed))
        if success:
            break
        previous = answer
    return rows


def collect(output, seed):
    rfc._passes.cache_clear()
    version = subprocess.check_output(["codex", "--version"], text=True).strip()
    data = dict(seed=seed, cli=version, records=[])
    with output.open("x", encoding="utf-8") as stream, tempfile.TemporaryDirectory() as tmp:
        for index, arm in cache_trial.schedule(seed):
            data["records"].append(run_pair_member(index, arm, tmp))
            stream.seek(0)
            json.dump(data, stream, indent=2)
            stream.truncate()
            stream.flush()
    return cache_trial.summarize(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-output", required=True, type=Path,
                        help="New JSON path. Consumes 12 to 24 Codex calls.")
    parser.add_argument("--seed", default=secrets.token_hex(16))
    args = parser.parse_args()
    print(json.dumps(collect(args.live_output, args.seed), indent=2))
