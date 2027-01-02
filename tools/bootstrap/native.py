"""Build and run the fixed bootstrap recognizers on Linux x86-64."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tempfile

from ailig.backends.x86_64_scalar_0_1 import _function_lines
from ailig.canonical import canonical_bytes
from tools.bootstrap import scopes, storage
from tools.bootstrap import driver

ROOT = Path(__file__).resolve().parents[2]
COMPONENTS = {
    "lexeme": {"scan": 3}, "declaration": {"signature": 3, "body": 5, "rules": 4},
    "value": {"main": 4, "rules": 4}, "flow": {"main": 4, "rules": 4}, "graph": {"core": 4},
    "graphplans": {"main": 4}, "layoutplans": {"main": 4}, "controlplans": {"main": 4}, "decodeplans": {"main": 4}, "lifecycleplans": {"main": 4},
    "module": {"main": 3, "rules": 4, "normalizebyte": 2, "shafeed": 2, "shapermute": 3, "sharound": 5, "shaschedule": 2},
}


def assembly(name, linked):
    interface = linked["interface"]
    types = {t["type_sha256"]: t["type"] for t in interface["types"]}
    functions = {f["name"]: types[f["type_sha256"]] for f in interface["functions"]}
    u64 = {"kind": "primitive", "name": "u64"}
    for entry, count in COMPONENTS[name].items():
        if (entry == "rules" or (name == "module" and entry != "main")) and entry not in linked["entrypoints"]:
            continue
        sig = functions[entry]
        if (entry not in linked["entrypoints"] or sig["parameters"] != [u64]*count
                or sig["result"] != u64 or sig["effects"]):
            raise ValueError(f"invalid bootstrap ABI for {name}.{entry}")
    for node in types.values():
        if node["kind"] != "function" and node not in (
                u64, {"kind": "primitive", "name": "bool"}, {"kind": "primitive", "name": "u32"}):
            raise ValueError("unsupported bootstrap type")
    symbols = {fn: f".L{name}_{i}" for i, fn in enumerate(functions)}
    lines = [".text"]
    for body in linked["bodies"]:
        fn = body["function"]
        export = None
        if fn in COMPONENTS[name] and fn in linked["entrypoints"]:
            export = f"ailig_{name}_{fn}"
            lines.append(f".globl {export}")
        lines.extend(_function_lines(body, symbols, {}, export_symbol=export,
                                     terminal_traps=True, bootstrap=True))
    return "\n".join(lines) + "\n"


def build(directory, reader=None, *, keep_assembly=False):
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise RuntimeError("bootstrap requires Linux x86-64")
    inputs = {}
    parts = []
    cir = {}
    asm = {}
    for name in COMPONENTS:
        path = ROOT / "bootstrap" / f"{name}.ailig"
        if reader is None:
            from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
            raw = path.read_bytes()
            linked = compile_g_structured_0_3(raw.decode())[2]
            if not set(COMPONENTS[name]).issubset(linked["entrypoints"]):
                raise ValueError(f"missing required bootstrap exports in {name}")
            encoded = canonical_bytes(linked)
            code = assembly(name, linked).encode()
        else:
            raw = path.read_bytes()
            encoded = subprocess.check_output([reader, "--cir"], input=raw)
            code = subprocess.check_output([reader, "--asm-cir"], input=encoded)
        inputs[name] = hashlib.sha256(raw).hexdigest()
        cir[name] = hashlib.sha256(encoded).hexdigest()
        asm[name] = hashlib.sha256(code).hexdigest()
        parts.append(code)
    dispatch = (ROOT / "tools/bootstrap/graph_dispatch.S").read_bytes()
    parts.append(dispatch)
    # The link-only bridge is not an AILIG source component.
    dispatch_hash = hashlib.sha256(dispatch).hexdigest()
    # Independent development seed. Later passes must compile all seventeen memory
    # functions with the previous reader, just like the shell rebuild.
    for name in ("slot_read", "slot_write", "cell_read", "cell_write", "cell8_read", "cell8_write", "cell32_read", "cell32_write", "cell_add", "cell_copy", "cell_replace", "cell_start", "cell_mark", "word_read", "word_read8", "span_read", "span_write"):
        raw = (ROOT / "bootstrap/storage" / f"{name}.ailig").read_bytes()
        if reader is None:
            from ailig import g_memory_0_4
            from ailig.backends.x86_64_scalar_0_1 import _assembly
            encoded = canonical_bytes(g_memory_0_4.compile(raw.decode()))
            code = _assembly(encoded, terminal_traps=True, entry_symbol="ailig_entry",
                             split_function=None, partition=None, provider_raw=None,
                             export_provider=False)[0]
        else:
            encoded = subprocess.check_output([reader, "--cir"], input=raw)
            code = subprocess.check_output([reader, "--asm-cir"], input=encoded)
        inputs[name] = hashlib.sha256(raw).hexdigest()
        cir[name] = hashlib.sha256(encoded).hexdigest()
        asm[name] = hashlib.sha256(code).hexdigest()
        parts.append(code.replace(b"ailig_entry", f"ailig_{name}".encode()))
    code = b"".join(parts)
    if keep_assembly:
        (directory / "bootstrap.s").write_bytes(code)
    lib = directory / "bootstrap.so"
    subprocess.run(["as", "--64", "-o", directory / "bootstrap.o", "-"],
                   input=code, check=True)
    subprocess.run(["ld", "-shared", "--build-id=none", "-z", "noexecstack", "-z", "defs",
                    "-o", lib, directory / "bootstrap.o"], check=True)
    runtime = directory / "scopes.so"
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-fPIC",
                    "-shared", "-Wl,-z,defs,-z,noexecstack,--build-id=none",
                    Path(__file__).with_name("scopes.c"), directory / "bootstrap.o",
                    "-o", runtime], check=True)
    return lib, {"assembly": asm, "graph_dispatch": dispatch_hash, "scopes": hashlib.sha256(runtime.read_bytes()).hexdigest(), "sources": inputs, "cir": cir, "sha256": hashlib.sha256(lib.read_bytes()).hexdigest()}


def recognizer(lib, record=None):
    handle = ctypes.CDLL(str(lib.resolve()))
    def bind(name, entry="main"):
        fn = getattr(handle, f"ailig_{name}_{entry}")
        fn.argtypes = [ctypes.c_uint64] * (4 if (name,entry)==("graph","main") else COMPONENTS[name][entry])
        fn.restype = ctypes.c_uint64
        if record is None:
            return fn

        def observe(*args):
            result = fn(*args)
            record[(name, entry, args)] = result
            return result
        return observe

    scan = driver.Scan(bind("lexeme", "scan"))
    signature = bind("declaration", "signature")
    reader = driver.Signature(lambda state, event, word: signature(event, state, word), scan)
    body = driver.Body(bind("declaration", "body"), bind("value"), reader)
    flow = driver.Flow(bind("flow"), reader)
    graph = driver.Graph(bind("graph"), reader, body, flow)
    module = driver.Module(bind("module"), graph)
    # The trace oracle records individual graph transitions via the Python walk.
    if record is None:
        scopes.attach(module, ctypes.CDLL(str(lib.with_name("scopes.so").resolve())))
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        lib, report = build(Path(tmp))
        module = recognizer(lib)
        reader = Path(tmp) / "reader"
        storage.link(Path(tmp), reader)
        report["results"] = {str(p): storage.validate(reader, module, p) for p in args.files}
        print(json.dumps(report, sort_keys=True))
        return int(any(status != "ok" for status in report["results"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
