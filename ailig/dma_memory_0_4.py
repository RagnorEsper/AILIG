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


def execute_irq(program):
    _fields(program, ("schema", "vector", "latency", "dma", "timeline"))
    vector = _uint(program["vector"], 8)
    latency = _uint(program["latency"], 16)
    actions = program["timeline"]
    if (program["schema"] != "ailig.dma-irq-trace/0.1" or vector < 32 or not latency
            or type(actions) is not list or len(actions) > 8192):
        raise ValueError("invalid IRQ contract")
    dma = execute(program["dma"])
    index = tick = ready = delivered = 0
    masked, irq, trace = False, "idle", []
    for action in actions:
        if type(action) is not dict:
            raise ValueError("expected IRQ operation")
        op = action.get("op")
        if op in ("deliver", "ack", "return"):
            _fields(action, ("op", "epoch", "vector"))
            if _uint(action["vector"], 8) != vector or _uint(action["epoch"], 32) != delivered:
                raise ValueError("wrong interrupt identity")
        else:
            _fields(action, ("op", "ticks") if op == "wait" else ("op",))
        event = action.copy()
        if op == "advance" and irq == "idle" and index < len(dma["trace"]):
            event["step"] = index
            if dma["trace"][index]["op"] == "complete.release":
                irq, ready = "scheduled", tick + latency
            index += 1
        elif op == "wait":
            ticks = _uint(action["ticks"], 32)
            if not ticks:
                raise ValueError("empty wait")
            tick += ticks
            if irq == "scheduled" and tick >= ready:
                irq = "pending"
        elif op == "mask" and not masked:
            masked = True
        elif op == "unmask" and masked:
            masked = False
        elif op == "deliver" and irq == "pending" and not masked:
            irq = "active"
        elif op == "ack" and irq == "active":
            irq = "acknowledged"
        elif op == "return" and irq == "acknowledged":
            irq, delivered = "idle", delivered + 1
        else:
            raise ValueError("invalid IRQ transition")
        trace.append(dict(event, tick=tick, masked=masked, irq=irq))
    if index != len(dma["trace"]) or irq != "idle" or masked or delivered != dma["cycles"]:
        raise ValueError("unfinished IRQ timeline")
    result = {"schema": "ailig.dma-irq-receipt/0.1", "program_sha256": canonical_hash(program),
              "dma_receipt_sha256": dma["receipt_sha256"], "trace": trace,
              "delivered": delivered, "final": dma["final"]}
    return dict(result, receipt_sha256=canonical_hash(result))


def execute_queues(program):
    _fields(program, ("schema", "queues", "timeline"))
    queues, timeline = program["queues"], program["timeline"]
    if (program["schema"] != "ailig.dma-queues/0.1" or type(queues) is not list
            or not 1 <= len(queues) <= 8 or type(timeline) is not list or len(timeline) > 8192):
        raise ValueError("invalid DMA queues")
    plans, priorities = {}, {}
    for q in queues:
        _fields(q, ("vector", "priority", "latency", "dma"))
        v = _uint(q["vector"], 8)
        if v in plans:
            raise ValueError("duplicate vector")
        priorities[v] = _uint(q["priority"], 8)
        plans[v] = dict(schema="ailig.dma-irq-trace/0.1", vector=v, latency=q["latency"],
                        dma=q["dma"], timeline=[])

    budget = 16384
    for a in timeline:
        if type(a) is not dict:
            raise ValueError("invalid queue action")
        op = a.get("op")
        budget -= len(plans) if op == "wait" else 1
        if budget < 0:
            raise ValueError("queue budget")
        if op == "wait":
            _fields(a, ("op", "ticks"))
            for plan in plans.values():
                plan["timeline"].append(a)
        else:
            v = _uint(a.get("vector"), 8)
            if v not in plans:
                raise ValueError("unknown vector")
            if op in ("advance", "mask", "unmask"):
                _fields(a, ("op", "vector"))
                a = dict(op=op)
            plans[v]["timeline"].append(a)

    histories, summaries = {}, []
    for v in sorted(plans):
        result = execute_irq(plans[v])
        histories[v] = iter(result["trace"])
        summaries.append(dict(vector=v, delivered=result["delivered"], final=result["final"],
                              receipt_sha256=result["receipt_sha256"]))

    last, active, deliveries = {}, None, []
    for a in timeline:
        op, v = a["op"], a.get("vector")
        if op == "deliver":
            pending = [(priorities[k], k) for k, event in last.items()
                       if event["irq"] == "pending" and not event["masked"]]
            if active is not None or not pending or min(pending)[1] != v:
                raise ValueError("IRQ priority violation")
            active = v
            deliveries.append(dict(vector=v, epoch=a["epoch"], tick=last[v]["tick"]))
        elif op == "return":
            active = None
        for key in histories if op == "wait" else (v,):
            last[key] = next(histories[key])
    receipt = dict(schema="ailig.dma-queues-receipt/0.1", program_sha256=canonical_hash(program),
                   queues=summaries, deliveries=deliveries)
    return dict(receipt, receipt_sha256=canonical_hash(receipt))
