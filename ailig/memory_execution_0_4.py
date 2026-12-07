"""Explicit memory execution adapter for versioned structured CIR."""
from copy import deepcopy
from ailig.memory_json_0_4 import bounded
from ailig import memory_cir_0_4 as cir, memory_values_0_4 as values
from ailig import memory_operations_0_4 as operations, physical_layout_0_4 as physical
from ailig.provenance_memory_0_4 import Memory
from ailig.systems_integer_0_4 import evaluate as evaluate_integer
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.structured_linked_executor_0_3 import semantic_runtime_width_0_3
from ailig.validator import ValidationError,canonical_bytes,canonical_hash


def runtime_width(node,word):
    kind=node['kind']
    if kind in ('reference','pointer'):return word
    if kind=='slice':return 2*word
    if kind=='primitive' and node['name']=='unit':return 0
    if kind=='primitive' and node['name']=='address':return word
    if kind=='array':size=node['length']*runtime_width(node['element'],word)
    elif kind=='record':size=sum(runtime_width(f['type'],word) for f in node['fields'])
    elif kind=='tuple':size=sum(runtime_width(t,word) for t in node['elements'])
    elif kind=='option':size=1+runtime_width(node['value'],word)
    elif kind=='result':size=1+max(runtime_width(node['ok'],word),runtime_width(node['error'],word))
    elif kind=='variant':size=1+max((runtime_width(c['type'],word) for c in node['cases']),default=0)
    else:size=semantic_runtime_width_0_3(node)
    if not 0<=size<=1048576:physical.fail('memory runtime type width exceeds 1 MiB')
    return size


