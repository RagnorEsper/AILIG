"""Host orchestration for the experimental AILIG pure-module recognizers."""
from functools import lru_cache
from itertools import zip_longest

BAD = (1 << 64) - 1


def descriptor(pair):
    width, kind = pair
    return width * 16 + kind


class Scan:
    def __init__(self, step):
        self.step = step

    def scan(self, data, state=0):
        pos = start = 0
        tokens = []
        for _ in range(2*len(data)+2):
            byte = data[pos] if pos < len(data) else 256
            result = self.step(byte, pos, state)
            if result >> 16 != pos:
                raise RuntimeError("invalid scanner offset")
            state = result & 255
            event = result >> 8 & 255
            if state > 98 and state != 104 and not (110 <= state <= 115 or 120 <= state <= 129):
                return state, pos
            if event == 5:
                return tokens
            if event:
                end = pos + int(event in (3, 4, 6))
                tokens.append((event, data[start:end]))
                start = pos = end
            else:
                pos += 1
                if not state:
                    start = pos
        raise RuntimeError("scanner stalled")


class Signature:
    def __init__(self, step, scanner):
        self.step = step
        self.scanner = scanner

    def parse(self, source):
        tokens = self.scanner.scan(source)
        if not isinstance(tokens, list):
            return BAD
        return self.parse_tokens(tokens)

    def parse_tokens(self, tokens):
        state = 0
        previous = b""
        params = []
        for event, raw in tokens:
            phase = state & 15
            if event == 1 and phase in (4, 5):
                for a, b in zip_longest(previous, raw, fillvalue=0) if previous else ():
                    state = self.step(state, 9, a*256+b)
                    if state == BAD:
                        return BAD
                previous = raw
            words = raw if event == 2 else [int.from_bytes(raw, "little") if len(raw) <= 8 else 0]
            for i, word in enumerate(words):
                state = self.step(state, 8 if i else event, word)
                if state == BAD:
                    return BAD
                if state & 15 == 8:
                    params.append((previous, divmod(state >> 8, 16)))
        result = self.step(state, 5, 0)
        if result == BAD:
            return BAD
        return params, divmod(result, 16)


class Body:
    make_symbols = dict

    def __init__(self, step, value_step, reader):
        self.step = step
        self.value_step = value_step
        self.reader = reader

    def valid_payload(self, tag, payload):
        capacity, kind = divmod(tag, 16)
        if kind >= 3:
            return payload is None
        if payload is None:
            return False
        state = 0
        for byte in (*payload, 256):
            state = self.value_step(byte, capacity, kind, state)
            if state == BAD:
                return False
        return True

    def validate(self, header, source, functions=None):
        signature = self.reader.parse(header)
        if signature == BAD:
            return False
        tokens = []
        for line in source.split(b"\n"):
            events = self.reader.scanner.scan(line)
            if not isinstance(events, list):
                return False
            tokens.extend(events)
            tokens.append((10, b""))
        return self.validate_tokens(signature, tokens, functions)

    def validate_tokens(self, signature, tokens, functions=None, edge=None, calls=None):
        params, output = signature
        expected = iter(descriptor(t) for _, t in params)
        current = next(expected, BAD)
        symbols = self.make_symbols()
        state = 0
        previous = b""
        local = payload = None
        arguments = iter(())
        functions = functions or {}

        def step(event, word, reference):
            return self.step(event, reference, descriptor(output), state, word)

        for event, raw in tokens:
            phase = state & 15
            invocation = state >> 48 if phase == 2 else 0
            if event == 10:
                if phase == 2:
                    state = step(10, 0, next(arguments, BAD) if invocation == 2 else BAD)
                    if state == BAD or local is None:
                        return False
                    if not invocation and not self.valid_payload(state >> 4, payload):
                        return False
                    symbols[local] = state >> 4
                    local = payload = None
                continue
            if invocation:
                if invocation == 1:
                    params, result = functions.get(raw, ([], None))
                    if calls is not None and result is not None:
                        calls.append(raw)
                    arguments = iter(descriptor(t) for _, t in params)
                    state = step(event, 0, descriptor(result) if result is not None else BAD)
                else:
                    state = step(event, symbols.get(raw, BAD), next(arguments, BAD))
                if state == BAD:
                    return False
                continue
            if state == 18 and event == 1:
                local = raw
            if phase == 2 and event == 6:
                payload = raw[1:-1]
            if event == 1 and phase in (4, 5):
                if previous:
                    for a, b in zip_longest(previous, raw, fillvalue=0):
                        state = step(9, a*256+b, current)
                        if state == BAD:
                            return False
                previous = raw
            inner = state >> 4
            if phase == 2 and inner < 65536 and inner & 15 == 11 and event == 1 and b"." in raw:
                parts = raw.split(b".")
                if len(parts) not in (2, 3) or not all(parts) or any(len(x) > 8 for x in parts[:2]):
                    return False
                for stage, part in enumerate(parts, 11):
                    if len(part) > 10:
                        return False
                    state = step(stage, int.from_bytes(part[:8], "little"),
                                 int.from_bytes(part[8:], "little"))
                    if state == BAD:
                        return False
                continue
            operation = phase == 2 and inner >= 1 << 40
            reference = symbols.get(raw, BAD) if phase == 13 or state == 18 or operation else current
            words = raw if event == 2 else [int.from_bytes(raw, "little") if len(raw) <= 8 else 0]
            for index, word in enumerate(words):
                state = step(8 if index else event, word, reference)
                if state == BAD:
                    return False
                if state & 15 == 8:
                    symbols[previous] = state >> 8
                    current = next(expected, BAD)
        if edge is not None:
            return state & 15 == 9 and current == BAD and edge(symbols)
        return step(5, 0, current) == 0


