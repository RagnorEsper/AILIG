"""Opt-in live sessions, never run by CI."""
from concurrent.futures import ThreadPoolExecutor
import json
import argparse
import subprocess
import tempfile
from time import perf_counter_ns

from tools.clarify_live.pilot import checked, digest
from tools.novel.evaluate import require


def collect(pair, path):
    index, task = pair
    command = ["codex", "exec", "-c", "project_doc_max_bytes=0", "-c",
               'model_reasoning_effort="medium"', "--skip-git-repo-check",
               "--ephemeral", "--sandbox", "read-only", "--json", "-"]
    with tempfile.TemporaryDirectory() as directory:
        start = perf_counter_ns()
        run = subprocess.run(command, input=task["prompt"].encode(), capture_output=True,
                             cwd=directory, timeout=240)
        elapsed = perf_counter_ns()-start
    if run.returncode:
        raise RuntimeError(run.stderr.decode()[-250:])
    events = [json.loads(line) for line in run.stdout.splitlines()]
    kinds = [e["item"]["type"] for e in events if e["type"] == "item.completed"]
    print(index, kinds, events[-1]["type"], flush=True)
    require(events[-1]["type"] == "turn.completed", "incomplete")
    usage = events[-1]["usage"]
    messages = [e["item"]["text"] for e in events if e["type"] == "item.completed"
                and e["item"]["type"] == "agent_message"]
    answer = messages[-1].strip() if messages else ""
    session = next(e["thread_id"] for e in events if e["type"] == "thread.started")
    row = dict(kinds=kinds, index=index, session=digest(session), prompt=digest(task["prompt"]),
               answer=answer, usage=usage, elapsed_ns=elapsed)
    with path.open("a") as f:
        f.write(json.dumps(row)+"\n")
    print(index, answer, usage, flush=True)


if __name__ == "__main__":
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    path = parser.parse_args().output
    path.touch(exist_ok=False)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda pair: collect(pair, path), enumerate(checked())))
