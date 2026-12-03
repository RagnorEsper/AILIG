"""Canonical bytes and provenance sidecars for explicit physical layouts."""
import base64
from copy import deepcopy
from ailig import physical_layout_0_4 as physical
from ailig.memory_value_program_0_3 import _encode, _decode


def encode(layout, value, check_handle=None):
    physical.validate(layout)
    endian=layout['target']['endianness'];word=layout['target']['pointer_bits']//8
    data=bytearray(layout['layout']['size_bytes']);relocations=[]

    def write(node, shape, current, base):
        kind=node['kind'];size=shape['size_bytes']
        if kind in ('graph','graph-ref'):
            from ailig.recursive_graph_0_4 import validate_value,view_type
            validate_value(current,node)
            if kind=='graph-ref':data[base:base+4]=current['index'].to_bytes(4,endian)
            else:
                data[base:base+4]=len(current['nodes']).to_bytes(4,endian);view=view_type(node)
                for index,item in enumerate(current['nodes']):write(view,shape['element'],item,base+shape['payload_offset_bytes']+index*shape['stride_bytes'])
            return
        if kind=='primitive':
            name=node['name']
            if name=='unit':
                if current is not None:physical.fail('unit value must be null')
                raw=b''
            elif name=='address':
                if type(current) is not int or not 0<=current<2**(8*word):physical.fail('address exceeds target width')
                raw=current.to_bytes(word,endian)
            else:raw=_encode(node,size,endian,current,'$.value')
            data[base:base+size]=raw;return
        if kind in ('reference','pointer','slice'):
            if check_handle is None:physical.fail('provenance-bearing codec requires an execution context')
            handle=current;extent=None
            if kind=='slice':
                if not isinstance(current,dict) or set(current)!={'pointer','length'}:physical.fail('slice requires pointer and length')
                handle=current['pointer'];extent=current['length']
                if type(extent) is not int or not 0<=extent<=1048576:physical.fail('slice length exceeds policy')
                data[base+word:base+2*word]=extent.to_bytes(word,endian)
            check_handle(node,handle,extent)
            address=handle['address']
            if type(address) is not int or not 0<=address<2**(8*word):physical.fail('handle address exceeds target width')
            data[base:base+word]=address.to_bytes(word,endian)
            if len(relocations)>=8192:physical.fail('too many provenance sidecars')
            relocations.append({'offset_bytes':base,'handle':deepcopy(handle)});return
        if kind in ('bytes','string'):
            if kind=='string':
                if not isinstance(current,str):physical.fail('string value required')
                try:raw=current.encode('utf-8')
                except UnicodeEncodeError as error:raise physical.ValidationError('$.value','invalid Unicode string') from error
            else:
                if not isinstance(current,dict) or set(current)!={'bytes'} or not isinstance(current['bytes'],str):physical.fail('canonical bytes value required')
                text=current['bytes']
                try:raw=base64.urlsafe_b64decode(text+'='*((-len(text))%4))
                except Exception as error:raise physical.ValidationError('$.value','invalid base64url') from error
                if base64.urlsafe_b64encode(raw).decode().rstrip('=')!=text:physical.fail('noncanonical base64url')
            if len(raw)>shape['capacity_bytes']:physical.fail('buffer exceeds capacity')
            data[base:base+word]=len(raw).to_bytes(word,endian)
            data[base+word:base+word+len(raw)]=raw;return
        if kind=='array':
            if not isinstance(current,list) or len(current)!=node['length']:physical.fail('array value length differs')
            for i,item in enumerate(current):write(node['element'],shape['element'],item,base+i*shape['stride_bytes'])
            return
        if kind in ('record','tuple'):
            if kind=='record':
                fields=node['fields']
                if not isinstance(current,dict) or set(current)!={f['name'] for f in fields}:physical.fail('record members differ')
                values=[current[f['name']] for f in fields];types=[f['type'] for f in fields]
            else:
                types=node['elements'];values=current
                if not isinstance(values,list) or len(values)!=len(types):physical.fail('tuple length differs')
            for child,entry,item in zip(types,shape['fields'],values,strict=True):write(child,entry['layout'],item,base+entry['offset_bytes'])
            return
        if kind in ('variant','option','result'):
            if not isinstance(current,dict) or not isinstance(current.get('case'),str):physical.fail('tagged value required')
            case=current['case'];names=[c['name'] for c in shape['cases']]
            if case not in names:physical.fail('unknown discriminant')
            none=kind=='option' and case=='none'
            if set(current)!=({'case'} if none else {'case','value'}):physical.fail('tagged value members differ')
            index=names.index(case);data[base:base+4]=index.to_bytes(4,endian)
            child=next(c['type'] for c in node['cases'] if c['name']==case) if kind=='variant' else (
                {'kind':'primitive','name':'unit'} if none else node['value'] if kind=='option' else node[case])
            write(child,shape['cases'][index]['layout'],None if none else current['value'],base+shape['payload_offset_bytes']);return
        physical.fail('unsupported codec type')

    write(layout['type'],layout['layout'],value,0)
    if len(relocations)>8192:physical.fail('too many provenance sidecars')
    return {'bytes_hex':data.hex(),'relocations':relocations}


