"""Lossless typed memory source projection; never retags a pure-only module.

Each declaration occupies one line. JSON carries canonical types, ports and
operation-specific contracts, while functions/blocks/control flow are statements.
"""
import json
import re
from ailig import memory_cir_0_4 as cir, memory_operations_0_4 as operations
from ailig.source_alias_0_4 import valid_lines
from ailig.memory_json_0_4 import bounded, equal
from ailig.type_system_0_3 import build_language_type_descriptor_0_3 as descriptor
from ailig.typed_module_0_3 import build_typed_module_interface_0_3 as interface
from ailig.validator import ValidationError,canonical_bytes,canonical_hash


def fail(line,message):raise ValidationError(f'$.source.line[{line}]',message)


def _compile(source):
    if not isinstance(source,str) or len(source.encode('utf-8'))>1048576:fail(0,'memory source exceeds 1 MiB')
    if not valid_lines(source):
        fail(0, "expected LF or CRLF statement boundaries")
    lines=[(n,line.strip()) for n,line in enumerate(source.splitlines(),1) if line.strip() and not line.strip().startswith('#')]
    if len(lines)<4 or lines[0][1]!='ailig memory 0.4' or not lines[1][1].startswith('module ') or not lines[2][1].startswith('profile '):fail(0,'expected memory version, module and profile')
    module=lines[1][1][7:];profile=lines[2][1][8:]
    aliases={};types={};functions=[];specs=[];statics=[];function=None;block=None;spans=[]
    def node(alias):
        if alias not in aliases:fail(number,'unknown type alias')
        return aliases[alias]['type_sha256']
    def payload(text):
        def pairs(items):
            out={}
            for k,v in items:
                if k in out:fail(number,'duplicate JSON member')
                out[k]=v
            return out
        value=json.loads(text,object_pairs_hook=pairs);bounded(value,1048576)
        if canonical_bytes(value).decode('utf-8')!=text:fail(number,'statement JSON must be canonical')
        return value
    def convert_port(port):
        if not isinstance(port,dict) or 'type' not in port or 'type_sha256' in port:fail(number,'source port requires a type alias')
        return {('type_sha256' if k=='type' else k):(node(v) if k=='type' else v) for k,v in port.items()}
    def convert_ports(ports):
        if not isinstance(ports,list):fail(number,'source ports must be an array')
        return [convert_port(port) for port in ports]
    for number,line in lines[3:]:
        if line.startswith('type ') and function is None:
            name,text=line[5:].split(' = ',1)
            if not operations.identifier(name) or name in aliases:fail(number,'invalid or duplicate type alias')
            d=descriptor(profile,payload(text));aliases[name]=d;types[d['type_sha256']]=d
        elif line.startswith('static ') and function is None:
            name,text=line[7:].split(' = ',1);data=payload(text)
            if not isinstance(data,dict) or set(data)!={'region','type','value'}:fail(number,'static fields differ')
            statics.append(dict(name=name,region=data['region'],type_sha256=node(data['type']),value=data['value']))
        elif line.startswith('fn ') and function is None:
            name,text=line[3:].split(' = ',1);data=payload(text)
            if not isinstance(data,dict) or set(data)!={'parameters','result','effects','export','entry'}:fail(number,'function fields differ')
            if not isinstance(data['parameters'],list):fail(number,'function parameters require type aliases')
            signature=dict(kind='function',parameters=[aliases[t]['type'] for t in data['parameters']],result=aliases[data['result']]['type'],effects=data['effects'],abi='ailig')
            d=descriptor(profile,signature);types[d['type_sha256']]=d
            functions.append(dict(name=name,type_sha256=d['type_sha256'],export=data['export']))
            function=dict(name=name,entry=data['entry'],blocks=[]);spans.append(dict(line=number,kind='function',function=name))
        elif line.startswith('block ') and function is not None and block is None:
            name,text=line[6:].split(' = ',1);params=payload(text)
            if not isinstance(params,list):fail(number,'block parameters require list')
            block=dict(name=name,parameters=convert_ports(params),operations=[])
            spans.append(dict(line=number,kind='block',function=function['name'],block=name))
        elif line.startswith('let ') and block is not None and 'terminator' not in block:
            left,right=line[4:].split(' = ',1);name,alias=left.split(':',1);opcode,text=right.split(' ',1);data=payload(text)
            if not isinstance(data,dict) or 'inputs' not in data or 'effects' not in data:fail(number,'operation requires inputs and effects')
            if any(k in data for k in ('id','op','outputs')):fail(number,'operation identity is declared by source')
            op={**data,'id':name,'op':opcode,'inputs':convert_ports(data['inputs']),
                'outputs':[dict(name='value',type_sha256=node(alias))]}
            block['operations'].append(op);spans.append(dict(line=number,kind='operation',function=function['name'],block=block['name'],operation=name))
        elif any(line.startswith(k+' ') for k in ('return','jump','branch')) and block is not None and 'terminator' not in block:
            kind,text=line.split(' ',1);data=payload(text)
            if not isinstance(data,dict) or 'kind' in data:fail(number,'terminator fields differ')
            t={**data,'kind':kind}
            if kind=='return':t['value']=convert_port(t['value'])
            elif kind=='jump':t['arguments']=convert_ports(t['arguments'])
            else:
                t['condition']=convert_port(t['condition'])
                for key in ('true_arguments','false_arguments'):t[key]=convert_ports(t[key])
            block['terminator']=t
        elif line=='endblock' and block is not None and 'terminator' in block:
            function['blocks'].append(block);block=None
        elif line=='end' and function is not None and block is None and function['blocks']:
            specs.append(function);function=None
        else:fail(number,'statement unavailable in this scope')
    if function is not None or block is not None:fail(lines[-1][0],'unclosed function or block')
    i=interface(module,profile,sorted(types.values(),key=lambda d:d['type_sha256']),sorted(functions,key=lambda f:f['name']))
    bodies=[cir.build_body(i,f['name'],f['entry'],f['blocks']) for f in sorted(specs,key=lambda f:f['name'])]
    m=cir.build(i,bodies,[f['name'] for f in i['functions'] if f['export']],sorted(statics,key=lambda s:s['name']))
    return m,spans


