"""Typed structured memory operation signatures, separate from legacy admission."""
import re
from ailig.memory_model_0_3 import MEMORY_UNSAFE_OPERATIONS_0_3
from ailig.validator import canonical_bytes

ATOMIC_FETCH_OPERATIONS = {
    "atomic.fetch-add": "add.wrapping",
    "atomic.fetch-sub": "sub.wrapping",
    "atomic.fetch-and": "and",
    "atomic.fetch-or": "or",
    "atomic.fetch-xor": "xor",
}

COMPARE_EXCHANGE_FAILURE_ORDERS = {
    "relaxed": ("relaxed",),
    "acquire": ("relaxed", "acquire"),
    "release": ("relaxed",),
    "acq_rel": ("relaxed", "acquire"),
    "seq_cst": ("relaxed", "acquire", "seq_cst"),
}

ATOMIC_CELL_ORDERS = {
    "atomic.compare-exchange": tuple(COMPARE_EXCHANGE_FAILURE_ORDERS),
    "atomic.load": ("relaxed", "acquire", "seq_cst"),
    "atomic.store": ("relaxed", "release", "seq_cst"),
    "atomic.exchange": ("relaxed", "acquire", "release", "acq_rel", "seq_cst"),
    **{
        opcode: ("relaxed", "acquire", "release", "acq_rel", "seq_cst")
        for opcode in ATOMIC_FETCH_OPERATIONS
    },
}

OPERATIONS=frozenset({
    'const.value','const.unit','atomic.fence','const.address','addr.from-u64','addr.to-u64',
    'mem.alloc','mem.alloc-uninit','mem.free','mem.static',
    'ref.load','ref.store','ref.end','ref.field','ref.index','ref.case','ref.reborrow','ref.to-raw',
    'ptr.to-reference','ptr.null','ptr.borrow','ptr.load','ptr.store','ptr.cast','ptr.with-address','ptr.from-address','ptr.address',
    'slice.from-array','slice.index','slice.length','unsafe.begin','unsafe.end','call.memory',
}) | frozenset(ATOMIC_CELL_ORDERS)
EXTRA={
    'atomic.fence':{'order'},
    **{opcode: {'order'} for opcode in ATOMIC_CELL_ORDERS},
    'atomic.compare-exchange':{'order','failure_order'},
    'mem.alloc':{'region','capability','storage','representation'},
    'mem.alloc-uninit':{'region','capability','storage','representation'},
    'mem.static':{'static'},'ref.field':{'selector'},'ref.case':{'selector'},
    'unsafe.begin':{'operations','obligations'},'call.memory':{'callee','ownership'},
}
UNIT={'kind':'primitive','name':'unit'}
U64={'kind':'primitive','name':'u64'}
ADDRESS={'kind':'primitive','name':'address'}
IDENTIFIER=re.compile(r'[a-z][a-z0-9._-]{0,95}')


def identifier(value):return isinstance(value,str) and IDENTIFIER.fullmatch(value) is not None


