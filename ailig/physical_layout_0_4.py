"""Explicit bounded physical data layouts; not a native calling convention."""
from copy import deepcopy
from ailig.memory_json_0_4 import equal as json_equal
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.validator import ValidationError, canonical_bytes, canonical_hash

MAX_SIZE = 1048576


def fail(message):
    raise ValidationError('$.layout', message)


def target_contract(target):
    if not isinstance(target, dict) or set(target) != {'pointer_bits', 'endianness', 'maximum_alignment'}:
        fail('target members differ')
    if type(target['pointer_bits']) is not int or target['pointer_bits'] not in (32, 64):
        fail('pointer width must be 32 or 64')
    if target['endianness'] not in ('little', 'big'):
        fail('unsupported endianness')
    alignment = target['maximum_alignment']
    if type(alignment) is not int or alignment not in (1, 2, 4, 8, 16):
        fail('maximum alignment must be a power of two through 16')
    return target


def build(request):
    if not isinstance(request, dict) or set(request) != {'profile', 'target', 'type', 'representation'}:
        fail('layout request members differ')
    target = target_contract(request['target'])
    if request['profile'] not in ('pure', 'hosted', 'systems', 'freestanding'):
        fail('invalid layout profile')
    representation = request['representation']
    if representation not in ('native', 'packed'):
        fail('unsupported physical representation')
    if representation == 'packed' and request['profile'] not in ('systems', 'freestanding'):
        fail('packed layout requires a systems profile')
    # Preflight before descriptor hashing/recursive validation, including host cycles.
    count = 0
    def preflight(value, depth=0):
        nonlocal count
        count += 1
        if depth > 64 or count > 8192:
            fail('type structure exceeds physical layout policy')
        if isinstance(value, dict):
            for child in value.values(): preflight(child, depth+1)
        elif isinstance(value, list):
            for child in value: preflight(child, depth+1)
    preflight(request['type'])
    descriptor = build_language_type_descriptor_0_3(request['profile'], request['type'])
    word = target['pointer_bits']//8
    maximum_alignment = target['maximum_alignment']
    packed = representation == 'packed'

    def bounded(value):
        if value > MAX_SIZE: fail('layout size exceeds 1 MiB')
        return value

    def align(value, alignment):
        return bounded((value+alignment-1)//alignment*alignment)

    def scalar(kind, size, alignment):
        return {'kind': kind, 'size_bytes': bounded(size),
                'alignment': 1 if packed else min(alignment, maximum_alignment)}

    def node(value, depth=0):
        if depth > 32: fail('layout nesting exceeds 32')
        kind = value['kind']
        if kind=='graph-ref':return scalar(kind,4,4)
        if kind=='graph':
            from ailig.recursive_graph_0_4 import view_type
            child=node(view_type(value),depth+1);alignment=max(child['alignment'],1 if packed else min(4,maximum_alignment))
            payload=align(4,alignment);stride=align(child['size_bytes'],child['alignment'])
            return {**scalar(kind,align(bounded(payload+stride*value['capacity']),alignment),alignment),
                    'length_bytes':4,'capacity':value['capacity'],'payload_offset_bytes':payload,'stride_bytes':stride,'element':child}
        if kind == 'primitive':
            name = value['name']
            if name == 'unit': size = 0
            elif name == 'bool': size = 1
            elif name == 'char': size = 4
            elif name == 'address': size = word
            else: size = int(name[1:])//8
            return scalar(kind, size, max(1, size))
        if kind in ('reference', 'pointer'):
            return scalar(kind, word, word)
        if kind == 'slice':
            return scalar(kind, 2*word, word)
        if kind in ('bytes', 'string'):
            capacity = value['max_bytes' if kind == 'bytes' else 'max_utf8_bytes']
            result = scalar(kind, word+capacity, word)
            result.update(length_bytes=word, capacity_bytes=capacity)
            result['size_bytes'] = align(result['size_bytes'], result['alignment'])
            return result
        if kind == 'array':
            child = node(value['element'], depth+1)
            stride = align(child['size_bytes'], child['alignment'])
            if value['length'] > MAX_SIZE: fail('array count exceeds physical layout policy')
            result = scalar(kind, bounded(stride*value['length']), child['alignment'])
            result.update(stride_bytes=stride, length=value['length'], element=child)
            return result
        if kind in ('record', 'tuple'):
            fields = value['fields'] if kind == 'record' else [
                {'name': str(i), 'type': v} for i, v in enumerate(value['elements'])]
            if len(fields) > 64: fail('too many physical fields')
            offset, alignment, entries = 0, 1, []
            for field in fields:
                child = node(field['type'], depth+1)
                offset = align(offset, child['alignment'])
                entries.append({'name': field['name'], 'offset_bytes': offset, 'layout': child})
                offset = bounded(offset+child['size_bytes'])
                alignment = max(alignment, child['alignment'])
            return {**scalar(kind, align(offset, alignment), alignment), 'fields': entries}
        if kind in ('variant', 'option', 'result'):
            if kind == 'variant': cases = value['cases']
            elif kind == 'option': cases = [
                {'name': 'none', 'type': {'kind':'primitive', 'name':'unit'}},
                {'name': 'some', 'type': value['value']}]
            else: cases = [{'name':'error', 'type':value['error']}, {'name':'ok', 'type':value['ok']}]
            if not 1 <= len(cases) <= 64: fail('physical variant requires 1..64 cases')
            entries = [{'name': c['name'], 'layout': node(c['type'], depth+1)} for c in cases]
            alignment = max(1 if packed else min(4, maximum_alignment),
                            *(c['layout']['alignment'] for c in entries))
            payload = align(4, alignment)
            size = align(bounded(payload+max(c['layout']['size_bytes'] for c in entries)), alignment)
            return {**scalar(kind, size, alignment), 'tag_bytes': 4,
                    'payload_offset_bytes': payload, 'cases': entries}
        fail('type has no physical layout in this contract')

    shape=node(request['type'])
    def slots(shape):
        kind=shape['kind']
        if kind=='graph':cost=1+shape['capacity']*slots(shape['element'])
        elif kind=='array':cost=1+shape['length']*slots(shape['element'])
        elif kind in ('record','tuple'):cost=1+sum(slots(f['layout']) for f in shape['fields'])
        elif kind in ('variant','option','result'):cost=1+max(slots(c['layout']) for c in shape['cases'])
        else:cost=1
        if cost>131072:fail('expanded value slots exceed physical layout policy')
        return cost
    result = {'schema':'ailig.physical-layout/0.4', **deepcopy(request),
              'type_sha256':descriptor['type_sha256'], 'layout':shape, 'value_slots':slots(shape),
              'unsafe_required':packed, 'read_only':True}
    if len(canonical_bytes(result)) > MAX_SIZE: fail('layout artifact exceeds 1 MiB')
    return {**result, 'layout_sha256':canonical_hash(result)}


def validate(value):
    if not isinstance(value, dict) or set(value) != {
        'schema', 'profile', 'target', 'type', 'representation', 'type_sha256',
        'layout', 'value_slots', 'unsafe_required', 'read_only', 'layout_sha256'}:
        fail('layout artifact members differ')
    expected = build({key:value[key] for key in ('profile','target','type','representation')})
    if not json_equal(expected,value): fail('layout artifact differs from derived layout')
    return value
