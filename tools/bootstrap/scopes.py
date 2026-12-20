"""Native lexical scopes, signature indexes and graph traversal."""
import ctypes as c
from functools import partial
import weakref

from tools.bootstrap.driver import BAD


class Scope:
    def __init__(self, lib):
        self.lib = lib
        self.ptr = lib.scope_new()
        if not self.ptr:
            raise MemoryError
        weakref.finalize(self, lib.scope_free, self.ptr)

    def __setitem__(self, key, value):
        status = self.lib.scope_put(self.ptr, key, len(key), value)
        if status < 0:
            raise MemoryError("bootstrap scope limit or invalid binding")
        if not status:
            raise ValueError("duplicate binding")

    def get(self, key, default=None):
        value = self.lib.scope_get(self.ptr, key, len(key))
        return default if value == BAD else value


class Index:
    """The C table stores indexes into ordered host records."""
    def __init__(self, lib):
        self.ids = Scope(lib)
        self.records = []

    def __setitem__(self, key, value):
        self.ids[key] = len(self.records)
        self.records.append((key, value))

    def get(self, key, default=None):
        pos = self.ids.get(key)
        return default if pos is None else self.records[pos][1]

    def __getitem__(self, key):
        pos = self.ids.get(key)
        if pos is None:
            raise KeyError(key)
        return self.records[pos][1]

    def __len__(self):
        return len(self.records)

    def __iter__(self):
        return (key for key, _ in self.records)


def walk(lib, graph, roots=(b"entry",)):
    ids = Scope(lib)
    for i, node in enumerate(graph):
        ids[node] = i
    offsets = [0]
    edges = []
    for targets in graph.values():
        edges.extend(ids.get(target) for target in targets)
        offsets.append(len(edges))
    starts = [ids.get(root) for root in roots]
    if None in edges or None in starts:
        return "invalid"

    def array(values):
        return (c.c_uint32 * len(values))(*values)

    status = lib.graph_walk(len(graph), array(offsets), len(edges), array(edges),
                            len(starts), array(starts))
    if status == -2:
        raise MemoryError
    return {0: "ok", 3: "cycle", 4: "unreachable"}.get(status, "invalid")


def attach(module, lib):
    ptr, size, key = c.c_void_p, c.c_size_t, c.c_char_p
    data = c.POINTER(c.c_uint32)
    lib.scope_new.argtypes = []
    lib.scope_new.restype = ptr
    lib.scope_free.argtypes = [ptr]
    lib.scope_free.restype = None
    lib.scope_put.argtypes = [ptr, key, size, c.c_uint64]
    lib.scope_get.argtypes = [ptr, key, size]
    lib.scope_get.restype = c.c_uint64
    lib.graph_walk.argtypes = [size, data, size, data, size, data]
    module.make_functions = partial(Index, lib)
    module.graph.make_targets = partial(Index, lib)
    module.graph.body.make_symbols = partial(Scope, lib)
    module.graph.traverse = partial(walk, lib)
