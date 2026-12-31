"""Identify an exact instruction for maintenance, never guess from examples."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ailig.canonical import canonical_hash
from tools.fused.oracle import MAX, expected
from tools.fused.source import NAMES, unit
from tools.novel.evaluate import require

PROBE = (15488302656015126410, 6236619255375886232, 9805021043328757005)
ZERO = (0, 0, 0)
PAIRS = ((36, 69), (37, 68), (38, 67), (39, 66),
         (46, 79), (47, 78), (48, 77), (49, 76))
REPORT = Path(__file__).resolve().parents[2]/"docs/clarify/report.json"


def decide(examples, group=None):
    if group is not None:
        require(type(group) is int and 0 <= group < 10, "invalid module")
    choices = [i for i in range(100) if group is None or i//10 == group]
    for row in examples:
        require(isinstance(row, (list, tuple)) and len(row) == 4 and
                all(type(v) is int and 0 <= v <= MAX for v in row), "invalid example")
        x, y, z, answer = row
        choices = [i for i in choices if expected(i, x, y, z) == answer]
    if not choices:
        return "conflict", None
    if len(choices) == 1:
        return "identified", choices[0]
    if len({expected(i, *PROBE) for i in choices}) > 1:
        return "ask_output", PROBE
    return "ask_module", sorted({NAMES[i//10] for i in choices})


def trial():
    counts = Counter()
    records = []
    cases = []
    aliases = {a: b for pair in PAIRS for a, b in (pair, pair[::-1])}
    for code in range(100):
        zero = (*ZERO, expected(code, *ZERO))
        probe = (*PROBE, expected(code, *PROBE))
        cases.extend([([code, *row[:3]], row[3]) for row in (zero, probe)])
        def check(rows, group, target):
            result = decide(rows, group)
            require(result == target, f"incorrect decision for {code}")
            counts[result[0]] += 1
            records.append([rows, group, result])

        check([zero], None, ("ask_output", PROBE))
        if code in aliases:
            other = aliases[code]
            if code < other:
                check([zero, probe], None, ("ask_module", sorted(
                    [NAMES[code//10], NAMES[other//10]])))
            check([zero, probe], code//10, ("identified", code))
        else:
            check([zero, probe], None, ("identified", code))
        check([probe, (*ZERO, MAX-zero[3])], code//10, ("conflict", None))

    # All operators in these pairs are bitwise. Eight rows exhaust one bit.
    for left, right in PAIRS:
        for code in (left, right):
            require(all(i in (3, 4, 6, 7, 8, 9) for i in divmod(code, 10)), "not bitwise")
        for xyz in product((0, MAX), repeat=3):
            value = expected(left, *xyz)
            require(value == expected(right, *xyz), "alias mismatch")
            for code in (left, right):
                cases.append(([code, *xyz], value))
    return dict(decisions=dict(counts), records_sha256=canonical_hash(records),
                pairs=list(map(list, PAIRS))), cases


if __name__ == "__main__":
    from tools.fused.replay import integrated
    report, tests = trial()
    with TemporaryDirectory() as tmp:
        report["runtime"] = integrated(Path(tmp), {name: unit(i, 10)
                                      for i, name in enumerate(NAMES)}, tests)
    print(json.dumps(report, indent=2))
    require(json.loads(REPORT.read_text()) == report, "report drift")
