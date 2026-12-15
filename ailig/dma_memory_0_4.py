"""Bounded DMA trace interpreter over private byte arrays."""
from ailig.device_memory_0_4 import _fields, _uint
from ailig.validator import canonical_hash

EFFECTS = ["memory", "memory.unsafe", "synchronization"]


def execute(program):
    _fields(program, ("schema", "profile", "effects", "coherent", "direction", "initial", "operations"))
    initial, ops = program["initial"], program["operations"]
    direction, coherent = program["direction"], program["coherent"]
    if (program["schema"] != "ailig.dma-trace/0.1" or program["profile"] not in ("systems", "freestanding")
            or program["effects"] != EFFECTS or type(coherent) is not bool
            or direction not in ("to-device", "from-device", "bidirectional")):
        raise ValueError("invalid DMA contract")
    if (type(initial) is not list or not 1 <= len(initial) <= 4096
            or type(ops) is not list or not 1 <= len(ops) <= 1024):
        raise ValueError("DMA budget exceeded")
    cpu = bytearray(_uint(v, 8) for v in initial)
    device = cpu if coherent else cpu.copy()
    phase, epoch, trace = "cpu", 0, []
    for step in ops:
        if type(step) is not dict or type(step.get("op")) is not str:
            raise ValueError("invalid DMA step")
        code = step["op"]
        access = code in ("cpu.read", "cpu.write", "device.read", "device.write")
        keys = ["op", "epoch"]
        if access:
            keys.extend(("offset", "width"))
            if code.endswith(".write"):
                keys.append("value")
        _fields(step, keys)
        if _uint(step["epoch"], 32) != epoch:
            raise ValueError("stale DMA epoch")
        event = dict(step)
        if access:
            actor, action = code.split(".")
            if actor != phase or (actor == "device" and (
                    (direction == "to-device" and action == "write") or
                    (direction == "from-device" and action == "read"))):
                raise ValueError("DMA ownership or direction violation")
            offset, width = _uint(step["offset"], 32), _uint(step["width"], 8)
            size = width // 8
            if width not in (8, 16, 32, 64) or offset % size or offset + size > len(cpu):
                raise ValueError("invalid DMA range")
            view = cpu if actor == "cpu" else device
            if action == "write":
                view[offset:offset + size] = _uint(step["value"], width).to_bytes(size, "little")
            else:
                event["value"] = int.from_bytes(view[offset:offset + size], "little")
        elif code == "clean" and not coherent and phase == "cpu":
            device[:] = cpu
            phase = "clean"
        elif code == "submit.release" and phase == ("cpu" if coherent else "clean"):
            phase = "device"
        elif code == "complete.release" and phase == "device":
            phase = "complete"
        elif code == "invalidate" and not coherent and phase == "complete":
            cpu[:] = device
            phase = "ready"
        elif code == "reclaim.acquire" and phase == ("complete" if coherent else "ready"):
            phase = "cpu"
            epoch += 1
        else:
            raise ValueError("invalid DMA transition")
        trace.append({**event, "phase": phase})
    if phase != "cpu" or epoch == 0:
        raise ValueError("DMA cycle unfinished")
    receipt = {"schema": "ailig.dma-receipt/0.1", "program_sha256": canonical_hash(program),
               "trace": trace, "cycles": epoch, "final": list(cpu)}
    return {**receipt, "receipt_sha256": canonical_hash(receipt)}
