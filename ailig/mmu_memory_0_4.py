"""Deterministic virtual page and privilege model over private sparse bytes."""
from ailig.device_memory_0_4 import _fields, _uint
from ailig.validator import canonical_hash


def _descriptor(step, frame):
    user, rights = step["user"], step["rights"]
    if type(user) is not bool or rights not in ("r", "rw", "rx"):
        raise ValueError("invalid page permissions")
    return frame, user, rights


def execute(program):
    _fields(program, ("schema", "profile", "effects", "operations"))
    ops = program["operations"]
    if (program["schema"] != "ailig.mmu-trace/0.1" or program["profile"] != "freestanding"
            or program["effects"] != ["memory", "memory.unsafe", "synchronization"]
            or type(ops) is not list or not 1 <= len(ops) <= 4096):
        raise ValueError("invalid MMU contract")
    pages, tlb, dirty, memory, trace = {}, {}, set(), {}, []
    user = suspended = False
    faults = 0
    for step in ops:
        if type(step) is not dict:
            raise ValueError("invalid MMU operation")
        op, event = step.get("op"), step.copy()
        if op in ("map", "protect", "unmap", "invalidate") and not user:
            vpn = _uint(step.get("page"), 8)
            if op == "invalidate":
                _fields(step, ("op", "page"))
                if vpn not in dirty:
                    raise ValueError("no pending change")
                dirty.remove(vpn)
                tlb.pop(vpn, None)
            else:
                if vpn in dirty:
                    raise ValueError("pending invalidation")
                dirty.add(vpn)
                if op == "map":
                    _fields(step, ("op", "page", "frame", "user", "rights"))
                    frame = _uint(step["frame"], 4)
                    if vpn in pages or any(d[0] == frame for d in pages.values()):
                        raise ValueError("page or frame already mapped")
                    pages[vpn] = _descriptor(step, frame)
                elif vpn not in pages:
                    raise ValueError("unknown page")
                elif op == "protect":
                    _fields(step, ("op", "page", "user", "rights"))
                    pages[vpn] = _descriptor(step, pages[vpn][0])
                else:
                    _fields(step, ("op", "page"))
                    del pages[vpn]
        elif op == "enter" and not user and not suspended and not dirty:
            _fields(step, ("op",))
            user = True
        elif op == "leave" and user:
            _fields(step, ("op",))
            user = False
        elif op == "resume" and suspended and not dirty:
            _fields(step, ("op", "token"))
            if _uint(step["token"], 32) != faults:
                raise ValueError("stale trap token")
            user, suspended = True, False
        elif op in ("read", "write", "fetch") and not dirty:
            if op == "write":
                _fields(step, ("op", "address", "value"))
                value = _uint(step["value"], 8)
            else:
                _fields(step, ("op", "address"))
            vpn, offset = divmod(_uint(step["address"], 20), 4096)
            event["hit"] = vpn in tlb
            entry = tlb.get(vpn, pages.get(vpn))
            reason = None
            if entry is None:
                reason = "unmapped"
            elif user and not entry[1]:
                reason = "privilege"
            elif op == "write" and entry[2] != "rw":
                reason = "read-only"
            elif op == "fetch" and entry[2] != "rx":
                reason = "no-execute"
            if reason:
                if not user:
                    raise ValueError("supervisor fault")
                faults += 1
                event.update(fault=reason, token=faults)
                user, suspended = False, True
            else:
                tlb[vpn] = entry
                index = entry[0] * 4096 + offset
                if op == "write":
                    if value:
                        memory[index] = value
                    else:
                        memory.pop(index, None)
                event["value"] = memory.get(index, 0)
        else:
            raise ValueError("invalid MMU transition")
        trace.append(dict(event, mode="user" if user else "supervisor"))
    if user or suspended or dirty:
        raise ValueError("unfinished MMU trace")
    result = dict(schema="ailig.mmu-receipt/0.1", program_sha256=canonical_hash(program),
                  trace=trace, faults=faults,
                  memory_sha256=canonical_hash([[i, memory[i]] for i in sorted(memory)]))
    return dict(result, receipt_sha256=canonical_hash(result))
