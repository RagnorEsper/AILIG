"""Source projection of pure resumable loops; existing bounded bodies are unchanged."""
import hashlib
import re
from ailig.memory_json_0_4 import equal
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3, format_g_structured_0_3
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.structured_conditional_loop_0_4 import build_structured_conditional_loop_plan_0_4
from ailig.structured_epoch_0_4 import validate_program
from ailig.validator import ValidationError, canonical_hash
from ailig import g_profile_0_4 as profile_ext
from ailig.source_alias_0_4 import compact

DECLARATION = re.compile(r"epoch ([a-z][a-z0-9._-]*) ([a-z][a-z0-9._-]*) state ([a-z][a-z0-9._-]*) fuel ([1-9][0-9]*)")


def is_current(source):
    return next((line.strip() for line in source.splitlines() if line.strip() and not line.strip().startswith("#")), "") == "ailig 0.4"


def split(source):
    if not isinstance(source, str) or len(source.encode("utf-8")) > 1048576:
        raise ValidationError("$.source", "epoch source exceeds policy")
    lines = source.splitlines(keepends=True)
    nonempty = [(i, text.strip()) for i, text in enumerate(lines) if text.strip() and not text.strip().startswith("#")]
    if len(nonempty) < 4:
        raise ValidationError("$.source", "epoch requires a supported value-source profile")
    legacy = nonempty[0][1] == "ailig 0.3" and nonempty[2][1] == "profile pure"
    current = nonempty[0][1] == "ailig 0.4" and nonempty[2][1] in {"profile "+p for p in profile_ext.PROFILES}
    if not (legacy or current): raise ValidationError("$.source", "epoch requires a supported value-source profile")
    index, text = nonempty[3]
    match = DECLARATION.fullmatch(text)
    if match is None or len(match[4]) > 2 or int(match[4]) > 64:
        raise ValidationError("$.source", "expected epoch PREDICATE STEP state PARAMETER fuel 1..64 after profile")
    # Keep every function's original line and column. The erased directive is
    # separately represented in the epoch source map, never silently discarded.
    lines[index] = "\r\n" if lines[index].endswith("\r\n") else "\n"
    return "".join(lines), match.groups(), index + 1


def lower(source):
    body, fields, line = split(source)
    predicate, step, parameter, _ = fields
    _, bodies, module = (profile_ext.compile(body) if is_current(body) else compile_g_structured_0_3(body))
    if predicate not in module["entrypoints"] or step not in module["entrypoints"]:
        raise ValidationError("$.epoch", "predicate and step must be exported")
    def parameters(name):
        declaration = bodies[name]
        return next(b for b in declaration["blocks"] if b["name"] == declaration["entry_block"])["parameters"]
    step_parameters = parameters(step)
    names = [p["name"] for p in step_parameters]
    if parameter not in names or parameters(predicate) != step_parameters:
        raise ValidationError("$.epoch", "state or predicate parameter contract differs")
    descriptors = {t["type_sha256"]: t["type"] for t in module["interface"]["types"]}
    declarations = {f["name"]: descriptors[f["type_sha256"]] for f in module["interface"]["functions"]}
    index = names.index(parameter)
    if declarations[predicate]["result"] != {"kind": "primitive", "name": "bool"} or declarations[step]["result"] != descriptors[step_parameters[index]["type_sha256"]]:
        raise ValidationError("$.epoch", "predicate must return bool and step must preserve state")
    return body, fields, line, module, index


def compile(source, arguments, limits):
    _, (predicate, step, _, fuel), _, module, index = lower(source)
    program = build_structured_conditional_loop_plan_0_4(module, predicate, step, arguments, index, int(fuel), limits)
    return validate_program(program)


def format(source):
    body, fields, _, _, _ = lower(source)
    lines = (profile_ext.format(body) if is_current(body) else format_g_structured_0_3(body)).splitlines()
    predicate, step, state, fuel = fields
    lines.insert(3, f"epoch {predicate} {step} state {state} fuel {fuel}")
    formatted="\n".join(lines)+"\n"
    return compact(source) if len(formatted.encode("utf-8"))>1048576 else formatted


def source_map(source, source_name):
    body, fields, line, _, _ = lower(source)
    # Base map explicitly hashes the erased-directive projection. The outer map
    # binds the actual source and the full control declaration.
    unsigned = {"schema": "ailig.g-epoch-source-map/0.4", "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
                "body_map": profile_ext.source_map(body, source_name) if is_current(body) else build_g_structured_source_map_0_3(body, source_name),
                "epoch": {"predicate": fields[0], "step": fields[1], "state": fields[2], "fuel": int(fields[3]), "line": line}, "read_only": True}
    return {**unsigned, "source_map_sha256": canonical_hash(unsigned)}


def validate_source_map(value, source):
    try:
        expected = source_map(source, value["body_map"]["source_name"])
    except (KeyError, TypeError) as error:
        raise ValidationError("$.source_map", "epoch source map members differ") from error
    if not equal(expected, value):
        raise ValidationError("$.source_map", "epoch source map mismatch")
    return value
