"""Native lexical scopes, signature indexes and graph traversal."""
import ctypes as c
from functools import partial
import weakref
import json

from tools.bootstrap.driver import BAD, Layout, descriptor


class LayoutOutput(c.Structure):
    _fields_ = [("data", c.c_void_p), ("length", c.c_size_t), ("capacity", c.c_size_t)]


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


class Parameter(c.Structure):
    _fields_ = [("type", c.c_uint64), ("length", c.c_uint32), ("name", c.c_char * 96)]


class Index:
    """Native signatures. Copy only the current record across the ABI."""
    def __init__(self, lib, blocks=False):
        self.lib = lib
        self.blocks = blocks
        self.ptr = lib.records_new()
        if not self.ptr:
            raise MemoryError
        weakref.finalize(self, lib.records_free, self.ptr)

    def __setitem__(self, key, value):
        if self.blocks:
            result, types = value
            params = (Parameter * len(types))()
            for param, tag in zip(params, types):
                param.type = tag
        else:
            args, output = value
            result = descriptor(output)
            params = (Parameter * len(args))()
            for param, (name, pair) in zip(params, args):
                param.name, param.length, param.type = name, len(name), descriptor(pair)
        status = self.lib.records_put(self.ptr, key, len(key), result, params, len(params))
        if status < 0:
            raise MemoryError("invalid or oversized signature table")
        if not status:
            raise ValueError("duplicate signature")

    def get(self, key, default=None):
        result = c.c_uint64()
        params = c.POINTER(Parameter)()
        count = self.lib.records_get(self.ptr, key, len(key), c.byref(result), c.byref(params))
        if count < 0:
            return default
        if self.blocks:
            return result.value, [params[i].type for i in range(count)]
        args = [(params[i].name, divmod(params[i].type, 16)) for i in range(count)]
        return args, divmod(result.value, 16)

    def __getitem__(self, key):
        value = self.get(key)
        if value is None:
            raise KeyError(key)
        return value

    def __len__(self):
        return self.lib.records_count(self.ptr)


class Row:
    def __init__(self, index, name):
        self.index, self.name = index, name

    def append(self, target):
        index = self.index
        status = index.lib.records_edge(index.ptr, self.name, len(self.name), target, len(target))
        if status == -2:
            raise MemoryError
        if status:
            index.invalid = True


class Edges:
    def __init__(self, index):
        self.index = index
        index.invalid = False

    def __getitem__(self, key):
        return Row(self.index, key)

    def finish(self, all_roots=False, roots=(b"entry",)):
        index = self.index
        if index.invalid:
            return "invalid"
        if all_roots:
            return verdict(index.lib.records_walk(index.ptr, None, None, 0))
        names = (c.c_char_p * len(roots))(*roots)
        lengths = (c.c_size_t * len(roots))(*map(len, roots))
        return verdict(index.lib.records_walk(index.ptr, names, lengths, len(roots)))


def verdict(status):
    if status == -2:
        raise MemoryError
    return {0: "ok", 3: "cycle", 4: "unreachable"}.get(status, "invalid")


def walk(lib, graph, roots=(b"entry",)):
    """Adapter for standalone graph comparisons against the Python oracle."""
    index = Index(lib, blocks=True)
    for node in graph:
        index[node] = (0, ())
    edges = Edges(index)
    for node, targets in graph.items():
        row = edges[node]
        for target in targets:
            row.append(target)
    return edges.finish(roots=roots)


class Token(c.Structure):
    _fields_ = [("event", c.c_uint32), ("length", c.c_uint32), ("text", c.c_void_p)]


class TokenRow(c.Structure):
    _fields_ = [("tokens", c.POINTER(Token)), ("count", c.c_uint32), ("next", c.c_uint32)]