def decode(layout, payload, check_handle=None):
    physical.validate(layout)
    if not isinstance(payload,dict) or set(payload)!={'bytes_hex','relocations'}:physical.fail('encoded payload members differ')
    text=payload['bytes_hex'];size=layout['layout']['size_bytes']
    if not isinstance(text,str) or len(text)!=2*size:physical.fail('encoded byte length differs')
    try:data=bytes.fromhex(text)
    except ValueError as error:raise physical.ValidationError('$.bytes_hex','invalid hex') from error
    if len(data)!=size or data.hex()!=text:physical.fail('hex must be canonical lowercase')
    if not isinstance(payload['relocations'],list) or len(payload['relocations'])>8192:physical.fail('invalid provenance sidecars')
    sidecars={};offsets=[]
    for entry in payload['relocations']:
        if not isinstance(entry,dict) or set(entry)!={'offset_bytes','handle'}:physical.fail('sidecar members differ')
        offset=entry['offset_bytes']
        if type(offset) is not int or not 0<=offset<size:physical.fail('sidecar offset outside storage')
        offsets.append(offset);sidecars[offset]=entry['handle']
    if offsets!=sorted(set(offsets)):physical.fail('sidecars must have unique sorted offsets')
    endian=layout['target']['endianness'];word=layout['target']['pointer_bits']//8
    consumed=set()

    def read(node,shape,base):
        kind=node['kind'];raw=data[base:base+shape['size_bytes']]
        if kind in ('graph','graph-ref'):
            from ailig.recursive_graph_0_4 import validate_value,view_type
            length=int.from_bytes(raw[:4],endian)
            if kind=='graph-ref':value={'index':length}
            else:
                if length>shape['capacity']:physical.fail('stored graph length exceeds capacity')
                view=view_type(node)
                value={'nodes':[read(view,shape['element'],base+shape['payload_offset_bytes']+i*shape['stride_bytes']) for i in range(length)]}
            validate_value(value,node);return value
        if kind=='primitive':
            name=node['name']
            return None if name=='unit' else int.from_bytes(raw,endian) if name=='address' else _decode(node,raw,endian,'$.bytes')
        if kind in ('reference','pointer','slice'):
            if check_handle is None or base not in sidecars:physical.fail('missing execution context or provenance sidecar')
            handle=sidecars[base];extent=int.from_bytes(raw[word:2*word],endian) if kind=='slice' else None
            check_handle(node,handle,extent)
            if handle['address']!=int.from_bytes(raw[:word],endian):physical.fail('pointer bits differ from provenance')
            consumed.add(base)
            return {'pointer':deepcopy(handle),'length':extent} if kind=='slice' else deepcopy(handle)
        if kind in ('bytes','string'):
            length=int.from_bytes(raw[:word],endian)
            if length>shape['capacity_bytes']:physical.fail('stored buffer length exceeds capacity')
            value=raw[word:word+length]
            if kind=='bytes':return {'bytes':base64.urlsafe_b64encode(value).decode().rstrip('=')}
            try:return value.decode('utf-8')
            except UnicodeDecodeError as error:raise physical.ValidationError('$.bytes','invalid UTF-8') from error
        if kind=='array':return [read(node['element'],shape['element'],base+i*shape['stride_bytes']) for i in range(node['length'])]
        if kind in ('record','tuple'):
            types=[f['type'] for f in node['fields']] if kind=='record' else node['elements']
            values=[read(child,entry['layout'],base+entry['offset_bytes']) for child,entry in zip(types,shape['fields'],strict=True)]
            return {f['name']:v for f,v in zip(node['fields'],values,strict=True)} if kind=='record' else values
        if kind in ('variant','option','result'):
            tag=int.from_bytes(raw[:4],endian)
            if tag>=len(shape['cases']):physical.fail('stored tag is invalid')
            case=shape['cases'][tag]['name'];none=kind=='option' and case=='none'
            child=next(c['type'] for c in node['cases'] if c['name']==case) if kind=='variant' else (
                {'kind':'primitive','name':'unit'} if none else node['value'] if kind=='option' else node[case])
            value=read(child,shape['cases'][tag]['layout'],base+shape['payload_offset_bytes'])
            return {'case':case} if none else {'case':case,'value':value}
        physical.fail('unsupported codec type')

    value=read(layout['type'],layout['layout'],0)
    if consumed!=set(sidecars):physical.fail('unused provenance sidecar')
    if encode(layout,value,check_handle)!=payload:physical.fail('noncanonical padding or inactive payload')
    return value
