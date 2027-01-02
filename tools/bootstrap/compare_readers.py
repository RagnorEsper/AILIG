"""Compare two trusted Linux readers on the current bootstrap corpus."""
import argparse
import copy
import hashlib
import json
import random
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def component_sources():
    # Includes generated plan partitions as well as the original six modules.
    paths = sorted((ROOT / "bootstrap").glob("*.ailig"))
    if not paths:
        raise FileNotFoundError("no bootstrap sources found")
    return paths


def compare(readers, mode, data, case, valid=True, added_sha_exports=False, added_permute=False, reject=False):
    results = []
    for reader in readers:
        # Large bootstrap modules can exceed 15 s under concurrent clean rebuilds.
        # Still fail on timeout; keep the tighter limit for small negative cases.
        run = subprocess.run([reader, mode], input=data, capture_output=True,
                             timeout=1800 if len(data)>65536 else 15)
        if run.returncode < 0 or (valid and run.returncode != 0) or (reject and run.returncode != 1):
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



def semantic_mutations(readers):
    """Re-sign invalid CIR so semantic checks cannot be masked by stale hashes."""
    def encode(value):
        return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()

    def seal(value, name):
        unsigned = {k: v for k, v in value.items() if k != name}
        value[name] = hashlib.sha256(encode(unsigned)).hexdigest()

    count = 0
    for fixture, cases in (
        ("aggregate_serialization", [
            (("bodies", 0, "blocks", 0, "operations", 0, "inputs", 0, "literal"), -1),
            (("bodies", 0, "blocks", 0, "operations", 0, "inputs", 0, "literal"), True),
            (("bodies", 0, "blocks", 0, "operations", 0, "op"), "const.bool"),
            (("bodies", 0, "blocks", 0, "operations", 0, "outputs"), []),
            (("bodies", 0, "blocks", 0, "operations", 0, "effects"), ["memory"]),
            (("bodies", 0, "blocks", 0, "operations", 0, "inputs", 0, "name"), "value"),
            (("bodies", 0, "blocks", 0, "terminator", "value", "source"), "missing:value"),
            (("bodies", 0, "entry_block"), "missing"),
            (("bodies", 1, "blocks", 0, "operations", 0, "op"), "u64.add.wrappingx"),
            (("bodies", 1, "blocks", 0, "operations", 0, "op"), "u64..wrapping"),
            (("bodies", 1, "blocks", 0, "operations", 0, "op"), "u64.add.wrapping.extra"),
            (("bodies", 1, "blocks", 0, "operations", 0, "inputs", 0, "name"), "right"),
            (("bodies", 1, "blocks", 0, "operations", 0, "inputs"), []),
            # Predeclared native local names must never resolve before their
            # semantic effect is accepted and their type is published.
            (("bodies", 1, "blocks", 0, "operations", 0, "inputs", 0, "source"), "sum:value"),
            (("bodies", 1, "blocks", 0, "operations", 0, "inputs", 0, "source"), "param:value"),
            (("bodies", 1, "blocks", 0, "operations", 1, "id"), "sum"),
            (("bodies", 1, "blocks", 1, "operations", 1, "id"), "more"),
            (("bodies", 1, "blocks", 1, "operations", 0, "id"), "param"),
            (("bodies", 1, "blocks", 0, "operations", 0, "outputs", 0, "name"), "literal"),
            (("bodies", 1, "blocks", 0, "terminator", "target"), "missing"),
            (("bodies", 1, "blocks", 0, "terminator", "arguments"), []),
            (("bodies", 1, "blocks", 1, "operations", 0, "callee"), "main"),
            (("bodies", 1, "blocks", 1, "operations", 0, "callee"), "missing"),
            (("bodies", 1, "schema"), "wrong"),
            (("entrypoints",), []),
            (("interface", "profile"), "systems"),
            (("interface", "schema"), "wrong"),
            (("interface", "functions", 0, "type_sha256"), "0"*64),
            (("interface", "functions", 1, "export"), False),
            (("schema",), "wrong"),
        ]),
        ("validation_branches", [
            (("bodies", 0, "blocks", 0, "terminator", "false_target"), "yes"),
            (("bodies", 0, "blocks", 0, "terminator", "true_target"), "missing"),
            (("bodies", 0, "blocks", 0, "terminator", "true_arguments"), []),
            (("bodies", 0, "blocks", 0, "terminator", "false_arguments"), []),
            (("bodies", 0, "blocks", 0, "terminator", "condition", "source"), "param:a"),
            (("bodies", 0, "blocks", 0, "terminator", "kind"), "unknown"),
            (("bodies", 0, "blocks", 1, "terminator", "value", "source"), "param:missing"),
        ]),
    ):
        raw = subprocess.check_output([readers[0], "--cir", ROOT / "tools/bootstrap/fixtures" / (fixture+".ailig")])
        compare(readers, "--check-cir", raw, fixture+" positive control")
        source = json.loads(raw)
        for path, value in cases:
            obj = copy.deepcopy(source)
            parent = obj
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = value
            if path[0] == "interface":
                seal(obj["interface"], "module_sha256")
                for body in obj["bodies"]:
                    body["interface"] = copy.deepcopy(obj["interface"])
            for body in obj["bodies"]:
                seal(body, "body_sha256")
            seal(obj, "linked_sha256")
            compare(readers, "--check-cir", encode(obj), f"{fixture} {path}", False, reject=True)
            count += 1
    print(f"{count} re-signed semantic CIR rejections passed")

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
    parser.add_argument("--legacy-add", action="store_true",
                        help="exclude cell_add for a reader before mixed memory arithmetic")
    parser.add_argument("--legacy-copy", action="store_true",
                        help="exclude cell_copy for a reader before borrowed paths")
    parser.add_argument("--legacy-bytes", action="store_true", help="exclude word helpers before fixed byte arrays")
    parser.add_argument("--legacy-return", action="store_true", help="exclude cell_mark before reference returns")
    parser.add_argument("--legacy-call", action="store_true", help="exclude cell_start before borrowed calls")
    parser.add_argument("--legacy-replace", action="store_true",
                        help="exclude cell_replace for a reader before borrowed DAGs")
    parser.add_argument("--cir-mutations", action="store_true",
                        help="also compare 640 deterministic CIR mutations and re-signed semantic rejections")
    args = parser.parse_args()
    readers = (args.reference.resolve(strict=True), args.candidate.resolve(strict=True))
    if readers[0].samefile(readers[1]):
        parser.error("supply two distinct reader files")
    fixtures = [ROOT / "tools/bootstrap/fixtures/aggregate_serialization.ailig",
                ROOT / "tools/bootstrap/fixtures/record_padding.ailig",
                ROOT / "ailig/examples/m9_record_copy.ailig",
                ROOT / "ailig/examples/m4_stack_u64.ailig",
                *sorted((ROOT / "bootstrap/storage").glob("*.ailig"))]
    if args.legacy_storage:
        fixtures = [p for p in fixtures if p.stem not in
                    {"cell8_read", "cell8_write", "cell32_read", "cell32_write"}]
    if args.legacy_add or args.legacy_storage:
        fixtures = [p for p in fixtures if p.stem not in {"cell_add", "cell_copy", "cell_replace", "cell_start", "cell_mark"}]
    if args.legacy_copy:
        fixtures = [p for p in fixtures if p.stem not in {"cell_copy", "cell_replace", "cell_start", "cell_mark"}]
    if args.legacy_replace:
        fixtures = [p for p in fixtures if p.stem not in {"cell_replace", "cell_start", "cell_mark"}]
    if args.legacy_call:
        fixtures = [p for p in fixtures if p.stem not in {"cell_start", "cell_mark"}]
    if args.legacy_return:
        fixtures = [p for p in fixtures if p.stem != "cell_mark"]
    if args.legacy_bytes or args.legacy_storage or args.legacy_add or args.legacy_copy or args.legacy_replace or args.legacy_call or args.legacy_return:
        fixtures = [p for p in fixtures if p.stem not in {"word_read", "word_read8", "span_read", "span_write"}]
    sources = fixtures + component_sources()
    for path in sources:
        print(f"Checking {path.name}", flush=True)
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
    # Freestanding reconstruction normalizes CRLF and a missing final LF,
    # but never an embedded NUL. Check all public source modes.
    normalized = [ROOT / "tools/bootstrap/fixtures/record_padding.ailig",
                  ROOT / "ailig/examples/m4_stack_u64.ailig"]
    if not args.legacy_storage:
        normalized.append(ROOT / "bootstrap/storage/cell8_write.ailig")
    for path in normalized:
        raw = path.read_bytes()
        for data in (raw.replace(b"\n", b"\r\n"), raw.rstrip(b"\n")):
            for mode in ("--validate", "--cir", "--asm"):
                compare(readers, mode, data, f"{path} normalized")
                count += 1
        for mode in ("--validate", "--cir", "--asm"):
            compare(readers, mode, raw[:10]+b"\x00"+raw[10:], f"{path} NUL", False, reject=True)
            count += 1
    print(count, "total comparisons passed")
    if args.cir_mutations:
        if args.legacy_storage:
            parser.error("--cir-mutations requires narrow cell support")
        compare_cir_mutations(readers)
        semantic_mutations(readers)


if __name__ == "__main__":
    main()
