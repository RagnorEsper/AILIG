"""Build the static reader and stream its indexed token lines to the parser."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from tools.bootstrap.lower import lower


def link(directory, output):
    subprocess.run(["cc", "-DAILIG_NATIVE_TEMP", "-DAILIG_STANDALONE", "-ffreestanding",
                    "-fno-stack-protector", "-nostdlib", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-static",
                    "-Wl,-z,noexecstack", "-Wl,--build-id=none",
                    Path(__file__).with_name("linux_host.S"),
                    Path(__file__).with_name("scopes.c"), directory / "bootstrap.o", "-o", output], check=True)


def lines(data):
    magic, size, count = struct.unpack_from("<8sII", data)
    if magic != b"AILTOK01" or not 0 < count <= size <= 1048576 or len(data) != 16+size+16*count:
        raise ValueError("invalid token header")
    payload = memoryview(data)[16:16+size]
    previous = end = 0
    row = []
    for line, event, offset, length in struct.iter_unpack("<IIII", memoryview(data)[16+size:]):
        if (not line or line < previous or offset < end or not length or offset+length > size
                or event not in (1, 2, 3, 4, 6, 7)):
            raise ValueError("invalid token record")
        if previous and line != previous:
            yield row
            row = []
        previous, end = line, offset+length
        row.append((event, bytes(payload[offset:end])))
    yield row


def read(reader, path):
    result = subprocess.run([reader, path.resolve()], stdout=subprocess.PIPE)
    if result.returncode == 1:
        return None
    result.check_returncode()
    return result.stdout


def validate(reader, module, path):
    data = read(reader, path)
    return parse(module, data) if data else "invalid"


def parse(module, data, accepted=None):
    layout = module.graph.make_layout()
    if hasattr(layout, "decode"):
        name = layout.decode(data)
        if name is None:
            return "invalid"
        return module.validate_layout(name, layout, accepted=accepted)

    # Trace collection keeps the independent Python decoder.
    rows = lines(data)
    if next(rows, None) != [(7, b"ailig 0.3")]:
        return "invalid"
    name = next(rows, None)
    if next(rows, None) != [(1, b"profile"), (1, b"pure")]:
        return "invalid"
    return module.validate_tokens(name, rows, accepted=accepted)


def compile_file(reader, module, path):
    data = read(reader, path)
    result = []
    if not data or parse(module, data, lambda name, bodies: result.append(lower(name, bodies))) != "ok":
        raise ValueError(f"bootstrap rejected {path}")
    size, = struct.unpack_from("<I", data, 8)
    return data[16:16+size], result[0]


if __name__ == "__main__":
    from tools.bootstrap.native import build
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        build(Path(tmp))
        link(Path(tmp), args.output)
