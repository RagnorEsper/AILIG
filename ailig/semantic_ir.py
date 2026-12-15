"""Format-neutral semantic representation of the executable AILIG subset."""

from __future__ import annotations

from dataclasses import dataclass


VALUE_TYPES = frozenset({"i32", "i64", "bool"})
OPCODES = frozenset(
    {
        "const.int",
        "const.bool",
        "arith.add",
        "arith.sub",
        "arith.mul",
        "cmp.eq",
        "cmp.lt",
        "value.select",
        "call.pure",
        "result.return",
    }
)


@dataclass(frozen=True)
class Literal:
    value: int | bool


@dataclass(frozen=True)
class Port:
    name: str
    value_type: str
    source: str | None = None
    literal: Literal | None = None


@dataclass(frozen=True)
class Operation:
    id: str
    opcode: str
    inputs: tuple[Port, ...]
    outputs: tuple[Port, ...]
    callee: str | None = None


def _validate_operation_signature(operation: Operation) -> None:
    inputs, outputs = operation.inputs, operation.outputs
    if operation.opcode == "const.int":
        valid = (
            not inputs
            and len(outputs) == 1
            and outputs[0].value_type in {"i32", "i64"}
            and outputs[0].literal is not None
            and isinstance(outputs[0].literal.value, int)
            and not isinstance(outputs[0].literal.value, bool)
        )
    elif operation.opcode == "const.bool":
        valid = (
            not inputs
            and len(outputs) == 1
            and outputs[0].value_type == "bool"
            and outputs[0].literal is not None
            and isinstance(outputs[0].literal.value, bool)
        )
    elif operation.opcode in {"arith.add", "arith.sub", "arith.mul"}:
        valid = (
            len(inputs) == 2
            and len(outputs) == 1
            and outputs[0].value_type in {"i32", "i64"}
            and all(port.value_type == outputs[0].value_type for port in inputs)
        )
    elif operation.opcode in {"cmp.eq", "cmp.lt"}:
        valid = (
            len(inputs) == 2
            and len(outputs) == 1
            and outputs[0].value_type == "bool"
            and inputs[0].value_type in {"i32", "i64"}
            and inputs[1].value_type == inputs[0].value_type
        )
    elif operation.opcode == "value.select":
        valid = (
            len(inputs) == 3
            and len(outputs) == 1
            and inputs[0].value_type == "bool"
            and inputs[1].value_type == inputs[2].value_type
            and outputs[0].value_type == inputs[1].value_type
        )
    elif operation.opcode == "call.pure":
        valid = (
            operation.callee is not None
            and len(outputs) == 1
            and outputs[0].literal is None
        )
    else:
        valid = (
            operation.opcode == "result.return"
            and len(inputs) == 1
            and not outputs
        )
    if not valid:
        raise ValueError(f"{operation.id}: invalid {operation.opcode} signature")


@dataclass(frozen=True)
class SemanticModule:
    id: str
    entrypoints: tuple[str, ...]
    operations: tuple[Operation, ...]

    def validate(self) -> SemanticModule:
        if not self.id:
            raise ValueError("semantic module id must not be empty")

        by_id: dict[str, Operation] = {}
        for operation in self.operations:
            if operation.id in by_id:
                raise ValueError(f"duplicate semantic operation {operation.id}")
            by_id[operation.id] = operation

        for operation in self.operations:
            if operation.opcode not in OPCODES:
                raise ValueError(f"unsupported semantic opcode {operation.opcode}")
            if operation.opcode == "call.pure":
                raise ValueError("call.pure requires a semantic function module")
            for port in (*operation.inputs, *operation.outputs):
                if port.value_type not in VALUE_TYPES:
                    raise ValueError(f"{operation.id}: unsupported type {port.value_type}")
                if port.source is not None and port.literal is not None:
                    raise ValueError(f"{operation.id}: port {port.name} has source and literal")
            for port in operation.inputs:
                if port.source is not None and port.source not in by_id:
                    raise ValueError(f"{operation.id}: source {port.source} does not exist")
            for port in operation.outputs:
                if port.source is not None:
                    raise ValueError(f"{operation.id}: output {port.name} contains a source")
            _validate_operation_signature(operation)

        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(operation_id: str) -> None:
            if operation_id in visiting:
                raise ValueError("semantic dependency graph must be acyclic")
            if operation_id in visited:
                return
            visiting.add(operation_id)
            operation = by_id[operation_id]
            for source in sorted(
                port.source for port in operation.inputs if port.source is not None
            ):
                visit(source)
            visiting.remove(operation_id)
            visited.add(operation_id)

        for operation in self.operations:
            visit(operation.id)
        for entrypoint in self.entrypoints:
            if entrypoint not in by_id:
                raise ValueError(f"semantic entrypoint {entrypoint} does not exist")
        return self


@dataclass(frozen=True)
class SemanticParameter:
    name: str
    value_type: str