class Flow:
    def __init__(self, step, reader):
        self.step = step
        self.reader = reader

    def validate(self, line, symbols, targets):
        tokens = self.reader.scanner.scan(line.encode())
        if not isinstance(tokens, list):
            return False
        return self.validate_tokens(tokens, symbols, targets, [])

    def validate_tokens(self, tokens, symbols, targets, edges):
        state = 0
        params = iter(())
        expected = BAD
        for event, raw in tokens:
            phase = state & 15
            word = int.from_bytes(raw, "little") if len(raw) <= 8 else 0
            reference = expected
            if phase == 1:
                reference = symbols.get(raw, BAD)
            elif phase in (3, 4, 5):
                reference, types = targets.get(raw, (0, ()))
                edges.append(raw)
                params = iter(types)
                expected = next(params, BAD)
            elif phase in (7, 8) and event == 1:
                word = symbols.get(raw, BAD)
                expected = next(params, BAD)
            state = self.step(event, reference, state, word)
            if state == BAD:
                return False
        return self.step(5, BAD, state, 0) == 0


class Layout:
    """Reference grouping for the trace oracle. Row numbers start at zero."""
    def __init__(self):
        self.rows = []
        self.links = {}
        self.start = self.block = None

    def add(self, tokens):
        i = len(self.rows)
        self.rows.append(tokens)
        if self.start is None:
            self.start = i
        elif tokens == [(1, b"end")]:
            self.links[self.start] = i
            if self.block is not None:
                self.links[self.block] = i
            self.start = self.block = None
        elif tokens[0] == (1, b"block"):
            if self.block is not None:
                self.links[self.block] = i
            self.block = i
        return True

    def size(self):
        return len(self.rows) if self.start is None else -1

    def row(self, i):
        return self.rows[i]

    def boundary(self, i):
        return self.links.get(i, 0)

    def declare(self, start, table, parse, block=False):
        tokens = self.row(start)
        if block:
            if len(tokens) < 4 or tokens[0] != (1, b"block") or tokens[1][0] != 1:
                return False
            tokens = [(1, b"fn"), *tokens[1:], (4, b"->"), (1, b"bool")]
        signature = parse(tuple(tokens))
        if signature == BAD:
            return False
        name = tokens[2 if tokens[0] == (1, b"export") else 1][1]
        if name in table:
            return False
        if block:
            table[name] = (len(table) + 1, [descriptor(t) for _, t in signature[0]])
        else:
            table[name] = signature
        return True

    def events(self, start):
        header = self.row(start)
        stop = self.boundary(start)
        if len(header) < 4 or header[0] != (1, b"block") or stop <= start + 1:
            return None
        events = [header[0], (1, b"entry"), *header[2:], (10, b"")]
        for i in range(start + 1, stop - 1):
            statement = self.row(i)
            if statement[0] != (1, b"let"):
                return None
            events.extend(statement)
            events.append((10, b""))
        term = self.row(stop - 1)
        if term[0] == (1, b"return") and len(term) == 2:
            events.extend([*term, (10, b""), (1, b"end")])
            return events, False
        if term[0] in ((1, b"jump"), (1, b"branch")):
            return events, True
        return None

    def validate_flow(self, start, flow, symbols, targets, edges):
        name = self.row(start)[1][1]
        term = self.row(self.boundary(start) - 1)
        return flow.validate_tokens(term, symbols, targets, edges[name])

    def validate_function(self, start, graph, functions, calls):
        tokens = self.row(start)
        name = tokens[2 if tokens[0] == (1, b"export") else 1][1]
        return graph.validate_body(self, start, functions, calls[name], functions[name])

    def functions(self):
        i = 0
        while i < self.size():
            yield i, self.row(i)
            i = self.boundary(i) + 1

    def blocks(self, start):
        i, end = start + 1, self.boundary(start)
        while i < end:
            stop = self.boundary(i)
            if not stop:
                return
            yield self.row(i), range(i + 1, stop)
            i = stop


