"""Run up to eight bytes of hexadecimal bytecode."""
import argparse
import json
from pathlib import Path
import tempfile

from tools.stackvm.replay import DATA, STATUS, compile_both, execute


def run(program):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        artifact = compile_both(path, (DATA/"machine.ailig").read_text())
        word, _ = execute(path, artifact, program)
    raw = (word & ((1 << 56)-1)).to_bytes(7,"big").lstrip(b"\x00")
    if not raw.startswith(b"\x01"):
        raise ValueError("invalid stack marker")
    return dict(status=STATUS[word >> 60], pc=(word >> 56) & 15, stack=list(raw[1:]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hex", type=bytes.fromhex)
    args = parser.parse_args()
    if len(args.hex) > 8:
        parser.error("program exceeds eight bytes")
    print(json.dumps(run(args.hex)))