class NativeLayout(Layout):
    def __init__(self, lib):
        self.lib = lib
        self.ptr = lib.layout_new()
        if not self.ptr:
            raise MemoryError
        weakref.finalize(self, lib.layout_free, self.ptr)

    def decode(self, data):
        name = Token()
        data = bytes(data)
        status = self.lib.layout_decode(self.ptr, data, len(data), c.byref(name))
        if status == -2:
            raise MemoryError
        if status < 0:
            raise ValueError("invalid AILTOK01 stream")
        return c.string_at(name.text, name.length) if status else None

    def add(self, tokens):
        data = (Token * len(tokens))()
        for item, (event, text) in zip(data, tokens):
            item.event, item.length = event, len(text)
            item.text = c.cast(c.c_char_p(text), c.c_void_p)
        status = self.lib.layout_add(self.ptr, data, len(tokens))
        if status == -2:
            raise MemoryError
        return status == 0

    def size(self):
        return self.lib.layout_size(self.ptr)

    @staticmethod
    def unpack(row):
        return [(t.event, c.string_at(t.text, t.length)) for t in row.tokens[:row.count]]

    def row(self, i):
        return self.unpack(self.lib.layout_row(self.ptr, i).contents)

    def declare(self, start, table, parse, block=False):
        status = self.lib.layout_declare(self.ptr, start, table.ptr, block)
        if status < 0:
            raise MemoryError("bootstrap signature table limit or allocation failure")
        return status == 1

    def events(self, start):
        body, edge = TokenRow(), TokenRow()
        status = self.lib.layout_events(self.ptr, start, c.byref(body), c.byref(edge))
        if status == -2:
            raise MemoryError
        if not status:
            return None
        return self.unpack(body), bool(edge.count)

    def validate_flow(self, start, flow, symbols, targets, edges):
        # The native target table also owns the adjacency rows.
        status = self.lib.layout_flow(self.ptr, start, symbols.ptr, targets.ptr)
        if status == -2:
            raise MemoryError
        return status == 1

    def lower(self, name):
        output = LayoutOutput()
        status = self.lib.layout_cir(self.ptr, name, len(name), c.byref(output))
        if status == -2:
            raise MemoryError("native CIR size or allocation limit")
        if status:
            raise ValueError("unsupported bootstrap CIR")
        try:
            data = c.string_at(output.data, output.length)
            status = self.lib.layout_check_cir(data, len(data))
            if status == -2:
                raise MemoryError("native CIR validation limit")
            if status:
                raise ValueError("native CIR validation failed")
            return json.loads(data)
        finally:
            self.lib.layout_output_release(c.byref(output))

    def check_module(self):
        return verdict(self.lib.layout_module(self.ptr))

    def boundary(self, i):
        return self.lib.layout_row(self.ptr, i).contents.next


def attach(module, lib):
    ptr, size, key = c.c_void_p, c.c_size_t, c.c_char_p
    lib.layout_new.argtypes = []
    lib.layout_new.restype = ptr
    lib.layout_free.argtypes = [ptr]
    lib.layout_free.restype = None
    lib.layout_add.argtypes = [ptr, c.POINTER(Token), size]
    lib.layout_decode.argtypes = [ptr, key, size, c.POINTER(Token)]
    lib.layout_declare.argtypes = [ptr, size, ptr, c.c_int]
    lib.layout_check_cir.argtypes = [key, size]
    lib.layout_cir.argtypes = [ptr, key, size, c.POINTER(LayoutOutput)]
    lib.layout_output_release.argtypes = [c.POINTER(LayoutOutput)]
    lib.layout_output_release.restype = None
    lib.layout_module.argtypes = [ptr]
    module.check_module = NativeLayout.check_module
    lib.layout_flow.argtypes = [ptr, size, ptr, ptr]
    lib.layout_events.argtypes = [ptr, size, c.POINTER(TokenRow), c.POINTER(TokenRow)]
    lib.layout_size.argtypes = [ptr]
    lib.layout_row.argtypes = [ptr, size]
    lib.layout_row.restype = c.POINTER(TokenRow)
    module.graph.make_layout = partial(NativeLayout, lib)
    lib.scope_new.argtypes = []
    lib.scope_new.restype = ptr
    lib.scope_free.argtypes = [ptr]
    lib.scope_free.restype = None
    lib.scope_put.argtypes = [ptr, key, size, c.c_uint64]
    lib.scope_get.argtypes = [ptr, key, size]
    lib.scope_get.restype = c.c_uint64
    params = c.POINTER(Parameter)
    lib.records_new.argtypes = []
    lib.records_new.restype = ptr
    lib.records_free.argtypes = [ptr]
    lib.records_free.restype = None
    lib.records_count.argtypes = [ptr]
    lib.records_count.restype = size
    lib.records_put.argtypes = [ptr, key, size, c.c_uint64, params, size]
    lib.records_get.argtypes = [ptr, key, size, c.POINTER(c.c_uint64), c.POINTER(params)]
    lib.records_edge.argtypes = [ptr, key, size, key, size]
    lib.records_walk.argtypes = [ptr, c.POINTER(key), c.POINTER(size), size]
    module.signature = module.graph.reader.parse_tokens
    module.graph.make_edges = Edges
    module.graph.finish = Edges.finish
    module.make_functions = module.graph.make_functions = partial(Index, lib)
    module.graph.make_targets = partial(Index, lib, blocks=True)
    module.graph.body.make_symbols = partial(Scope, lib)
    module.graph.traverse = partial(walk, lib)