class Graph:
    make_layout = Layout
    make_functions = dict
    make_targets = dict

    @staticmethod
    def make_edges(index):
        return {name: [] for name in index}

    def finish(self, edges, all_roots=False):
        return self.traverse(edges, tuple(edges) if all_roots else (b"entry",))

    def __init__(self, step, reader, body, flow):
        self.step = step
        self.reader = reader
        self.body = body
        self.flow = flow

    def traverse(self, graph, roots=(b"entry",)):
        colors = {}
        stack = [(0, root) for root in reversed(roots)]
        while stack:
            action, node = stack.pop()
            result = self.step(action, colors.get(node, 0), len(graph), len(colors))
            if result == 3:
                return "cycle"
            if result not in (1, 2):
                return "invalid"
            colors[node] = result
            if result == 1:
                stack.append((1, node))
                stack.extend((0, dest) for dest in reversed(graph[node]))
        return {0: "ok", 4: "unreachable"}.get(
            self.step(2, 0, len(graph), len(colors)), "invalid")

    def validate(self, source, functions=None):
        lines = []
        for line in source.split(b"\n"):
            tokens = self.reader.scanner.scan(line)
            if not isinstance(tokens, list):
                return "invalid"
            if tokens:
                lines.append(tokens)
        return self.validate_lines(lines, functions)

    def validate_lines(self, lines, functions=None, calls=None, signature=None):
        layout = self.make_layout()
        for row in lines:
            if not row or not layout.add(row):
                return "invalid"
        if layout.size() < 4 or layout.boundary(0) != layout.size() - 1:
            return "invalid"
        return self.validate_body(layout, 0, functions, calls, signature)

    def validate_body(self, layout, start, functions, calls, signature):
        if layout.boundary(start) - start < 3 or not layout.boundary(start + 1):
            return "invalid"
        if signature is None:
            local = self.make_functions()
            if not layout.declare(start, local, self.reader.parse_tokens):
                return "invalid"
            header = layout.row(start)
            signature = local[header[2 if header[0] == (1, b"export") else 1][1]]
        if signature == BAD:
            return "invalid"
        params, output = signature
        targets = self.make_targets()
        for _, rows in layout.blocks(start):
            if not layout.declare(rows.start - 1, targets, self.reader.parse_tokens, block=True):
                return "invalid"
        if targets.get(b"entry") is None:
            return "invalid"

        graph = self.make_edges(targets)
        for header, rows in layout.blocks(start):
            name = header[1][1]
            block_start = rows.start - 1
            result = layout.events(block_start)
            if result is None:
                return "invalid"
            events, has_edge = result
            # Each body gets a fresh local scope. Only entry uses the function ABI.
            expected = params if name == b"entry" else (
                (None, divmod(tag, 16)) for tag in targets[name][1])
            edge = None
            if has_edge:
                def edge(symbols):
                    return layout.validate_flow(block_start, self.flow, symbols, targets, graph)
            if not self.body.validate_tokens((expected, output), events, functions, edge, calls):
                return "invalid"
        return self.finish(graph)


class Module:
    make_functions = dict

    def __init__(self, step, graph):
        self.step = step
        self.graph = graph
        self.reset_cache()

    def reset_cache(self):
        reader = self.graph.reader
        self.scan = lru_cache(maxsize=128)(reader.scanner.scan)
        self.signature = lru_cache(maxsize=64)(reader.parse_tokens)

    def ordered(self, previous, name):
        for a, b in zip_longest(previous, name, fillvalue=0):
            result = self.step(0, a, b)
            if result:
                return result == 1
        return False

    def validate(self, source, *, accepted=None):
        lines = [line.strip() for line in source.split(b"\n")
                 if line.strip() and not line.lstrip().startswith(b"#")]
        if len(lines) < 7 or lines[0] != b"ailig 0.3" or lines[2] != b"profile pure":
            return "invalid"
        return self.validate_tokens(self.scan(lines[1]), map(self.scan, lines[3:]), accepted=accepted)

    def validate_tokens(self, module, rows, *, accepted=None):
        if (not isinstance(module, list) or len(module) != 2
                or module[0] != (1, b"module") or module[1][0] != 1):
            return "invalid"
        bodies = self.graph.make_layout()
        for tokens in rows:
            if not isinstance(tokens, list) or not tokens or not bodies.add(tokens):
                return "invalid"
        return self.validate_layout(module[1][1], bodies, accepted=accepted)

    def validate_layout(self, module_name, bodies, *, accepted=None):
        result = self.check_module(bodies)
        if result == "ok" and accepted is not None:
            accepted(module_name, bodies)
        return result

    def check_module(self, bodies):
        functions = self.make_functions()
        if bodies.size() < 0:
            return "invalid"
        previous = b""
        exports = 0
        for start, tokens in bodies.functions():
            if not bodies.declare(start, functions, self.signature):
                return "invalid"
            public = tokens[0] == (1, b"export")
            name = tokens[2 if public else 1][1]
            if not self.ordered(previous, name):
                return "invalid"
            previous = name
            exports += int(public)
        if self.step(1, exports, len(functions)) != 1:
            return "invalid"

        calls = self.graph.make_edges(functions)
        for start, _ in bodies.functions():
            result = bodies.validate_function(start, self.graph, functions, calls)
            if result != "ok":
                return result
        # Private functions need not be reachable from an export.
        return self.graph.finish(calls, all_roots=True)
