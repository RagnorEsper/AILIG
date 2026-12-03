"""Closed, typed indirect-call tables. No native address or ambient lookup."""
from ailig.validator import ValidationError


def targets(operation):
    names=operation.get('callees')
    if (not isinstance(names,list) or not 1<=len(names)<=64
            or any(not isinstance(n,str) for n in names) or names!=sorted(set(names))):
        raise ValidationError('$.callees','indirect targets must be sorted unique names (1..64)')
    return names


def signature(operation,interface,descriptors,function,input_names,input_types,output_names,output_types):
    names=targets(operation)
    if interface['profile'] not in {'pure','hosted','systems','freestanding'} or function in names:return False
    declarations={f['name']:f for f in interface['functions']}
    if any(n not in declarations for n in names):return False
    signatures=[descriptors[declarations[n]['type_sha256']] for n in names]
    sig=signatures[0]
    if any(s!=sig for s in signatures) or sig['effects']!=[] or sig['abi']!='ailig':return False
    return (input_names==[f'arg{i:04d}' for i in range(len(sig['parameters']))]+['selector']
        and [descriptors[t] for t in input_types]==sig['parameters']+[{'kind':'primitive','name':'u32'}]
        and output_names==['value'] and [descriptors[t] for t in output_types]==[sig['result']])


def choose(operation,selector):
    names=targets(operation)
    if type(selector) is not int or not 0<=selector<len(names):
        raise ValidationError('$.execution','indirect selector outside table')
    return names[selector]


def contains(module):
    return any(operation["op"]=="call.table" for body in module["bodies"] for block in body["blocks"] for operation in block["operations"])
