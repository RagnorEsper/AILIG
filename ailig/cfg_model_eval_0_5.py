"""Offline Portuguese intent classifier for one bounded AILIG repair task."""
import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
import tracemalloc

from ailig import cfg_benchmark_0_5 as bench
from ailig.canonical import canonical_hash
from ailig.memory_json_0_4 import equal

EVIDENCE = Path(__file__).with_name("evidence") / "cfg_model_eval_0_5.json"
LABELS = ("y", "z", "skip")
TRAIN = {
    "y": ("retorne o segundo argumento", "escolha y", "devolva o segundo valor",
          "selecione o parâmetro y", "use a entrada do meio", "retorne y"),
    "z": ("retorne o terceiro argumento", "escolha z", "devolva o último valor",
          "selecione o parâmetro z", "use a entrada final", "retorne z"),
    "skip": ("não altere o código", "mantenha x", "preserve o primeiro valor",
             "não faça nada", "sem mudança", "mantenha o primeiro argumento"),
}
TEST = (
    ("use o segundo argumento", "y"), ("devolva y", "y"),
    ("escolha a entrada do meio", "y"), ("retorne o parâmetro y", "y"),
    ("ignore z e selecione y", "y"), ("não quero o terceiro, use o segundo", "y"),
    ("use o terceiro argumento", "z"), ("devolva z", "z"),
    ("selecione a entrada final", "z"), ("retorne o último valor", "z"),
    ("ignore y e selecione z", "z"), ("não quero o segundo, use o terceiro", "z"),
    ("preserve x", "skip"), ("não faça mudança", "skip"),
    ("mantenha o código", "skip"), ("deixe o primeiro argumento", "skip"),
    ("não retorne y nem z", "skip"), ("sem alteração no primeiro valor", "skip"),
)


def merge(seq, pair, token):
    out = []
    i = 0
    while i < len(seq):
        if tuple(seq[i:i + 2]) == pair:
            out.append(token)
            i += 2
        else:
            out.append(seq[i])
            i += 1
    return out


def encode(text, merges):
    seq = list(text.encode("utf-8"))
    for token, pair in enumerate(merges, 256):
        seq = merge(seq, tuple(pair), token)
    return seq


def train():
    corpus = [list(s.encode()) for label in LABELS for s in TRAIN[label]]
    merges = []
    for token in range(256, 320):
        pairs = Counter(pair for seq in corpus for pair in zip(seq, seq[1:]))
        if not pairs or max(pairs.values()) < 2:
            break
        pair = min(pairs, key=lambda p: (-pairs[p], p))
        merges.append(list(pair))
        corpus = [merge(seq, pair, token) for seq in corpus]
    weights = {}
    for label in LABELS:
        counts = Counter(t for s in TRAIN[label] for t in encode(s, merges))
        weights[label] = [1 + counts[t] for t in range(256 + len(merges))]
    return dict(algorithm="multinomial-nb-laplace-1-uniform", weights=weights,
                tokenizer=dict(kind="utf8-byte-bpe", merges=merges))


def predict(tokens, weights):
    # Exact likelihood ratios with uniform priors and a stable tie order.
    best, numerator, denominator = None, 0, 1
    for label in LABELS:
        row = weights[label]
        n, d = 1, sum(row) ** len(tokens)
        for token in tokens:
            n *= row[token]
        if n * denominator > numerator * d:
            best, numerator, denominator = label, n, d
    return best


def evaluate(model):
    merges = model["tokenizer"]["merges"]
    _, req, _ = next(bench.tasks())
    base = req["snapshots"]
    ty = req["cases"][0]["expected"]["type_sha256"]
    rows = []
    for prompt, target in TEST:
        tokens = encode(prompt, merges)
        prediction = predict(tokens, model["weights"])
        statement = "return " + prediction if prediction != "skip" else ""
        # Only the scorer sees the label, examples and controls.
        def case(values):
            args = [dict(type_sha256=ty, value=v) for v in values]
            return dict(module="bench", entrypoint="pick", arguments=args,
                        expected=args[{"skip": 0, "y": 1, "z": 2}[target]].copy())

        public = [case((1, 2, 2))]
        controls = [case(values) for values in ((5, 5, 7), (7, 5, 7), (0, 9, 1))]
        candidates = [bench.cfg.propose(base, {bench.SITE: statement})] if statement else []
        report = bench.cfg.repair(base, candidates, {bench.SITE}, public)
        selected = report.get("result", req)["snapshots"][0]
        before, after = [bench._evaluate(s, controls, report["limits"]) for s in (base[0], selected)]
        regressions = sum(a["passed"] and not b["passed"] for a, b in zip(before, after, strict=True))
        rows.append(dict(prompt=prompt, target=target, prediction=prediction,
                         input_tokens=len(tokens), output_tokens=len(encode(statement, merges)),
                         attempts=len(report["attempts"]), accepted="result" in report,
                         passed=all(r["passed"] for r in after), regressions=regressions,
                         report_sha256=report["report_sha256"], controls_sha256=canonical_hash(controls),
                         outcomes_sha256=canonical_hash(after)))
    totals = {k: sum(r[k] for r in rows) for k in
              ("input_tokens", "output_tokens", "attempts", "accepted", "passed", "regressions")}
    totals.update(tasks=len(rows), errors=sum(r["prediction"] != r["target"] for r in rows),
                  abstentions=sum(r["prediction"] == "skip" for r in rows),
                  accepted_failures=sum(r["accepted"] and not r["passed"] for r in rows))
    result = dict(schema="ailig.cfg-model-eval/0.5", model_sha256=canonical_hash(model),
                  tokenizer_sha256=canonical_hash(model["tokenizer"]), train_sha256=canonical_hash(TRAIN),
                  test_sha256=canonical_hash(TEST), source_sha256=base[0]["snapshot_sha256"],
                  totals=totals, rows=rows)
    return dict(result, evaluation_sha256=canonical_hash(result))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    model = train()
    if args.measure:
        tracemalloc.start()
    start = perf_counter_ns()
    result = evaluate(model)
    elapsed = perf_counter_ns() - start
    if args.measure:
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    if args.check and not equal(result, json.loads(EVIDENCE.read_text(encoding="utf-8"))):
        raise SystemExit("model evaluation mismatch")
    output = result["totals"] if args.check else result
    if args.measure:
        output = dict(result=output, elapsed_ns=elapsed, peak_python_bytes=peak)
    print(json.dumps(output, indent=2, sort_keys=True, ensure_ascii=True))


if __name__ == "__main__":
    main()
