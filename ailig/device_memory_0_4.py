"""Deterministic simulation of volatile RAM and memory-mapped registers."""
import json
from ailig.validator import canonical_hash, canonical_bytes


def _fields(obj, fields):
    if type(obj) is not dict or set(obj) != set(fields):
        raise ValueError("unexpected device fields")


def _uint(value, bits):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise ValueError("unsigned integer outside width")
    return value


def execute(program):
    _fields(program, ("schema", "profile", "effects", "registers", "operations"))
    if (program["schema"] != "ailig.device-trace/0.1"
            or program["profile"] not in ("systems", "freestanding")
            or program["effects"] != ["memory", "memory.unsafe"]):
        raise ValueError("device profile or effects unavailable")
    registers, ops = program["registers"], program["operations"]
    if (type(registers) is not list or not 1 <= len(registers) <= 64
            or type(ops) is not list or not 1 <= len(ops) <= 1024):
        raise ValueError("device budget exceeded")
    state, descriptors, trace = {}, {}, []
    end = 0
    for reg in registers:
        _fields(reg, ("offset", "width", "kind", "access", "initial"))
        offset = _uint(reg["offset"], 32)
        width = _uint(reg["width"], 8)
        if width not in (8, 16, 32, 64) or offset < end or offset % (width // 8):
            raise ValueError("invalid layout")
        end = offset + width // 8
        if (reg["kind"] not in ("ram", "mmio") or reg["access"] not in ("ro", "wo", "rw", "read-clear")
                or (reg["access"] == "read-clear" and reg["kind"] != "mmio")):
            raise ValueError("invalid region policy")
        state[offset] = _uint(reg["initial"], width)
        descriptors[offset] = reg
    for op in ops:
        if type(op) is not dict or op.get("op") not in ("volatile.read", "volatile.write", "mmio.read", "mmio.write"):
            raise ValueError("unknown device operation")
        kind, action = op["op"].split(".")
        write = action == "write"
        _fields(op, ["op", "offset", "width", "authority"] + (["value"] if write else []))
        offset = _uint(op["offset"], 32)
        reg = descriptors.get(offset)
        if (not reg or reg["kind"] != ("mmio" if kind == "mmio" else "ram")
                or reg["width"] != _uint(op["width"], 8)
                or op["authority"] != "memory.volatile-" + action
                or (write and reg["access"] not in ("wo", "rw"))
                or (not write and reg["access"] == "wo")):
            raise ValueError("invalid device access")
        value = _uint(op["value"], reg["width"]) if write else state[offset]
        if write or reg["access"] == "read-clear":
            state[offset] = value if write else 0
        trace.append({"op": op["op"], "offset": offset, "width": reg["width"], "value": value})
    receipt = {"schema": "ailig.device-receipt/0.1", "program_sha256": canonical_hash(program),
               "trace": trace, "final": list(state.values())}
    return {**receipt, "receipt_sha256": canonical_hash(receipt)}


def run_file(path):
    from ailig.shared_memory_0_4 import explore_shared
    with open(path, "rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("file too large")
    program = json.loads(raw)
    if canonical_bytes(program) != raw or type(program) is not dict:
        raise ValueError("expected canonical JSON")
    if program.get("schema") == "ailig.mmu-trace/0.1":
        from ailig.mmu_memory_0_4 import execute as mmu
        return mmu(program)
    if program.get("schema") == "ailig.dma-queues/0.1":
        from ailig.dma_memory_0_4 import execute_queues
        return execute_queues(program)
    if program.get("schema") == "ailig.dma-irq-trace/0.1":
        from ailig.dma_memory_0_4 import execute_irq
        return execute_irq(program)
    if program.get("schema") == "ailig.dma-trace/0.1":
        from ailig.dma_memory_0_4 import execute as dma
        return dma(program)
    return explore_shared(program) if program.get("schema") == "ailig.shared-tasks/0.1" else execute(program)


if __name__ == "__main__":
    import sys
    try:
        if len(sys.argv) != 2:
            raise ValueError("expected one program file")
        print(canonical_bytes(run_file(sys.argv[1])).decode())
    except (ValueError, OSError, RecursionError) as error:
        sys.exit(str(error))