def signature(operation,interface,descriptors,function_name):
    op=operation['op'];ports=operation['inputs'];outputs=operation['outputs']
    if len(outputs)!=1 or outputs[0]['name']!='value':return False
    out=descriptors[outputs[0]['type_sha256']]
    names=[p['name'] for p in ports];ins=[descriptors[p['type_sha256']] for p in ports]
    required=[];valid=False;profile=interface['profile']
    def ref(node):return node.get('kind')=='reference'
    def ptr(node):return node.get('kind')=='pointer'
    def same_reference(parent,child,target):
        return ref(parent) and ref(child) and child['region']==parent['region'] and child['access']==parent['access'] and child['target']==target
    if op=='const.value':valid=names==['literal'] and len(ins)==1 and ins[0]==out and 'literal' in ports[0]
    elif op=='const.unit':valid=not names and out==UNIT
    elif op=='atomic.fence':
        valid=not names and out==UNIT and profile in ('systems','freestanding') and operation['order'] in ('acquire','release','acq_rel','seq_cst')
        required=['synchronization']
    elif op=='atomic.compare-exchange':
        order = operation['order']
        failures = COMPARE_EXCHANGE_FAILURE_ORDERS.get(order, ()) if isinstance(order, str) else ()
        valid=(profile in ('systems','freestanding') and names==['expected','reference','value']
               and ins[0]==ins[2]==out==U64 and ref(ins[1]) and ins[1]['access']=='unique'
               and ins[1]['target']==U64 and 'source' in ports[1]
               and operation['failure_order'] in failures)
        required=['memory','synchronization']
    elif op in ATOMIC_CELL_ORDERS:
        load = op == 'atomic.load'
        valid=(profile in ('systems','freestanding')
               and names==(['reference'] if load else ['reference','value'])
               and ref(ins[0]) and ins[0]['access']=='unique' and ins[0]['target']==U64
               and (load or ins[1]==U64) and out==(UNIT if op=='atomic.store' else U64)
               and 'source' in ports[0] and operation['order'] in ATOMIC_CELL_ORDERS[op])
        required=['memory','synchronization']
    elif op=='const.address':
        valid=names==['literal'] and ins==[ADDRESS] and out==ADDRESS and type(ports[0].get('literal')) is int and 0<=ports[0]['literal']<2**64
    elif op=='addr.from-u64':valid=names==['value'] and ins==[U64] and out==ADDRESS
    elif op=='addr.to-u64':valid=names==['value'] and ins==[ADDRESS] and out==U64
    elif op in ('mem.alloc','mem.alloc-uninit'):
        region=operation['region'];storage=operation['storage'];cap=operation['capability'];representation=operation['representation']
        valid=identifier(region) and storage in ('stack','heap') and representation in ('native','packed')
        valid=valid and (cap is None if storage=='stack' else identifier(cap))
        if op=='mem.alloc':
            valid=valid and names==['value'] and (ref(out) or ptr(out))
            if valid:valid=ins==[out['target']]
        else:valid=valid and not names and ptr(out)
        if ref(out):valid=valid and out['region']==region and out['access']=='unique' and representation=='native'
        elif ptr(out):valid=valid and out['mutable']
        else:valid=False
        required=['memory','memory.unsafe'] if ptr(out) or op=='mem.alloc-uninit' else ['memory']
    elif op=='mem.free':
        valid=names==['value'] and len(ins)==1 and out==UNIT and (
            ref(ins[0]) and ins[0]['access']=='unique' or ptr(ins[0]))
        required=['memory','memory.unsafe'] if ins and ptr(ins[0]) else ['memory']
    elif op=='mem.static':
        valid=not names and ref(out) and identifier(operation['static'])
        required=['memory'] if ref(out) and out['access']=='unique' else []
    elif op=='ref.load':
        valid=names==['reference'] and len(ins)==1 and ref(ins[0]) and out==ins[0]['target']
        required=[] if valid and ins[0]['access']=='shared' else ['memory']
    elif op=='ref.store':
        valid=names==['reference','value'] and len(ins)==2 and ref(ins[0]) and ins[0]['access']=='unique' and ins[0]['target']==ins[1] and out==UNIT
        required=['memory']
    elif op=='ref.end':valid=names==['reference'] and len(ins)==1 and ref(ins[0]) and out==UNIT;required=['memory']
    elif op in ('ref.field','ref.case'):
        valid=names==['reference'] and len(ins)==1 and ref(ins[0]) and ref(out)
        if valid:
            parent=ins[0];node=parent['target'];selector=operation['selector'];target=None
            if op=='ref.field' and node['kind']=='record':target=next((f['type'] for f in node['fields'] if f['name']==selector),None)
            elif op=='ref.field' and node['kind']=='tuple' and type(selector) is int and 0<=selector<len(node['elements']):target=node['elements'][selector]
            elif op=='ref.case' and node['kind']=='variant':target=next((c['type'] for c in node['cases'] if c['name']==selector),None)
            elif op=='ref.case' and node['kind']=='option' and selector in ('none','some'):target=UNIT if selector=='none' else node['value']
            elif op=='ref.case' and node['kind']=='result' and selector in ('ok','error'):target=node[selector]
            valid=target is not None and same_reference(parent,out,target)
            if op=='ref.case' and parent['access']=='unique':required=['memory']
    elif op=='ref.index':
        valid=names==['index','reference'] and len(ins)==2 and ins[0]==U64 and ref(ins[1]) and ins[1]['target']['kind']=='array'
        if valid:
            array=ins[1]['target'];valid=same_reference(ins[1],out,array['element'])
            if 'literal' in ports[0] and type(ports[0]['literal']) is int and ports[0]['literal']>=array['length']:valid=False
    elif op=='ref.reborrow':
        valid=names==['reference'] and len(ins)==1 and ref(ins[0]) and ref(out) and ins[0]['region']==out['region'] and ins[0]['target']==out['target'] and (ins[0]['access']=='unique' or out['access']=='shared')
        required=['memory']
    elif op=='ref.to-raw':
        valid=names==['reference'] and len(ins)==1 and ref(ins[0]) and ptr(out) and out['target']==ins[0]['target'] and (not out['mutable'] or ins[0]['access']=='unique')
        required=['memory','memory.unsafe']
    elif op=='ptr.to-reference':
        valid=names==['pointer'] and len(ins)==1 and ptr(ins[0]) and ref(out) and out['target']==ins[0]['target'] and (out['access']=='shared' or ins[0]['mutable'])
        required=['memory','memory.unsafe']
    elif op=='ptr.null':valid=not names and ptr(out)
    elif op=='ptr.borrow':valid=names==['pointer'] and len(ins)==1 and ptr(ins[0]) and out==ins[0]
    elif op in ('ptr.load','ptr.store'):
        valid=names==(['pointer'] if op=='ptr.load' else ['pointer','value']) and len(ins)==(1 if op=='ptr.load' else 2) and ptr(ins[0])
        if valid:valid=out==ins[0]['target'] if op=='ptr.load' else ins[0]['mutable'] and out==UNIT and ins[1]==ins[0]['target']
        required=['memory','memory.unsafe']
    elif op=='ptr.cast':
        valid=names==['pointer'] and len(ins)==1 and ptr(ins[0]) and ptr(out) and ins[0]['address_space']==out['address_space'] and (not out['mutable'] or ins[0]['mutable'])
        required=['memory','memory.unsafe']
    elif op=='ptr.with-address':valid=names==['address','pointer'] and len(ins)==2 and ins[0]==ADDRESS and ptr(ins[1]) and out==ins[1];required=['memory','memory.unsafe']
    elif op=='ptr.from-address':valid=names==['address'] and ins==[ADDRESS] and ptr(out);required=['memory','memory.unsafe']
    elif op=='ptr.address':valid=names==['pointer'] and len(ins)==1 and ptr(ins[0]) and out==ADDRESS
    elif op=='slice.from-array':
        valid=names==['length','reference','start'] and len(ins)==3 and ins[0]==U64 and ins[2]==U64 and ref(ins[1]) and ins[1]['target']['kind']=='array' and out=={'kind':'slice','element':ins[1]['target']['element']}
    elif op=='slice.index':valid=names==['index','slice'] and len(ins)==2 and ins[0]==U64 and ins[1]['kind']=='slice' and ref(out) and out['target']==ins[1]['element'];required=['memory']
    elif op=='slice.length':valid=names==['slice'] and len(ins)==1 and ins[0]['kind']=='slice' and out==U64
    elif op in ('unsafe.begin','unsafe.end'):
        valid=not names and out==UNIT;required=['memory','memory.unsafe']
        if op=='unsafe.begin':
            operations=operation['operations'];obligations=operation['obligations']
            valid=valid and isinstance(operations,list) and 1<=len(operations)<=5 and all(isinstance(o,str) and o in MEMORY_UNSAFE_OPERATIONS_0_3 for o in operations) and operations==sorted(set(operations))
            valid=valid and isinstance(obligations,list) and 1<=len(obligations)<=16 and all(isinstance(s,str) and 1<=len(s)<=256 for s in obligations)
    elif op=='call.memory':
        callee=operation['callee'];declaration=next((f for f in interface['functions'] if f['name']==callee),None)
        if declaration is not None:
            signature=descriptors[declaration['type_sha256']];required=signature['effects']
            valid=operation['ownership'] in ('borrow','move') and callee!=function_name and signature['abi']=='ailig' and bool(required) and names==[f'arg{i:04d}' for i in range(len(signature['parameters']))] and ins==signature['parameters'] and out==signature['result']
    if 'memory.unsafe' in required and profile not in ('systems','freestanding'):return False
    if profile=='pure' and required:return False
    caller=next(f for f in interface['functions'] if f['name']==function_name)
    effects=descriptors[caller['type_sha256']]['effects']
    return bool(valid and operation['effects']==required and all(effect in effects for effect in required))
