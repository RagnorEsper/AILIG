"""Compare two trusted Linux readers on the current bootstrap corpus."""
import argparse
import json
import random
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def compare(readers, mode, data, case, valid=True, added_sha_exports=False, added_permute=False):
    results = []
    for reader in readers:
        run = subprocess.run([reader, mode], input=data, capture_output=True, timeout=15)
        if run.returncode < 0 or (valid and run.returncode != 0):
            raise SystemExit(f"{reader} {case} {mode} exited {run.returncode}: {run.stderr[:200]!r}")
        results.append((run.stdout, run.stderr, run.returncode))
    if added_sha_exports or added_permute:
        # Only the expected metadata and alias labels may differ. All
        # instructions, local labels, diagnostics and statuses still match.
        old, new = results[0][0], results[1][0]
        entries=("shafeed", "sharound", "shaschedule") if added_sha_exports else ()
        if added_permute:
            entries+=("shapermute",)
        for entry in entries:
            symbol = f"ailig_module_{entry}".encode()
            block = b".globl " + symbol + b"\n.type " + symbol + b",@function\n" + symbol + b":\n"
            size = b".size " + symbol + b",.-" + symbol + b"\n"
            if old.count(block) or old.count(size) or new.count(block) != 1 or new.count(size) != 1:
                raise SystemExit(f"{case} {mode} unexpected export metadata for {entry}")
            new = new.replace(block, b"", 1).replace(size, b"", 1)
        results[1] = (new, *results[1][1:])
    for name, left, right in zip(("stdout", "stderr", "status"), *results):
        if left != right:
            raise SystemExit(f"{case} {mode} differs in {name}")
    return results[0][0]


def compare_cir_mutations(readers):
    """Deterministic byte and schema mutations against the previous reader."""
    rng = random.Random(559)
    sources = ("bootstrap/storage/cell8_write.ailig",
               "ailig/examples/m9_record_copy.ailig",
               "ailig/examples/m4_stack_u64.ailig", "bootstrap/lexeme.ailig")
    count = 0
    for name in sources:
        raw = subprocess.check_output([readers[0], "--cir", ROOT / name])
        for i in range(160):
            at = rng.randrange(len(raw))
            cases = (raw[:at], raw[:at]+raw[at+1:],
                     raw[:at]+bytes([rng.randrange(0,256)])+raw[at+1:],
                     raw[:at]+b"[]"+raw[at:])
            case = cases[i % 4]
            if i % 10 == 0:
                obj = json.loads(raw)
                key = rng.choice(list(obj))
                obj[key] = rng.choice([None, [], {}, False, 0, "x"])
                case = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()+b"\n"
            compare(readers, "--check-cir", case, f"{name} mutation {i}", False)
            count += 1
    print(f"{count} deterministic malformed CIR differential cases passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--added-sha-exports", action="store_true",
                        help="allow exactly three new SHA-256 export aliases in module assembly")
    parser.add_argument("--added-permute", action="store_true",
                        help="allow only the new shapermute export alias in module assembly")
    parser.add_argument("--legacy-storage", action="store_true",
                        help="exclude the four new narrow helpers for a pre-narrow reader")
    parser.add_argument("--cir-mutations", action="store_true",
                        help="also compare 640 deterministic CIR mutations")
    args = parser.parse_args()
    readers = (args.reference.resolve(strict=True), args.candidate.resolve(strict=True))
    if readers[0].samefile(readers[1]):
        parser.error("supply two distinct reader files")
    fixtures = [ROOT / "tools/bootstrap/fixtures/aggregate_serialization.ailig",
                ROOT / "ailig/examples/m9_record_copy.ailig",
                ROOT / "ailig/examples/m4_stack_u64.ailig",
                *sorted((ROOT / "bootstrap/storage").glob("*.ailig"))]
    if args.legacy_storage:
        fixtures = [p for p in fixtures if p.stem not in
                    {"cell8_read", "cell8_write", "cell32_read", "cell32_write"}]
    components = ("lexeme", "declaration", "module", "value", "graph", "flow")
    sources = fixtures + [ROOT / f"bootstrap/{name}.ailig" for name in components]
    for path in sources:
        data = path.read_bytes()
        compare(readers, "--validate", data, path)
        cir = compare(readers, "--cir", data, path)
        added = args.added_sha_exports and path.name == "module.ailig"
        permute = args.added_permute and path.name == "module.ailig"
        compare(readers, "--asm", data, path, added_sha_exports=added, added_permute=permute)
        compare(readers, "--check-cir", cir, path)
        compare(readers, "--asm-cir", cir, path, added_sha_exports=added, added_permute=permute)
    count = len(sources) * 5
    print(count, "valid comparisons passed")
    for path in fixtures:
        data = path.read_bytes()
        for i in range(0, len(data), max(1, len(data) // 40)):
            compare(readers, "--validate", data[:i], f"{path} truncated at {i}", False)
            compare(readers, "--cir", data[:i] + b"@" + data[i+1:], f"{path} byte {i}", False)
            count += 2
    print(count, "total comparisons passed")
    if args.cir_mutations:
        if args.legacy_storage:
            parser.error("--cir-mutations requires narrow cell support")
        compare_cir_mutations(readers)


if __name__ == "__main__":
    main()
