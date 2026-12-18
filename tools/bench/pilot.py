"""Correctness first, then optionally measure one fresh Linux process per sample."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
from typing import NamedTuple

from ailig.canonical import canonical_bytes, canonical_hash
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_project_0_3 import build_structured_project_manifest_0_3, build_structured_project_0_3
from ailig.structured_runtime_artifact_0_3 import build_structured_runtime_artifact_0_3
from tools.bench.corpus import TASKS, batch_case, vectors

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BATCH_SIZES = (16, 128)
SAMPLE_INDEX = {"expr": 2, "store": 2, "vm": 0, "rle": 3}
LANGUAGES = ("ailig", "python", "rust", "c")
CORPUS = "b96fe35ec7b3847cfd30e37af7f16a0516c4951c31d9cdbc4f88f010c159a8e2"
REFERENCE = "315ee5f8419def6955243b60da9113c21cc3437d"
TREE = "893ea5d61197f60bed4bf769e621c3db22f37df7"


class App(NamedTuple):
    path: Path
    artifact_sha256: str
    result_type: str
    input_type: str


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, timeout=30, text=True).strip()


def batch_source(task, source, count):
    head, functions = source.split("export fn main", 1)
    lines = [f"export fn batch(input:array<u64,{count}>,state:u64) -> u64",
             f"  block entry(input:array<u64,{count}>,state:u64)",
             "    let factor:u64 = 257",
             "    let sum0:u64 = 0"]
    for i in range(count):
        initial = "state" if not i or task == "rle" else f"result{i-1}"
        lines += [f"    let item{i}:u64 = array.get {i} input",
                  f"    let result{i}:u64 = call main item{i} {initial}",
                  f"    let prev{i}:u64 = u64.mul.wrapping sum{i} factor",
                  f"    let sum{i+1}:u64 = u64.add.wrapping prev{i} result{i}"]
    return head + "\n".join(lines) + f"\n    return sum{count}\nend\nfn main" + functions


def artifact(task, temp, count=1):
    path = HERE / (task + ".ailig")
    source = path.read_bytes().decode("utf8")
    if count > 1:
        source = batch_source(task, source, count)
    limits = build_structured_linked_execution_limits_0_3(16, 100000, 200000, 65536, 1048576)
    manifest = build_structured_project_manifest_0_3(
        "bench", path.name, sha256(source.encode()).hexdigest(), "batch" if count > 1 else "main", limits, [])
    build = build_structured_project_0_3(manifest, source)
    runtime = build_structured_runtime_artifact_0_3(build)
    target = temp / f"{task}-{count}.json"
    target.write_bytes(canonical_bytes(runtime))
    types = {t["type"].get("name", t["type"]["kind"]): t["type_sha256"] for t in build["interface"]["types"]}
    return App(target, runtime["artifact_sha256"], types["u64"], types["array" if count > 1 else "u64"])


def prepare(temp):
    manifest = ROOT / "ailig/validator-rs/Cargo.toml"
    subprocess.run(["cargo", "build", "--locked", "--release", "--manifest-path", manifest,
                    "--target-dir", manifest.parent / "target", "--bin", "ailig"],
                   check=True, cwd=ROOT, timeout=900)
    for src, name in [(HERE / "programs.c", "c"), (ROOT / "ailig/packaging/measure_linux.c", "measure")]:
        subprocess.run(["cc", "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror", src,
                        "-o", temp / name], check=True, timeout=60)
    subprocess.run(["rustc", "--edition", "2024", "-D", "warnings", "-O", HERE / "programs.rs",
                    "-o", temp / "rust"], check=True, timeout=60)
    return dict(ailig=manifest.parent / "target/release/ailig", python=Path(sys.executable),
                rust=temp / "rust", c=temp / "c")


def commands(task, case, binary, app):
    raw = bytes.fromhex(case["data_hex"])
    words = [int.from_bytes(raw[i:i+8], "little") for i in range(0, len(raw), 8)]
    initial = case["initial"]
    args = [task, str(initial), *map(str, words)]
    typed = [dict(type_sha256=app.input_type, value=words if len(words) > 1 else words[0]),
             dict(type_sha256=app.result_type, value=initial)]
    return dict(ailig=[binary["ailig"], "exec", app.path, json.dumps(typed)],
                python=[binary["python"], "-I", "-S", HERE / "programs.py", *args],
                rust=[binary["rust"], *args], c=[binary["c"], *args])


def check_output(language, raw, expected, app):
    result = json.loads(raw)
    if language == "ailig":
        if (result["status"] != "succeeded" or result["artifact_sha256"] != app.artifact_sha256
                or result["type_sha256"] != app.result_type):
            raise ValueError("wrong AILIG execution identity")
        result = result["value"]
    if type(result) is not int or result != expected:
        raise ValueError(f"{language} returned {result!r} instead of {expected!r}")
    return result


def invoke(language, command, expected, app, helper=None):
    args = [helper, *command] if helper else command
    process = subprocess.run(args, capture_output=True, check=True, timeout=30,
                             env={"PATH": "", "LC_ALL": "C"}, cwd=app.path.parent)
    actual = check_output(language, process.stdout, expected, app)
    if helper is None:
        return actual
    sample = json.loads(process.stderr)
    if type(sample["peak_rss_kib"]) is int and sample["peak_rss_kib"] == 0:
        sample["peak_rss_kib"] = None
    return sample


def sample_processes(task, case, binary, app, helper, samples):
    commands_by_lang = commands(task, case, binary, app)
    raw = {language: [] for language in LANGUAGES}
    for iteration in range(samples + 1):
        start = iteration % len(LANGUAGES)
        for language in LANGUAGES[start:] + LANGUAGES[:start]:
            sample = invoke(language, commands_by_lang[language], case["expected"], app, helper)
            if iteration:
                raw[language].append(sample)
    return {key: summarize(rows) for key, rows in raw.items()}


def summarize(rows):
    for row in rows:
        if (set(row) != {"wall_ns", "cpu_us", "peak_rss_kib"}
                or type(row["wall_ns"]) is not int or row["wall_ns"] <= 0
                or type(row["cpu_us"]) is not int or row["cpu_us"] < 0
                or (row["peak_rss_kib"] is not None and
                    (type(row["peak_rss_kib"]) is not int or row["peak_rss_kib"] <= 0))):
            raise ValueError("invalid process measurement")
    return dict(samples=rows, median_wall_ns=statistics.median(r["wall_ns"] for r in rows),
                median_cpu_us=statistics.median(r["cpu_us"] for r in rows),
                max_rss_kib=max((r["peak_rss_kib"] for r in rows if r["peak_rss_kib"]), default=None))


def sources():
    files = sorted(p for p in HERE.iterdir() if p.suffix in (".py", ".c", ".rs", ".ailig"))
    return {p.name: digest(p) for p in files}


def run(samples):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("pilot requires Linux x86-64")
    if type(samples) is not int or not 0 <= samples <= 99 or (samples and samples % 2 == 0):
        raise ValueError("expected zero or an odd number of samples up to 99")
    cases = vectors()
    if canonical_hash(cases) != CORPUS:
        raise ValueError("pilot corpus changed")
    if (output("git", "rev-parse", "HEAD:ailig") != TREE
            or output("git", "rev-parse", REFERENCE + ":ailig") != TREE
            or output("git", "status", "--porcelain", "--", "ailig")):
        raise ValueError("benchmark requires the unmodified AILIG reference tree")
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        binary = prepare(temp)
        sizes = (1, *BATCH_SIZES)
        apps = {(task, n): artifact(task, temp, n) for task in TASKS for n in sizes}
        results = {}
        for task in TASKS:
            results[task] = {}
            for n in sizes:
                app = apps[task, n]
                rows = []
                inputs = cases[task] if n == 1 else [batch_case(task, cases[task], n)]
                for case in inputs:
                    actual = {lang: invoke(lang, argv, case["expected"], app)
                              for lang, argv in commands(task, case, binary, app).items()}
                    rows.append(dict(**case, outputs=actual))
                results[task][str(n)] = dict(artifact_sha256=app.artifact_sha256, cases=rows)
        # Run every correctness control before collecting any process metrics.
        if samples:
            for task in TASKS:
                for n in sizes:
                    idx = SAMPLE_INDEX[task] if n == 1 else 0
                    entry = results[task][str(n)]
                    entry["sample_case"] = idx
                    entry["measurements"] = sample_processes(
                        task, entry["cases"][idx], binary, apps[task, n], temp / "measure", samples)
        cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")), None)
        return dict(schema="ailig.comparison-pilot/0.1", reference=REFERENCE, ailig_tree=TREE,
                    corpus_sha256=CORPUS, sources=sources(),
                    binaries={k: digest(path) for k, path in binary.items()}, helper_sha256=digest(temp / "measure"),
                    environment=dict(python=platform.python_version(), rustc=output("rustc", "--version"),
                                     cc=output("cc", "--version").splitlines()[0], kernel=platform.release(),
                                     libc=platform.libc_ver(), cpu=cpu, arch=platform.machine()),
                    samples=samples, measurement_scope="fresh process with input and output",
                    inference_usage=None, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=0, help="measured runs per task and language")
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    report = run(options.samples)
    options.output.write_bytes(canonical_bytes(report) + b"\n")
    print("All 72 cases matched across four languages.", canonical_hash(report))
