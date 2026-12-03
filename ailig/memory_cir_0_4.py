"""Versioned structured memory modules. Legacy 0.3 bodies remain fail-closed."""
from copy import deepcopy
from ailig.memory_json_0_4 import bounded
from ailig import memory_operations_0_4 as operations
from ailig import memory_values_0_4 as values
from ailig import physical_layout_0_4 as physical
from ailig.call_graph_0_4 import validate as validate_calls, order
from ailig.indirect_call_0_4 import targets
from ailig.structured_control_flow_0_3 import _validate_structured_body
from ailig.validator import ValidationError,canonical_bytes,canonical_hash,validate_typed_module_interface_0_3


def unsafe_requirement(operation,descriptors):
    op=operation['op']
    if op in ('ptr.load','ptr.store','ptr.to-reference'):return 'memory.pointer-dereference'
    if op in ('ptr.cast','ptr.with-address','ptr.from-address','ref.to-raw','mem.alloc-uninit'):return 'memory.raw-cast'
    if op in ('mem.alloc','mem.free'):
        port=operation['outputs'][0] if op=='mem.alloc' else operation['inputs'][0]
        if descriptors[port['type_sha256']]['kind']=='pointer':return 'memory.raw-cast'
    return None


def _unsafe_flow(body,descriptors):
    blocks={b['name']:b for b in body['blocks']};edges={}
    for name,block in blocks.items():
        t=block['terminator']
        edges[name]=[] if t['kind']=='return' else [t['target']] if t['kind']=='jump' else [t['true_target'],t['false_target']]
    incoming={body['entry_block']:()}
    for name in reversed(order(edges,'$.blocks','memory unsafe flow')):
        stack=list(incoming[name]);block=blocks[name]
        for operation in block['operations']:
            op=operation['op']
            if op=='unsafe.begin':
                if len(stack)>=16:physical.fail('unsafe nesting exceeds policy')
                stack.append((name,operation['id'],tuple(operation['operations'])))
            elif op=='unsafe.end':
                if not stack:physical.fail('unsafe end without begin')
                stack.pop()
            else:
                required=unsafe_requirement(operation,descriptors)
                if required and (not stack or required not in stack[-1][2]):physical.fail('raw operation lacks its lexical unsafe obligation')
        if not edges[name] and stack:physical.fail('unsafe scope remains open at return')
        for target in edges[name]:
            state=tuple(stack)
            if target in incoming and incoming[target]!=state:physical.fail('unsafe scopes differ at control-flow join')
            incoming[target]=state


def validate_body(value):
    bounded(value,8*1048576)
    _validate_structured_body(value,memory=True)
    descriptors={t['type_sha256']:t['type'] for t in value['interface']['types']}
    _unsafe_flow(value,descriptors)
    return value


def build_body(interface,function,entry_block,blocks):
    value={'schema':'ailig.structured-memory-function-body/0.4','interface':interface,'function':function,
           'entry_block':entry_block,'blocks':blocks,'read_only':True}
    bounded(value,8*1048576)
    return validate_body({**value,'body_sha256':canonical_hash(value)})


def _validate(module):
    if not isinstance(module,dict) or set(module)!={'schema','interface','bodies','entrypoints','statics','read_only','memory_module_sha256'}:
        physical.fail('structured memory module members differ')
    if module['schema']!='ailig.structured-memory-module/0.4' or module['read_only'] is not True:physical.fail('unsupported memory module')
    bounded(module,8*1048576)
    interface=module['interface']
    if not isinstance(interface,dict) or interface.get('schema')!='ailig.typed-module-interface/0.3':physical.fail('memory module requires interface 0.3')
    validate_typed_module_interface_0_3(interface)
    if not 1<=len(interface['functions'])<=64 or len(interface['types'])>4096:physical.fail('memory interface exceeds bootstrap policy')
    descriptors={t['type_sha256']:t['type'] for t in interface['types']}
    bodies=module['bodies']
    if not isinstance(bodies,list) or len(bodies)!=len(interface['functions']):physical.fail('memory bodies must cover declarations')
    expected=[f['name'] for f in interface['functions']]
    if [b.get('function') if isinstance(b,dict) else None for b in bodies]!=expected:physical.fail('memory bodies must be canonically ordered')
    exports=[f['name'] for f in interface['functions'] if f['export']]
    entries=module['entrypoints']
    if not isinstance(entries,list) or not entries or any(not isinstance(e,str) for e in entries) or entries!=sorted(set(entries)) or any(e not in exports for e in entries):physical.fail('invalid memory entrypoints')
    statics=module['statics']
    if not isinstance(statics,list) or len(statics)>64:physical.fail('too many static objects')
    names=[]
    for static in statics:
        if not isinstance(static,dict) or set(static)!={'name','region','type_sha256','value'}:physical.fail('static object members differ')
        if not operations.identifier(static['name']) or not operations.identifier(static['region']):physical.fail('invalid static identity/region')
        identity=static['type_sha256']
        if not isinstance(identity,str) or identity not in descriptors:physical.fail('unknown static type')
        values.validate(descriptors[identity],static['value'],literal=True,allow_null=True);names.append(static['name'])
    if names!=sorted(set(names)):physical.fail('static names must be unique and sorted')
    static_table={s['name']:s for s in statics}
    edges={name:set() for name in expected};block_count=operation_count=0
    for body in bodies:
        if canonical_bytes(body.get('interface'))!=canonical_bytes(interface):physical.fail('memory body interface differs')
        signature=descriptors[next(f['type_sha256'] for f in interface['functions'] if f['name']==body['function'])]
        if len(signature['parameters'])>64:physical.fail('too many function parameters')
        if 'memory.unsafe' in signature['effects'] and 'memory' not in signature['effects']:physical.fail('unsafe memory effect requires memory effect')
        validate_body(body)
        block_count+=len(body['blocks'])
        for block in body['blocks']:
            operation_count+=len(block['operations'])
            for operation in block['operations']:
                op=operation['op']
                if op in ('call.pure','call.memory'):edges[body['function']].add(operation['callee'])
                elif op=='call.table':edges[body['function']].update(targets(operation))
                elif op=='mem.static':
                    static=static_table.get(operation['static'])
                    out=descriptors[operation['outputs'][0]['type_sha256']]
                    if static is None or out['region']!=static['region'] or out['target']!=descriptors[static['type_sha256']]:physical.fail('static reference type differs from declaration')
    if block_count>4096 or operation_count>10000:physical.fail('memory code exceeds bootstrap policy')
    validate_calls(edges)
    expected_hash=canonical_hash({k:v for k,v in module.items() if k!='memory_module_sha256'})
    if module['memory_module_sha256']!=expected_hash:physical.fail('memory module identity differs')
    return module


def validate(module):
    try:return _validate(module)
    except ValidationError:raise
    except (TypeError,KeyError,IndexError,ValueError,RecursionError,OverflowError) as error:
        raise ValidationError('$.memory_module','malformed structured memory module') from error


def build(interface,bodies,entrypoints,statics=()):
    value={'schema':'ailig.structured-memory-module/0.4','interface':deepcopy(interface),
           'bodies':deepcopy(bodies),'entrypoints':list(entrypoints),'statics':list(statics),'read_only':True}
    bounded(value,8*1048576)
    return validate({**value,'memory_module_sha256':canonical_hash(value)})