@dataclass(frozen=True)
class SemanticFunction:
    name: str
    exported: bool
    parameters: tuple[SemanticParameter, ...]
    result_type: str
    operations: tuple[Operation, ...]

    def validate(self) -> SemanticFunction:
        if not self.name or self.result_type not in VALUE_TYPES:
            raise ValueError(f"invalid semantic function {self.name!r}")
        parameter_names = [parameter.name for parameter in self.parameters]
        if (
            parameter_names != sorted(set(parameter_names))
            or any(parameter.value_type not in VALUE_TYPES for parameter in self.parameters)
        ):
            raise ValueError(f"{self.name}: parameters must be unique, sorted and typed")
        available: dict[str, str] = {
            f"param:{parameter.name}": parameter.value_type
            for parameter in self.parameters
        }
        operation_ids: set[str] = set()
        returns = 0
        for operation in self.operations:
            if operation.id in operation_ids or operation.id in parameter_names:
                raise ValueError(f"{self.name}: duplicate scoped name {operation.id}")
            if operation.opcode not in OPCODES:
                raise ValueError(f"{self.name}: unsupported semantic opcode {operation.opcode}")
            for port in (*operation.inputs, *operation.outputs):
                if port.value_type not in VALUE_TYPES:
                    raise ValueError(
                        f"{self.name}.{operation.id}: unsupported type {port.value_type}"
                    )
                if port.source is not None and port.literal is not None:
                    raise ValueError(
                        f"{self.name}.{operation.id}: port {port.name} has source and literal"
                    )
            for port in operation.inputs:
                if port.source is None:
                    raise ValueError(
                        f"{self.name}.{operation.id}: input {port.name} requires a source"
                    )
                if port.source is not None:
                    source = (
                        port.source
                        if port.source.startswith("param:")
                        else f"{port.source}:value"
                    )
                    if available.get(source) != port.value_type:
                        raise ValueError(
                            f"{self.name}.{operation.id}: unresolved or mistyped source {source}"
                        )
            for port in operation.outputs:
                if port.source is not None:
                    raise ValueError(
                        f"{self.name}.{operation.id}: output {port.name} contains a source"
                    )
            _validate_operation_signature(operation)
            if operation.opcode == "result.return":
                returns += 1
                if (
                    len(operation.inputs) != 1
                    or operation.inputs[0].value_type != self.result_type
                    or operation.outputs
                ):
                    raise ValueError(f"{self.name}: invalid return type")
            elif len(operation.outputs) != 1:
                raise ValueError(f"{self.name}.{operation.id}: operation must produce one value")
            if operation.outputs:
                output = operation.outputs[0]
                origin = f"{operation.id}:value"
                if origin in available:
                    raise ValueError(f"{self.name}: duplicate value origin {origin}")
                available[origin] = output.value_type
            operation_ids.add(operation.id)
        if returns != 1 or not self.operations or self.operations[-1].opcode != "result.return":
            raise ValueError(f"{self.name}: requires one terminal return")
        return self


@dataclass(frozen=True)
class SemanticFunctionModule:
    id: str
    functions: tuple[SemanticFunction, ...]

    def validate(self) -> SemanticFunctionModule:
        if not self.id or not self.functions:
            raise ValueError("semantic function module must have an id and functions")
        names = [function.name for function in self.functions]
        if names != sorted(set(names)):
            raise ValueError("semantic functions must be unique and sorted")
        if not any(function.exported for function in self.functions):
            raise ValueError("semantic function module requires an export")
        by_name = {function.name: function for function in self.functions}
        edges: dict[str, set[str]] = {name: set() for name in by_name}
        for function in self.functions:
            function.validate()
            for operation in function.operations:
                if operation.opcode != "call.pure":
                    if operation.callee is not None:
                        raise ValueError(
                            f"{function.name}.{operation.id}: callee is only valid for call.pure"
                        )
                    continue
                callee = by_name.get(operation.callee)
                if callee is None:
                    raise ValueError(
                        f"{function.name}.{operation.id}: unknown callee {operation.callee}"
                    )
                if [port.name for port in operation.inputs] != [
                    parameter.name for parameter in callee.parameters
                ] or [port.value_type for port in operation.inputs] != [
                    parameter.value_type for parameter in callee.parameters
                ]:
                    raise ValueError(
                        f"{function.name}.{operation.id}: arguments differ from callee signature"
                    )
                if operation.outputs[0].value_type != callee.result_type:
                    raise ValueError(
                        f"{function.name}.{operation.id}: result differs from callee signature"
                    )
                edges[function.name].add(callee.name)
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(name: str) -> None:
            if name in visiting:
                raise ValueError("pure call graph must be acyclic")
            if name in visited:
                return
            visiting.add(name)
            for target in sorted(edges[name]):
                visit(target)
            visiting.remove(name)
            visited.add(name)

        for name in sorted(edges):
            visit(name)
        return self


def decode_semantic_function_module(value: dict) -> SemanticFunctionModule:
    """Decode the version-neutral interchange form used by conformance tools."""
    def port(item: dict) -> Port:
        literal = Literal(item["literal"]) if "literal" in item else None
        return Port(
            item["name"],
            item["type"],
            source=item.get("source"),
            literal=literal,
        )

    module = SemanticFunctionModule(
        value["module"],
        tuple(
            SemanticFunction(
                function["name"],
                function["export"],
                tuple(
                    SemanticParameter(parameter["name"], parameter["type"])
                    for parameter in function["parameters"]
                ),
                function["result"],
                tuple(
                    Operation(
                        operation["id"],
                        operation["op"],
                        tuple(port(item) for item in operation["inputs"]),
                        tuple(port(item) for item in operation["outputs"]),
                        operation.get("callee"),
                    )
                    for operation in function["operations"]
                ),
            )
            for function in value["functions"]
        ),
    )
    return module.validate()
