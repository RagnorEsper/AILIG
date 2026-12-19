"""Read one assignment per line and emit one JSON result per instruction."""
import json
from pathlib import Path
import sys
import tempfile

from tools.interpreter.replay import DATA, MASK, STATUS, compile_both, execute_both, require


def interpret(lines):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        artifact = compile_both(path, (DATA/"assign.ailig").read_text())
        state = 0
        for number, line in enumerate(lines, 1):
            raw = line.rstrip("\r\n").encode("utf8")
            args = [len(raw), state, int.from_bytes(raw[:8], "little")]
            outcome = execute_both(path, artifact, args)
            require(outcome["status"] == "succeeded", "unexpected runtime failure")
            word = outcome["receipt"]["result"]["value"]
            state = word & MASK
            values = {name: (state >> (12*i)) & 4095 for i,name in enumerate("abcd")
                      if state & (1 << (48+i))}
            yield dict(line=number, status=STATUS[word >> 56], variables=values)


if __name__ == "__main__":
    for result in interpret(sys.stdin):
        print(json.dumps(result), flush=True)