def _validate_program(program):
    if not isinstance(program,dict) or set(program)!={'schema','module','memory','capabilities','entrypoint','arguments','limits','read_only','program_sha256'}:
        physical.fail('structured memory program members differ')
    if program['schema']!='ailig.structured-memory-program/0.4' or program['read_only'] is not True:physical.fail('unsupported structured memory program')
    bounded(program,16*1048576)
    module=cir.validate(program['module']);memory=Memory(program['memory'],program['capabilities'])
    if module['interface']['profile']!=memory.profile:physical.fail('module and memory profiles differ')
    if not isinstance(program['entrypoint'],str) or program['entrypoint'] not in module['entrypoints']:physical.fail('memory entrypoint is not exported')
    limits=validate_structured_linked_execution_limits_0_3(program['limits'])
    maxima={'max_call_depth':64,'max_operations':10000,'max_trace_entries':10000,'max_argument_bytes':65536,'max_live_value_bytes':1048576}
    if any(limits[k]>v for k,v in maxima.items()):physical.fail('memory execution limits exceed bootstrap policy')
    if limits['max_trace_entries']*limits['max_live_value_bytes']>8*1048576:physical.fail('memory trace/live product exceeds policy')
    arguments=program['arguments']
    if not isinstance(arguments,list) or len(arguments)>64 or len(canonical_bytes(arguments))>65536:physical.fail('memory arguments exceed policy')
    descriptors={t['type_sha256']:t['type'] for t in module['interface']['types']}
    pending=list(descriptors.values())
    while pending:
        node=pending.pop()
        if isinstance(node,dict):
            if node.get('kind')=='reference' and node['region'] not in memory.regions:physical.fail('reference region not supplied by memory model')
            if node.get('kind')=='pointer' and node['address_space'] not in ('ram','device'):physical.fail('pointer address space unavailable')
            pending.extend(node.values())
        elif isinstance(node,list):pending.extend(node)
    for node in descriptors.values():
        if node['kind']!='function':runtime_width(node,memory.target['pointer_bits']//8)
        if node['kind']=='reference' and node['region'] not in memory.regions:physical.fail('reference region not supplied by memory model')
        if node['kind']=='pointer' and node['address_space'] not in ('ram','device'):physical.fail('pointer address space unavailable in this memory model')
    body=next(b for b in module['bodies'] if b['function']==program['entrypoint'])
    params=next(b for b in body['blocks'] if b['name']==body['entry_block'])['parameters']
    if len(params)!=len(arguments):physical.fail('memory argument count differs')
    for parameter,argument in zip(params,arguments,strict=True):
        if not isinstance(argument,dict) or set(argument)!={'type_sha256','value'} or argument['type_sha256']!=parameter['type_sha256']:physical.fail('memory argument type differs')
        values.validate(descriptors[argument['type_sha256']],argument['value'],literal=True,allow_null=True,pointer_bits=memory.target['pointer_bits'])
    for static in module['statics']:
        policy=memory.regions.get(static['region'])
        if policy is None or policy['storage']!='static':physical.fail('static data requires an explicit static region')
        memory.layout(descriptors[static['type_sha256']])
        values.validate(descriptors[static['type_sha256']],static['value'],literal=True,allow_null=True,pointer_bits=memory.target['pointer_bits'])
    for body in module['bodies']:
        for block in body['blocks']:
            for op in block['operations']:
                for port in op['inputs']:
                    if 'literal' in port:values.validate(descriptors[port['type_sha256']],port['literal'],literal=True,allow_null=op['op']=='const.value',pointer_bits=memory.target['pointer_bits'])
                if op['op']=='unsafe.begin' and any(o not in memory.model['unsafe_operations'] for o in op['operations']):physical.fail('unsafe requirement not supplied by memory model')
                if op['op'] in ('mem.alloc','mem.alloc-uninit'):
                    policy=memory.regions.get(op['region'])
                    if policy is None or policy['storage']!=op['storage']:physical.fail('allocation storage differs from region contract')
                    if op['storage']=='heap' and op['capability'] not in memory.capabilities:physical.fail('allocation capability not supplied')
                    out=descriptors[op['outputs'][0]['type_sha256']]
                    memory.layout(out['target'],op['representation'])
                    if out['kind']=='pointer' and out['address_space']!='ram':physical.fail('stack/heap allocation requires RAM address space')
    if program['program_sha256']!=canonical_hash({k:v for k,v in program.items() if k!='program_sha256'}):physical.fail('memory program identity differs')
    return program


def validate_program(program):
    try:return _validate_program(program)
    except ValidationError:raise
    except (KeyError,IndexError,TypeError,ValueError,OverflowError,RecursionError) as error:
        raise ValidationError('$.memory_program','malformed structured memory program') from error


def build_program(module,memory,capabilities,entrypoint,arguments,limits):
    value={'schema':'ailig.structured-memory-program/0.4','module':deepcopy(module),'memory':deepcopy(memory),
           'capabilities':deepcopy(capabilities),'entrypoint':entrypoint,'arguments':deepcopy(arguments),'limits':deepcopy(limits),'read_only':True}
    bounded(value,16*1048576)
    return validate_program({**value,'program_sha256':canonical_hash(value)})


class Execution:
    def __init__(self,program):
        self.program=validate_program(program);self.module=program['module']
        self.memory=Memory(program['memory'],program['capabilities']);self.counter=0;self.static_names={};self.trace_bytes=0
        self.descriptors={t['type_sha256']:t['type'] for t in self.module['interface']['types']}
        for index,static in enumerate(self.module['statics']):
            name=f's{index:04d}';node=self.descriptors[static['type_sha256']]
            value=self.materialize(node,static['value'])
            self.memory.allocate(name,static['region'],node,value,initialized=True)
            self.static_names[static['name']]=name

    def materialize(self,node,value):
        kind=node['kind']
        if kind=='pointer':return self.memory.null_pointer(node['target'],node['address_space'],node['mutable'])
        if kind=='array':return [self.materialize(node['element'],v) for v in value]
        if kind=='record':return {f['name']:self.materialize(f['type'],value[f['name']]) for f in node['fields']}
        if kind=='tuple':return [self.materialize(t,v) for t,v in zip(node['elements'],value,strict=True)]
        if kind in ('variant','option','result'):
            if kind=='option' and value['case']=='none':return {'case':'none'}
            case=value['case'];child=node['value'] if kind=='option' else node[case] if kind=='result' else next(c['type'] for c in node['cases'] if c['name']==case)
            return {'case':case,'value':self.materialize(child,value['value'])}
        return deepcopy(value)

    def scalar(self,node,value):
        values.validate(node,value,self.memory,pointer_bits=self.memory.target['pointer_bits'])
        return values.map_handles(node,value,lambda t,h:self.memory.readonly_pointer(h) if t['kind']=='pointer' and not t['mutable'] else deepcopy(h),typed=True)

    def literal(self,node,value):return self.materialize(node,value)

    def width(self,node):return runtime_width(node,self.memory.target['pointer_bits']//8)

    def trace_event(self,event):
        self.trace_bytes+=len(canonical_bytes(event))
        if self.trace_bytes>8*1048576:physical.fail('memory execution trace wire budget exhausted')

    def begin_call(self,arguments,ownership='borrow'):
        handles=[h for arg in arguments for h in values.handles(self.descriptors[arg['type_sha256']],arg['value'])]
        self.memory.enter_frame(handles,move_owners=ownership=='move')
        return [{'type_sha256':arg['type_sha256'],'value':values.map_handles(self.descriptors[arg['type_sha256']],arg['value'],
                 self.memory.borrowed_view if ownership=='borrow' else deepcopy)} for arg in arguments]

    def end_call(self,result):
        node=self.descriptors[result['type_sha256']]
        self.scalar(node,result['value'])
        self.memory.leave_frame(values.handles(node,result['value']))

    def operation(self,operation,named):
        op=operation['op'];out=self.descriptors[operation['outputs'][0]['type_sha256']]
        if op=='const.value':return named['literal']
        if op=='const.unit':return None
        # The sequential interpreter records synchronization in the operation trace.
        if op=='atomic.fence':return None
        if op in operations.ATOMIC_CELL_ORDERS:
            reference = named['reference']
            if op=='atomic.store':
                self.memory.write(operations.U64, reference, named['value'])
                return None
            previous = self.memory.read(out, reference)
            if op=='atomic.exchange':
                self.memory.write(out, reference, named['value'])
            elif op=='atomic.compare-exchange' and previous==named['expected']:
                self.memory.write(out, reference, named['value'])
            elif op in operations.ATOMIC_FETCH_OPERATIONS:
                value = evaluate_integer('u64', operations.ATOMIC_FETCH_OPERATIONS[op], previous, named['value'])
                self.memory.write(out, reference, value)
            return previous
        if op=='const.address':return named['literal']
        if op in ('addr.from-u64','addr.to-u64'):return named['value']
        if op in ('mem.alloc','mem.alloc-uninit'):
            name=f'a{self.counter:04d}';self.counter+=1
            self.memory.allocate(name,operation['region'],out['target'],named.get('value'),initialized=op=='mem.alloc',capability=operation['capability'],representation=operation['representation'])
            handle=self.memory.borrow(name,'unique') if out['kind']=='reference' else self.memory.raw(name,True)
            return self.memory.mark_owned(handle)
        if op=='mem.free':self.memory.free_owned(named['value']);return None
        if op=='mem.static':return self.memory.borrow(self.static_names[operation['static']],out['access'])
        if op in ('ref.load','ptr.load'):return self.memory.read(out,named['reference' if op=='ref.load' else 'pointer'])
        if op in ('ref.store','ptr.store'):
            node=self.descriptors[operation['inputs'][1]['type_sha256']]
            self.memory.write(node,named['reference' if op=='ref.store' else 'pointer'],named['value']);return None
        if op=='ref.end':self.memory.end_borrow(named['reference']);return None
        if op=='ref.field':return self.memory.field(named['reference'],str(operation['selector']))
        if op=='ref.case':return self.memory.case(named['reference'],operation['selector'])
        if op=='ref.index':return self.memory.index(named['reference'],named['index'])
        if op=='ref.reborrow':return self.memory.reborrow(named['reference'],out['access'])
        if op=='ref.to-raw':return self.memory.to_raw(named['reference'],mutable=out['mutable'])
        if op=='ptr.to-reference':return self.memory.checked_reference(named['pointer'],out['region'],out['access'])
        if op=='ptr.null':return self.memory.null_pointer(out['target'],out['address_space'],out['mutable'])
        if op=='ptr.borrow':return self.memory.pointer_view(named['pointer'])
        if op=='ptr.cast':return self.memory.cast(named['pointer'],out['target'],mutable=out['mutable'])
        if op=='ptr.with-address':return self.memory.with_address(named['pointer'],named['address'])
        if op=='ptr.from-address':return self.memory.from_address(out['target'],named['address'],out['address_space'],out['mutable'])
        if op=='ptr.address':return named['pointer']['address']
        if op=='slice.from-array':return self.memory.make_slice(named['reference'],named['start'],named['length'])
        if op=='slice.index':return self.memory.slice_index(named['slice'],named['index'])
        if op=='slice.length':return named['slice']['length']
        if op=='unsafe.begin':self.memory.enter_unsafe(operation['operations'],operation['obligations']);return None
        if op=='unsafe.end':self.memory.leave_unsafe();return None
        physical.fail('unknown memory execution operation')

    def finish(self,arguments,result,trace):
        fn=next(f for f in self.module['interface']['functions'] if f['name']==self.program['entrypoint'])
        effects=self.descriptors[fn['type_sha256']]['effects']
        value={'schema':'ailig.structured-memory-execution-receipt/0.4','program_sha256':self.program['program_sha256'],
               'memory_module_sha256':self.module['memory_module_sha256'],'entrypoint':self.program['entrypoint'],
               'arguments':arguments,'result':result,'trace':trace,'effects':effects,'memory_state':self.memory.snapshot(),'read_only':True}
        return {**value,'execution_sha256':canonical_hash(value)}


def execute(program):
    from ailig.structured_linked_executor_0_3 import _execute_structured_linked
    context=Execution(program)
    arguments=[{'type_sha256':arg['type_sha256'],'value':context.materialize(context.descriptors[arg['type_sha256']],arg['value'])} for arg in program['arguments']]
    return _execute_structured_linked(program['module'],program['entrypoint'],arguments,program['limits'],memory_context=context)


def validate_receipt(program,receipt):
    from ailig.memory_json_0_4 import equal
    expected=execute(program)
    if not equal(expected,receipt):physical.fail('memory execution receipt differs from replay')
    return receipt
