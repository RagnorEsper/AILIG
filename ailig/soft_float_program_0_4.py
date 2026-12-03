"""Experimental, closed numerical program IR; separate from legacy CIR admission."""
from ailig import soft_float_0_4 as fp
from ailig.canonical import canonical_hash, ValidationError

def execute(program):
    def fail(message): raise ValidationError('$',message)
    if not isinstance(program,dict) or set(program)!={'schema','mode','width','arguments','operations','result'}:
        fail('numerical program members differ')
    if program['schema']!='ailig.soft-float-program/0.4' or program['mode']!='reproducible-soft': fail('unsupported numerical mode')
    width=program['width']
    try: fp.validate_bits(width,'00000000' if width==32 else '0000000000000000')
    except (ValueError,TypeError): fail('invalid floating-point width')
    def name(value):
        if not isinstance(value,str) or not 1<=len(value)<=64 or not value.isascii() or not value[0].isalpha() or not all(c.isalnum() or c=='_' for c in value):fail('invalid value identity')
    def bits(value):
        if not isinstance(value,dict) or set(value)!={'bits'}: fail('expected typed bits object')
        try:
            fp.validate_bits(width,value['bits'])
            if fp.normalize_nan(width,value['bits'])!=value['bits']: fail('noncanonical NaN')
        except ValueError: fail('invalid floating-point bits')
        return value['bits']
    arguments=program['arguments'];operations=program['operations']
    if not isinstance(arguments,dict) or len(arguments)>64 or not isinstance(operations,list) or not 1<=len(operations)<=128:fail('program limit exceeded')
    values={}
    for identity,value in arguments.items():name(identity);values[identity]=bits(value)
    trace=[]
    for operation in operations:
        if not isinstance(operation,dict) or set(operation)!={'id','op','inputs'}:fail('operation members differ')
        identity=operation['id'];name(identity)
        if identity in values:fail('duplicate value identity')
        opcode=operation['op'];refs=operation['inputs']
        if not isinstance(opcode,str) or not opcode.startswith('float.soft.'):fail('unsupported operation mode')
        suffix=opcode[len('float.soft.'):]
        arity=1 if suffix in ('neg','abs') else 2 if suffix in ('add','sub','mul','div') else None
        if arity is None or not isinstance(refs,list) or len(refs)!=arity:fail('invalid operation or arity')
        resolved=[]
        for ref in refs:
            name(ref)
            if ref not in values:fail('unknown or forward reference')
            resolved.append(values[ref])
        result=fp.unary(width,suffix,*resolved) if arity==1 else fp.binary(width,suffix,*resolved)
        values[identity]=result;trace.append({'id':identity,'op':opcode,'value':{'bits':result}})
    name(program['result'])
    if program['result'] not in values:fail('unknown result')
    receipt={'schema':'ailig.soft-float-receipt/0.4','program_sha256':canonical_hash(program),'mode':'reproducible-soft','width':width,'trace':trace,'result':{'bits':values[program['result']]},'operations':len(trace),'peak_value_bytes':len(values)*(width//8)}
    return {**receipt,'receipt_sha256':canonical_hash(receipt)}