def compile(source):
    try:return _compile(source)[0]
    except ValidationError:raise
    except (KeyError,ValueError,TypeError,IndexError,RecursionError,OverflowError) as error:
        raise ValidationError('$.source','malformed typed memory source') from error


def format_module(module):
    cir.validate(module);i=module['interface'];aliases={t['type_sha256']:f't{n:04d}' for n,t in enumerate(i['types'])}
    def wire(v):return canonical_bytes(v).decode('utf-8')
    def port(p):return {('type' if k=='type_sha256' else k):(aliases[v] if k=='type_sha256' else v) for k,v in p.items()}
    lines=['ailig memory 0.4','module '+i['module'],'profile '+i['profile']]
    descriptors={t['type_sha256']:t['type'] for t in i['types']}
    by_node={canonical_bytes(n):identity for identity,n in descriptors.items()}
    for t in i['types']:lines.append('type '+aliases[t['type_sha256']]+' = '+wire(t['type']))
    for s in module['statics']:lines.append('static '+s['name']+' = '+wire(dict(region=s['region'],type=aliases[s['type_sha256']],value=s['value'])))
    for declaration,body in zip(i['functions'],module['bodies'],strict=True):
        signature=descriptors[declaration['type_sha256']]
        data=dict(entry=body['entry_block'],parameters=[aliases[by_node[canonical_bytes(t)]] for t in signature['parameters']],result=aliases[by_node[canonical_bytes(signature['result'])]],effects=signature['effects'],export=declaration['export'])
        lines.append('fn '+declaration['name']+' = '+wire(data))
        for block in body['blocks']:
            lines.append('block '+block['name']+' = '+wire([port(p) for p in block['parameters']]))
            for op in block['operations']:
                data={k:v for k,v in op.items() if k not in ('id','op','outputs','inputs')};data['inputs']=[port(p) for p in op['inputs']]
                lines.append('let '+op['id']+':'+aliases[op['outputs'][0]['type_sha256']]+' = '+op['op']+' '+wire(data))
            t=block['terminator'];data={k:v for k,v in t.items() if k!='kind'}
            if t['kind']=='return':data['value']=port(t['value'])
            elif t['kind']=='jump':data['arguments']=[port(p) for p in t['arguments']]
            else:
                data['condition']=port(t['condition'])
                for k in ('true_arguments','false_arguments'):data[k]=[port(p) for p in t[k]]
            lines.extend([t['kind']+' '+wire(data),'endblock'])
        lines.append('end')
    result='\n'.join(lines)+'\n'
    if len(result.encode('utf-8'))>1048576:fail(0,'formatted memory source exceeds 1 MiB')
    return result


def format(source):return format_module(compile(source))


def source_map(source,name):
    import hashlib
    module,spans=_compile(source)
    if not isinstance(name,str) or not 1<=len(name)<=256:fail(0,'invalid source name')
    value=dict(schema='ailig.g-memory-source-map/0.4',source_name=name,source_sha256=hashlib.sha256(source.encode('utf-8')).hexdigest(),memory_module_sha256=module['memory_module_sha256'],spans=spans,read_only=True)
    return {**value,'source_map_sha256':canonical_hash(value)}


def validate_source_map(value,source):
    if not isinstance(value,dict) or not equal(source_map(source,value.get('source_name','')),value):fail(0,'memory source map differs')
    return value
