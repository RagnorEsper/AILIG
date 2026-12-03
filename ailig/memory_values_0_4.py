"""Typed memory-context values; serialized IDs alone never establish authority."""
from copy import deepcopy
from ailig import physical_layout_0_4 as physical
from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.validator import canonical_bytes
from ailig.memory_json_0_4 import bounded


def contains_handle(node):
    if not isinstance(node,dict):return False
    if node.get('kind') in ('reference','pointer','slice'):return True
    return any(contains_handle(value) if isinstance(value,dict) else
               any(contains_handle(item) for item in value) if isinstance(value,list) else False
               for value in node.values())


def handles(node,value):
    """Collect only typed handle positions; ordinary records can use id/address."""
    kind=node['kind']
    if kind in ('reference','pointer'):return [value]
    if kind=='slice':return [value['pointer']]
    if kind=='array':return [h for item in value for h in handles(node['element'],item)]
    if kind=='record':return [h for field in node['fields'] for h in handles(field['type'],value[field['name']])]
    if kind=='tuple':return [h for child,item in zip(node['elements'],value,strict=True) for h in handles(child,item)]
    if kind=='option':return [] if value['case']=='none' else handles(node['value'],value['value'])
    if kind=='result':return handles(node[value['case']],value['value'])
    if kind=='variant':return handles(next(c['type'] for c in node['cases'] if c['name']==value['case']),value['value'])
    return []


def map_handles(node,value,transform,*,typed=False):
    kind=node['kind']
    if kind in ('reference','pointer'):return transform(node,value) if typed else transform(value)
    if kind=='slice':return {'pointer':transform(node,value['pointer']) if typed else transform(value['pointer']),'length':value['length']}
    if kind=='array':return [map_handles(node['element'],v,transform,typed=typed) for v in value]
    if kind=='record':return {f['name']:map_handles(f['type'],value[f['name']],transform,typed=typed) for f in node['fields']}
    if kind=='tuple':return [map_handles(t,v,transform,typed=typed) for t,v in zip(node['elements'],value,strict=True)]
    if kind in ('variant','option','result'):
        case=value['case']
        if kind=='option' and case=='none':return {'case':'none'}
        child=node['value'] if kind=='option' else node[case] if kind=='result' else next(c['type'] for c in node['cases'] if c['name']==case)
        return {'case':case,'value':map_handles(child,value['value'],transform,typed=typed)}
    return deepcopy(value)


def validate(node,value,context=None,*,literal=False,pointer_bits=64,allow_null=False):
    bounded(value,1048576)
    count=0
    def check(node,value,depth=0):
        nonlocal count
        count+=1
        if count>131072 or depth>64:physical.fail('memory value exceeds structural budget')
        kind=node['kind']
        if kind=='primitive' and node['name']=='unit':
            if value is not None:physical.fail('unit value must be null')
        elif kind=='primitive' and node['name']=='address':
            if type(value) is not int or not 0<=value<2**pointer_bits:physical.fail('address exceeds target width')
        elif kind in ('reference','pointer'):
            if literal:
                if kind=='pointer' and allow_null and isinstance(value,dict) and set(value)=={'null'} and value['null'] is True:return
                physical.fail('reference/pointer literals are not authority')
            if context is None:physical.fail('memory handle requires execution context')
            context.check_handle(node,value)
        elif kind=='slice':
            if literal:physical.fail('slice literals are not authority')
            if not isinstance(value,dict) or set(value)!={'pointer','length'} or context is None:physical.fail('slice requires pointer/length and execution context')
            context.check_handle(node,value['pointer'],value['length'])
        elif kind=='array':
            if not isinstance(value,list) or len(value)!=node['length']:physical.fail('array value length differs')
            for item in value:check(node['element'],item,depth+1)
        elif kind=='record':
            if not isinstance(value,dict) or set(value)!={f['name'] for f in node['fields']}:physical.fail('record value members differ')
            for field in node['fields']:check(field['type'],value[field['name']],depth+1)
        elif kind=='tuple':
            if not isinstance(value,list) or len(value)!=len(node['elements']):physical.fail('tuple value length differs')
            for child,item in zip(node['elements'],value,strict=True):check(child,item,depth+1)
        elif kind in ('variant','option','result'):
            if not isinstance(value,dict) or not isinstance(value.get('case'),str):physical.fail('tagged value required')
            case=value['case'];none=kind=='option' and case=='none'
            if set(value)!=({'case'} if none else {'case','value'}):physical.fail('tagged value members differ')
            if kind=='option':
                if case not in ('none','some'):physical.fail('invalid option case')
                child=node['value']
            elif kind=='result':
                if case not in ('ok','error'):physical.fail('invalid result case')
                child=node[case]
            else:
                entry=next((c for c in node['cases'] if c['name']==case),None)
                if entry is None:physical.fail('invalid variant case')
                child=entry['type']
            if not none:check(child,value['value'],depth+1)
        else:validate_typed_runtime_value_0_3(value,node)
    check(node,value)
    return value
