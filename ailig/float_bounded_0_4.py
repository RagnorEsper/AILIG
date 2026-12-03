"""Explicit reproducible-soft extension for bounded CIR bodies."""
from ailig import soft_float_0_4 as fp
from ailig.validator import ValidationError

INTEGER_TYPES=tuple(f'{sign}{width}' for sign in ('i','u') for width in (8,16,32,64,128))
PREDICATES=('is-nan','is-infinite','is-finite','is-normal','is-subnormal','is-zero','is-sign-negative')
SUFFIXES=('add','sub','mul','div','neg','abs','eq','ne','lt','le','gt','ge') + PREDICATES + ('to-f32','to-f64') + tuple(f'from-{name}' for name in INTEGER_TYPES) + tuple(f'to-{name}-checked' for name in INTEGER_TYPES)
OPERATIONS={f'float.soft.f{width}.{op}' for width in (32,64) for op in SUFFIXES}
CONSTANTS={'const.f32','const.f64'}

def unary(op):
    return op not in ('add','sub','mul','div','eq','ne','lt','le','gt','ge')

def types(opcode):
    _,_,name,op=opcode.split('.')
    incoming=op[5:] if op.startswith('from-') else name
    outgoing=op[3:].removesuffix('-checked') if op.startswith('to-') else (name if op.startswith('from-') or op in ('add','sub','mul','div','neg','abs') else 'bool')
    return {'kind':'primitive','name':incoming},{'kind':'primitive','name':outgoing}

def validate_value(value,node,path='$'):
    if not isinstance(value,dict) or set(value)!={'bits'}:raise ValidationError(path,'expected floating-point bits object')
    width={'f32':32,'f64':64}.get(node.get('name'))
    try:
        fp.validate_bits(width,value['bits'])
        if fp.normalize_nan(width,value['bits'])!=value['bits']:raise ValueError('noncanonical NaN')
    except (ValueError,TypeError) as error:raise ValidationError(path,str(error)) from error

def signature(opcode,input_names,input_nodes,output_names,output_nodes,path):
    _,_,name,op=opcode.split('.')
    node,expected=types(opcode)
    is_unary=unary(op)
    if input_names!=(['value'] if is_unary else ['left','right']) or input_nodes!=[node]*(1 if is_unary else 2) or output_names!=['value'] or output_nodes!=[expected]:
        raise ValidationError(path,'floating-point signature mismatch')

def execute(opcode,inputs):
    _,_,name,op=opcode.split('.');width=int(name[1:])
    if op.startswith('from-'):return {'bits':fp.from_integer(width,inputs['value'])}
    if op.startswith('to-f'):return {'bits':fp.convert_width(width,int(op[4:]),inputs['value']['bits'])}
    if op.startswith('to-'):
        target=op[3:].removesuffix('-checked')
        try:return fp.to_integer(width,inputs['value']['bits'],target[0]=='i',int(target[1:]))
        except ValueError as error:raise ValidationError('$.execution',str(error)) from error
    if op in PREDICATES:return fp.predicate(width,op,inputs['value']['bits'])
    if op in ('neg','abs'):return {'bits':fp.unary(width,op,inputs['value']['bits'])}
    left,right=inputs['left']['bits'],inputs['right']['bits']
    if op in ('add','sub','mul','div'):return {'bits':fp.binary(width,op,left,right)}
    return fp.compare(width,op,left,right)
