"""Lower the validated scalar bootstrap token subset to canonical structured CIR."""
from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3


def lower(module, bodies):
    if hasattr(bodies, "lower"):
        return bodies.lower(module)

    types = {}

    def register(node):
        descriptor = build_language_type_descriptor_0_3("pure", node)
        key = descriptor["type_sha256"]
        types[key] = descriptor
        return key

    def scalar(name):
        if name not in ("bool", "u32", "u64"):
            raise ValueError(f"unsupported bootstrap scalar {name}")
        node = {"kind": "primitive", "name": name}
        register(node)
        return node

    def params(header):
        fields = header[header.index("(")+1:header.index(")")]
        return [(fields[i], scalar(fields[i+2])) for i in range(0, len(fields), 4)]

    functions = []
    blocks = {}
    def decode(row):
        return [raw.decode("ascii") for _, raw in row]

    for start, tokens in bodies.functions():
        header = decode(tokens)
        name = header[2 if header[0] == "export" else 1]
        sig = register(dict(kind="function", abi="ailig", effects=[], result=scalar(header[-1]),
                            parameters=[node for _, node in params(header)]))
        functions.append({"name": name, "type_sha256": sig, "export": header[0] == "export"})
        blocks[name] = []
        for block_header, rows in bodies.blocks(start):
            head = decode(block_header)
            statements = [decode(bodies.row(i)) for i in rows]
            parameters = [(key, register(node)) for key, node in params(head)]
            outputs = {line[1]: register(scalar(line[3])) for line in statements[:-1]}
            blocks[name].append(block(head[1], parameters, outputs, statements))

    interface = build_typed_module_interface_0_3(
        module.decode("ascii"), "pure", [types[k] for k in sorted(types)], functions)
    compiled = {name: build_structured_function_body_0_3(
        interface, name, "entry", sorted(items, key=lambda item: item["name"]))
        for name, items in blocks.items()}
    return build_structured_linked_module_0_3(
        interface, compiled, [f["name"] for f in functions if f["export"]])


def block(name, parameters, outputs, statements):
    rename = "param" in outputs and "value" in dict(parameters)
    wires = []
    refs = {}
    for i, (key, tag) in enumerate(parameters):
        wire = f"p{i:08d}" if rename else key
        wires.append(dict(name=wire, type_sha256=tag))
        refs[key] = dict(source="param:" + wire, type_sha256=tag)

    operations = []
    for line in statements[:-1]:
        _, key, _, kind, _, op, *args = line
        tag = outputs[key]
        operation = dict(id=key, effects=[], outputs=[dict(name="value", type_sha256=tag)])
        if op.isdecimal() or op in ("true", "false"):
            literal = int(op) if op.isdecimal() else op == "true"
            inputs = [dict(name="literal", literal=literal, type_sha256=tag)]
            op = "const." + kind
        else:
            if op == "call":
                op = "call.pure"
                operation["callee"] = args.pop(0)
                ports = [f"arg{i:04d}" for i in range(len(args))]
            else:
                ports = ["value"] if len(args) == 1 else ["left", "right"]
            inputs = [dict(name=port, **refs[arg]) for port, arg in zip(ports, args, strict=True)]
        operation.update(op=op, inputs=inputs)
        operations.append(operation)
        refs[key] = dict(source=key + ":value", type_sha256=tag)

    def edge(tokens, prefix=""):
        return {prefix+"target": tokens[0], prefix+"arguments": [refs[t] for t in tokens[2:-1:2]]}

    term = statements[-1]
    end = dict(kind=term[0])
    if term[0] == "return":
        end["value"] = refs[term[1]]
    elif term[0] == "jump":
        end.update(edge(term[1:]))
    else:
        split = term.index(")") + 1
        end["condition"] = refs[term[1]]
        end.update(edge(term[3:split], "true_"))
        end.update(edge(term[split+1:], "false_"))
    return dict(name=name, parameters=wires, operations=operations, terminator=end)


def compile_tokens(recognizer, source):
    result = []
    status = recognizer.validate(source, accepted=lambda name, bodies: result.append(lower(name, bodies)))
    if status != "ok":
        raise ValueError(f"bootstrap rejected module: {status}")
    return result[0]
