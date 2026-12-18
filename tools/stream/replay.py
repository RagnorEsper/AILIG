"""Compare both AILIG runtimes, including receipts, on every codec step."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from tools.bench import pilot
from tools.novel.evaluate import compile_both, execute_both, require
from tools.stream.controls import check
from tools.stream.oracle import corpus

DATA = pilot.ROOT / "docs/stream"
SEALED = "be9aaa292b0aa431aa1d780a6393d49526d310c0"
FROZEN = "75caf47a4765e467979aed99b777ed689beeb1e4"


def samples():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=pilot.ROOT).strip()
    require(git("rev-parse", FROZEN+"^").decode() == SEALED, "wrong commit order")
    git("merge-base", "--is-ancestor", FROZEN, "HEAD")
    for commit, paths in [(SEALED, ["tools/stream/oracle.py", "docs/stream/commitment.txt"]),
                          (FROZEN, ["docs/stream/encode.ailig", "docs/stream/decode.ailig",
                                    "tools/bench/rle.ailig"])]:
        require(not git("ls-tree", commit, "docs/stream/seed.txt"), "early seed")
        git("diff", "--exit-code", commit, "--", *paths)
    rows = corpus((DATA/"seed.txt").read_text().strip())
    require(canonical_hash(rows) == (DATA/"commitment.txt").read_text().strip(), "corpus drift")
    return [(bytes.fromhex(a), bytes.fromhex(b)) for a,b in rows]


class Kernel:
    def __init__(self, tmp, source):
        self.path = tmp/source.stem
        self.path.mkdir()
        self.artifact = compile_both(self.path, source.read_text())
        self.log = []

    def __call__(self, *args):
        out = execute_both(self.path, self.artifact, args)
        require(out["status"] == "succeeded", "runtime error")
        self.log.append(out["outcome_sha256"])
        return out["receipt"]["result"]["value"]


def compress(kernel, chunks):
    pending = 0
    for chunk in chunks:
        for symbol in chunk:
            require(0 <= symbol < 16, "reserved symbol")
            word = kernel(pending, symbol)
            require(word < 65536, "encoder rejected symbol")
            token, pending = divmod(word, 256)
            if token:
                yield token
    last = kernel(pending, 16)
    require(last < 65536 and last % 256 == 0, "flush failed")
    if last:
        yield last >> 8


def decompress(kernel, chunks, remaining):
    previous = 0
    for chunk in chunks:
        for token in chunk:
            word = kernel(previous, remaining, token)
            if word == 1:
                raise ValueError("invalid packet")
            count = word >> 60
            require(1 <= count <= remaining, "output limit exceeded")
            for i in range(count):
                yield (word >> (4*i)) & 15
            previous = token
            remaining -= count
    if kernel(previous, remaining, 256) != 0:
        raise ValueError("truncated stream")
    require(remaining == 0, "incomplete output")


def chunks(data, size):
    yield b""
    for i in range(0, len(data), size):
        yield data[i:i+size]


def replay(tmp):
    rows = samples()
    enc = Kernel(tmp, DATA/"encode.ailig")
    dec = Kernel(tmp, DATA/"decode.ailig")
    old = Kernel(tmp, pilot.HERE/"rle.ailig")
    for raw, target in rows:
        if len(raw) == 8:
            require(old(int.from_bytes(raw,"little"),0) == int.from_bytes(target,"big"), "pilot mismatch")
        for width in (1, 7):
            encoded = bytes(compress(enc, chunks(raw,width)))
            require(encoded == target, "encoded bytes differ")
            restored = bytes(decompress(dec, chunks(encoded,width),len(raw)))
            require(restored == raw, "round trip failed")
    for token in range(16,256):
        count, symbol = divmod(token,16)
        word = dec(0,count,token)
        require(word == (count << 60) | int(f"{symbol:x}"*count,16), "packet mismatch")
    invalid = [(bytes([i]),1,"invalid packet") for i in range(16)]
    invalid += [(b"",1,"truncated stream"), (b"\x21",3,"truncated stream"),
                (b"\x11\x11",2,"invalid packet"), (b"\xff",14,"invalid packet"),
                (b"\x10",0,"invalid packet"), (b"\x11\x22",2,"invalid packet")]
    check(tmp, rows, invalid)
    for raw, limit, reason in invalid:
        try:
            bytes(decompress(dec, chunks(raw,1),limit))
        except ValueError as exc:
            require(str(exc) == reason, "wrong error")
        else:
            raise ValueError("accepted malformed stream")
    for args in [(1,0),(256,0),(0,17),(0,2**64-1)]:
        require(enc(*args) == 65536, "invalid encoder state")
    for args in [(1,1,16),(256,1,16),(0,1,257)]:
        require(dec(*args) == 1, "invalid decoder state")
    return dict(streams=len(rows), round_trips=2*len(rows), packets=240,
                malformed=len(invalid), invalid_calls=7, pilot=len(old.log),
                kernels={k.path.name: dict(steps=len(k.log), outcomes=canonical_hash(k.log),
                         artifact=k.artifact["artifact_sha256"]) for k in (enc,dec,old)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        report = replay(Path(tmp))
    if args.output:
        args.output.write_bytes(canonical_bytes(report)+b"\n")
    else:
        require(report == json.loads((DATA/"report.json").read_bytes()), "report drift")
    print(report)
