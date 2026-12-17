"""Bounded, replay-validated source/CIR snapshots and explicit-scope local patches."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.validator import canonical_hash
from ailig.memory_json_0_4 import equal

MAX_SOURCE_BYTES = 65536
MAX_NODES = 2048


def _exact(value: Any, keys: set[str]) -> None:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError('artifact members differ')


def _hash(value: Any, key: str) -> None:
    if not isinstance(value[key], str) or len(value[key]) != 64 or any(c not in '0123456789abcdef' for c in value[key]):
        raise ValueError('invalid canonical hash')
    if value[key] != canonical_hash({k: v for k, v in value.items() if k != key}):
        raise ValueError('artifact hash mismatch')


def _signed(value: dict, key: str) -> dict:
    return {**value, key: canonical_hash(value)}


def build_snapshot(source: str, source_name: str = 'module.ailig') -> dict:
    return _compile_snapshot(source, source_name)[0]


def _compile_snapshot(source: str, source_name: str) -> tuple[dict, dict]:
    if not isinstance(source, str) or len(source.encode('utf-8')) > MAX_SOURCE_BYTES or any(c in source for c in '\r\v\f\x1c\x1d\x1e\x85\u2028\u2029'):
        raise ValueError('source exceeds bounded LF contract')
    try:
        interface, bodies, linked = compile_g_structured_0_3(source)
    except BoundedSyntaxError as error:
        raise ValueError(str(error)) from error
    source_map = build_g_structured_source_map_0_3(source, source_name)
    lines = source.splitlines()
    nodes = []
    for entry in source_map['entries']:
        if entry['kind'] != 'operation':
            continue
        function, block, operation = entry['function'], entry['block'], entry['identity']
        body_block = next(b for b in bodies[function]['blocks'] if b['name'] == block)
        cir = next(o for o in body_block['operations'] if o['id'] == operation)
        identity = {'namespace': 'ailig.ai-node/0.4', 'module': interface['module'], 'function': function, 'block': block, 'operation': operation}
        nodes.append({'node_id': canonical_hash(identity), 'function': function, 'block': block, 'operation': operation, 'revision_sha256': canonical_hash(cir), 'cir': cir, 'statement': lines[entry['line'] - 1].strip(), 'line': entry['line']})
    if len(nodes) > MAX_NODES:
        raise ValueError('node limit exceeded')
    unsigned = {'schema': 'ailig.ai-snapshot/0.4', 'source_name': source_name, 'source': source, 'linked_sha256': linked['linked_sha256'], 'nodes': sorted(nodes, key=lambda n: n['node_id']), 'read_only': True}
    return _signed(unsigned, 'snapshot_sha256'), linked


def _replay(value: Any) -> dict:
    _exact(value, {'schema', 'source_name', 'source', 'linked_sha256', 'nodes', 'read_only', 'snapshot_sha256'})
    _hash(value, 'snapshot_sha256')
    expected, linked = _compile_snapshot(value['source'], value['source_name'])
    if not equal(expected, value):
        raise ValueError('snapshot replay mismatch')
    return linked


def validate_snapshot(value: Any) -> dict:
    _replay(value)
    return value


def project(value: dict) -> str:
    return validate_snapshot(value)['source']


def select(value: dict, node_ids: list[str]) -> dict:
    value = validate_snapshot(value)
    ids = _scope(node_ids)
    nodes = {n['node_id']: n for n in value['nodes']}
    if not ids <= nodes.keys():
        raise ValueError('unknown node selection')
    return _signed({'schema': 'ailig.ai-context/0.4', 'snapshot_sha256': value['snapshot_sha256'], 'nodes': [deepcopy(nodes[i]) for i in sorted(ids)], 'read_only': True}, 'context_sha256')


def _scope(node_ids: Any) -> set[str]:
    if not isinstance(node_ids, list) or not 1 <= len(node_ids) <= 64 or any(not isinstance(i, str) for i in node_ids) or len(set(node_ids)) != len(node_ids):
        raise ValueError('scope must contain 1..64 unique node IDs')
    if any(len(i) != 64 or any(c not in '0123456789abcdef' for c in i) for i in node_ids):
        raise ValueError('invalid node ID hash')
    return set(node_ids)


def build_patch(snapshot: dict, replacements: dict[str, str]) -> dict:
    snapshot = validate_snapshot(snapshot)
    nodes = {n['node_id']: n for n in snapshot['nodes']}
    _scope(list(replacements))
    if not set(replacements) <= nodes.keys():
        raise ValueError('unknown patch node')
    value = _signed({'schema': 'ailig.ai-patch/0.4', 'base_snapshot_sha256': snapshot['snapshot_sha256'], 'edits': [{'node_id': i, 'expected_revision_sha256': nodes[i]['revision_sha256'], 'statement': replacements[i]} for i in sorted(replacements)]}, 'patch_sha256')
    validate_patch(value)
    return value


def validate_patch(value: Any) -> dict:
    _exact(value, {'schema', 'base_snapshot_sha256', 'edits', 'patch_sha256'})
    _hash(value, 'patch_sha256')
    if value['schema'] != 'ailig.ai-patch/0.4' or not isinstance(value['edits'], list) or not 1 <= len(value['edits']) <= 64:
        raise ValueError('invalid patch schema or count')
    base = value['base_snapshot_sha256']
    if not isinstance(base, str) or len(base) != 64 or any(c not in '0123456789abcdef' for c in base):
        raise ValueError('invalid base snapshot hash')
    for edit in value['edits']:
        _exact(edit, {'node_id', 'expected_revision_sha256', 'statement'})
        revision = edit['expected_revision_sha256']
        if not isinstance(revision, str) or len(revision) != 64 or any(c not in '0123456789abcdef' for c in revision):
            raise ValueError('invalid node revision hash')
        text = edit['statement']
        if not isinstance(text, str) or not text or text != text.strip() or len(text.encode('utf-8')) > 8192 or any(c in text for c in '\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029'):
            raise ValueError('statement must be one bounded trimmed line')
    ids = [e['node_id'] for e in value['edits']]
    _scope(ids)
    if ids != sorted(ids):
        raise ValueError('patch edits must sort by node ID')
    return value


def _graph_structure(linked: dict) -> dict:
    """Keep every compiled field except derived hashes and local expression data."""
    structure = deepcopy(linked)
    del structure["linked_sha256"]
    for body in structure["bodies"]:
        del body["body_sha256"]
        for block in body["blocks"]:
            for op in block["operations"]:
                # Preserve call targets, table order, selector, effects and output types.
                if op["op"] == "call.table":
                    op["inputs"] = [port for port in op["inputs"] if port["name"] == "selector"]
                else:
                    del op["inputs"]
                    if op["op"] != "call.pure":
                        del op["op"]
    return structure


def apply(snapshot: dict, patch: dict, allowed_node_ids: list[str]) -> dict:
    before = _replay(snapshot)
    patch = validate_patch(patch)
    scope = _scope(allowed_node_ids)
    old = {n['node_id']: n for n in snapshot['nodes']}
    if patch['base_snapshot_sha256'] != snapshot['snapshot_sha256']:
        raise ValueError('stale patch base')
    lines = snapshot['source'].splitlines(keepends=True)
    changed = []
    for edit in patch['edits']:
        identity = edit['node_id']
        if identity not in old or identity not in scope:
            raise ValueError('patch node unknown or outside explicit scope')
        node = old[identity]
        if edit['expected_revision_sha256'] != node['revision_sha256']:
            raise ValueError('stale node revision')
        raw = lines[node['line'] - 1]
        indent = raw[:len(raw) - len(raw.lstrip())]
        lines[node['line'] - 1] = indent + edit['statement'] + ('\n' if raw.endswith('\n') else '')
        changed.append(identity)
    updated, after = _compile_snapshot(''.join(lines), snapshot['source_name'])
    if not equal(_graph_structure(before), _graph_structure(after)):
        raise ValueError('operation patch changed program structure')
    new = {n['node_id']: n for n in updated['nodes']}
    if old.keys() != new.keys():
        raise ValueError('patch changed stable node identities')
    for identity in old:
        if old[identity]['cir']['outputs'] != new[identity]['cir']['outputs']:
            raise ValueError('patch changed output types')
        if identity not in changed and old[identity] != new[identity]:
            raise ValueError('patch changed an unselected node')
    receipt = _signed({'schema': 'ailig.ai-patch-receipt/0.4', 'before_snapshot_sha256': snapshot['snapshot_sha256'], 'after_snapshot_sha256': updated['snapshot_sha256'], 'patch_sha256': patch['patch_sha256'], 'changed_node_ids': changed, 'read_only': True}, 'receipt_sha256')
    return {'snapshot': updated, 'receipt': receipt}


def repair(snapshot: dict, candidates: list[dict], allowed_node_ids: list[str]) -> dict:
    validate_snapshot(snapshot)
    _scope(allowed_node_ids)
    if not isinstance(candidates, list) or len(candidates) > 8:
        raise ValueError('repair candidate limit is eight')
    attempts = []
    for patch in candidates:
        try:
            result = apply(snapshot, patch, allowed_node_ids)
            attempts.append({'candidate_sha256': canonical_hash(patch), 'status': 'accepted'})
            return {'status': 'structurally-valid', 'attempts': attempts, 'result': result}
        except (ValueError, TypeError, KeyError):
            attempts.append({'candidate_sha256': canonical_hash(patch), 'status': 'rejected', 'diagnostic': {'code': 'patch-rejected', 'message': 'candidate failed structural or scope validation'}})
    return {'status': 'abstained', 'attempts': attempts}


def repair_with_examples(snapshot: dict, candidates: list[dict], allowed_node_ids: list[str],
                         examples: list[dict]) -> dict:
    """Opt-in bounded pure evaluation. The caller supplies trusted I/O examples, never code."""
    from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
    from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
    from ailig.validator import canonical_bytes

    validate_snapshot(snapshot)
    _scope(allowed_node_ids)
    if not isinstance(candidates, list) or len(candidates) > 8:
        raise ValueError('repair candidate limit is eight')
    if not isinstance(examples, list) or not 1 <= len(examples) <= 16:
        raise ValueError('expected one to sixteen behavioral examples')
    for example in examples:
        _exact(example, {'entrypoint', 'arguments', 'expected'})
        _exact(example['expected'], {'type_sha256', 'value'})
        if not isinstance(example['entrypoint'], str) or not isinstance(example['arguments'], list):
            raise ValueError('invalid behavioral example')
    if len(canonical_bytes(examples)) > MAX_SOURCE_BYTES:
        raise ValueError('behavioral examples exceed 64 KiB')
    limits = build_structured_linked_execution_limits_0_3(16, 1024, 2048, 65536, 262144)
    report = {'examples_sha256': canonical_hash(examples), 'limits': limits, 'attempts': []}
    for candidate in candidates:
        attempt = repair(snapshot, [candidate], allowed_node_ids)
        row = attempt['attempts'][0]
        report['attempts'].append(row)
        if attempt['status'] == 'abstained':
            continue
        result = attempt['result']
        module = compile_g_structured_0_3(result['snapshot']['source'])[2]
        row['outcomes'] = []
        for example in examples:
            outcome = execute_structured_linked_module_outcome_0_3(
                module, example['entrypoint'], example['arguments'], limits)
            row['outcomes'].append(outcome['outcome_sha256'])
            if (outcome['status'] != 'succeeded' or
                    canonical_bytes(outcome['receipt']['result']) != canonical_bytes(example['expected'])):
                row['status'] = 'example-failed'
                break
        else:
            return {**report, 'status': 'examples-passed', 'result': result}
    return {**report, 'status': 'abstained'}
