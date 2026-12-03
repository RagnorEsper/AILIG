"""Bounded conformance driver for the provenance context, not source admission."""
from copy import deepcopy
from ailig.memory_json_0_4 import bounded,equal
from ailig.provenance_memory_0_4 import Memory
from ailig import physical_layout_0_4 as physical
from ailig.validator import canonical_bytes, canonical_hash


def execute(request):
    bounded(request,8*1048576)
    if not isinstance(request,dict) or set(request)!={'memory','capabilities','events'}:physical.fail('trace request members differ')
    events=request['events']
    if not isinstance(events,list) or not 1<=len(events)<=1000:physical.fail('trace requires 1..1000 events')
    memory=Memory(request['memory'],request['capabilities']);values={};value_bytes=0
    def handle(name):
        if not isinstance(name,str) or name not in values:physical.fail('unknown handle register')
        return values[name]
    fields={
        'allocate':('name','region','type','value','initialized','capability','representation','result'),
        'borrow':('allocation','access','result'),'read':('type','handle','result'),
        'write':('type','handle','value'),'write-register':('type','handle','value_register'),
        'free':('allocation',),'end-borrow':('handle',),'field':('handle','name','result'),
        'index':('handle','index','length','result'),'reborrow':('handle','access','result'),
        'slice':('handle','start','length','result'),'slice-index':('slice_register','index','result'),
        'case':('handle','name','result'),
        'raw':('allocation','mutable','result'),'to-raw':('handle','result'),'cast':('handle','type','result'),
        'offset':('handle','delta','result'),'from-address':('type','address','address_space','mutable','result'),
        'unsafe-enter':('operations','obligations'),'unsafe-leave':(),
        'frame-enter':('handles','result'),'frame-leave':('returned',),'drop':('register',),
        'allocate-register':('name','region','type','value_register','capability','representation','result'),
    }
    for event in events:
        if not isinstance(event,dict) or not isinstance(event.get('op'),str) or event['op'] not in fields:physical.fail('unknown trace event')
        op=event['op']
        if set(event)!={'op',*fields[op]}:physical.fail('trace event members differ')
        if 'result' in event:
            name=event['result']
            if not isinstance(name,str) or not name or len(name)>96 or name in values:physical.fail('invalid or duplicate result register')
        if op=='allocate':out=memory.allocate(event['name'],event['region'],event['type'],event['value'],initialized=event['initialized'],capability=event['capability'],representation=event['representation'])
        elif op=='allocate-register':out=memory.allocate(event['name'],event['region'],event['type'],handle(event['value_register']),initialized=True,capability=event['capability'],representation=event['representation'])
        elif op=='borrow':out=memory.borrow(event['allocation'],event['access'])
        elif op=='read':out=memory.read(event['type'],handle(event['handle']))
        elif op in ('write','write-register'):memory.write(event['type'],handle(event['handle']),event['value'] if op=='write' else handle(event['value_register']))
        elif op=='free':memory.free(event['allocation'])
        elif op=='end-borrow':memory.end_borrow(handle(event['handle']))
        elif op=='field':out=memory.field(handle(event['handle']),event['name'])
        elif op=='index':out=memory.index(handle(event['handle']),event['index'],event['length'])
        elif op=='reborrow':out=memory.reborrow(handle(event['handle']),event['access'])
        elif op=='slice':out=memory.make_slice(handle(event['handle']),event['start'],event['length'])
        elif op=='slice-index':out=memory.slice_index(handle(event['slice_register']),event['index'])
        elif op=='case':out=memory.case(handle(event['handle']),event['name'])
        elif op=='raw':out=memory.raw(event['allocation'],event['mutable'])
        elif op=='to-raw':out=memory.to_raw(handle(event['handle']))
        elif op=='cast':out=memory.cast(handle(event['handle']),event['type'])
        elif op=='offset':
            delta=event['delta'];value=handle(event['handle'])
            if type(delta) is not int or not -(2**63)<=delta<2**63:physical.fail('invalid pointer byte delta')
            claim=memory._claim(value)
            out=memory.with_address(value,claim['address']+delta)
        elif op=='from-address':out=memory.from_address(event['type'],event['address'],event['address_space'],event['mutable'])
        elif op=='unsafe-enter':memory.enter_unsafe(event['operations'],event['obligations'])
        elif op=='unsafe-leave':memory.leave_unsafe()
        elif op=='frame-enter':
            if not isinstance(event['handles'],list):physical.fail('frame handles must be an array')
            out=memory.enter_frame([handle(name) for name in event['handles']])
        elif op=='frame-leave':
            if not isinstance(event['returned'],list):physical.fail('returned handles must be an array')
            memory.leave_frame([handle(name) for name in event['returned']])
        elif op=='drop':
            value=handle(event['register']);value_bytes-=len(canonical_bytes(value));del values[event['register']]
        if 'result' in event:
            size=len(canonical_bytes(out))
            if value_bytes+size>1048576:physical.fail('trace register values exceed 1 MiB')
            values[event['result']]=deepcopy(out);value_bytes+=size
    result={'schema':'ailig.provenance-memory-receipt/0.4','memory_sha256':memory.model['memory_sha256'],'trace_sha256':canonical_hash(request),
        'state':memory.snapshot(),'values':[{'name':name,'value':value} for name,value in sorted(values.items())],'read_only':True}
    return {**result,'receipt_sha256':canonical_hash(result)}


def validate_receipt(receipt,request):
    expected=execute(request)
    if not equal(expected,receipt):physical.fail('provenance receipt differs from replay')
    return receipt
