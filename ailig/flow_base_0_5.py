"""Bounded u64 collection and byte arena for the experimental flow dialect."""
from ailig.canonical import ValidationError

PROFILES = ("pure", "hosted", "systems", "freestanding")
MASK = (1 << 64) - 1
# Operand maximum, or None for nullary operations. All offsets are byte offsets.
COMMON = {"const": MASK, "add": MASK, "sub": MASK, "mul": MASK, "min": MASK,
          "max": MASK, "push": None, "pop": None, "length": None,
          "get": 255, "sum": None, "clear": None}
MEMORY = {"alloc": 4096, "free": None, "store_le": 4088, "load_le": 4088,
          "store_be": 4088, "load_be": 4088, "byte": 4095, "fill": 255}


def signatures(profile):
    if profile not in PROFILES:
        raise ValueError("unknown flow profile")
    return dict(COMMON) if profile == "pure" else {**COMMON, **MEMORY}


def check(profile, name, arg):
    table = signatures(profile)
    if type(name) is not str or name not in table:
        raise ValueError("base operation unavailable in profile")
    limit = table[name]
    if limit is None:
        if arg is not None:
            raise ValueError("unexpected base operand")
    elif type(arg) is not int or not (1 if name == "alloc" else 0) <= arg <= limit:
        raise ValueError("base operand out of range")


class State:
    def __init__(self, profile):
        signatures(profile)
        self.profile = profile
        self.items = []
        self.memory = None

    def apply(self, name, arg, value):
        check(self.profile, name, arg)
        if type(value) is not int or not 0 <= value <= MASK:
            raise ValidationError("base", "invalid_u64")
        if name == "const":
            return arg
        if name in ("add","sub","mul","min","max"):
            result = {"add":value+arg,"sub":value-arg,"mul":value*arg,
                      "min":min(value,arg),"max":max(value,arg)}[name]
            if not 0 <= result <= MASK:
                raise ValidationError("base", "overflow")
            return result
        if name == "push":
            if len(self.items) >= 256:
                raise ValidationError("base", "capacity")
            self.items.append(value)
        elif name == "pop":
            if not self.items:
                raise ValidationError("base", "empty")
            return self.items.pop()
        elif name == "clear":
            self.items.clear()
        elif name == "get":
            if arg >= len(self.items):
                raise ValidationError("base", "bounds")
            return self.items[arg]
        elif name == "sum":
            total = sum(self.items)
            if total > MASK:
                raise ValidationError("base", "overflow")
            return total
        elif name == "length":
            return len(self.items)
        elif name == "alloc":
            if self.memory is not None:
                raise ValidationError("base", "already_allocated")
            self.memory = bytearray(arg)
        elif self.memory is None:
            raise ValidationError("base", "unallocated")
        elif name == "free":
            self.memory = None
        elif name == "fill":
            self.memory[:] = bytes([arg])*len(self.memory)
        elif arg + (1 if name == "byte" else 8) > len(self.memory):
            raise ValidationError("base", "bounds")
        elif name == "byte":
            return self.memory[arg]
        else:
            order = "little" if name.endswith("_le") else "big"
            if name.startswith("load_"):
                return int.from_bytes(self.memory[arg:arg+8],order)
            self.memory[arg:arg+8] = value.to_bytes(8,order)
        return value
