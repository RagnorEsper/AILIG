"""Iterative JSON admission before recursive hashing or typed memory validation."""
from ailig.canonical import ValidationError


def bounded(value,maximum,*,max_depth=96,max_nodes=524288):
    pending=[(value,0)];seen=0;size=0
    def add(amount):
        nonlocal size
        size+=amount
        if size>maximum:raise ValidationError('$.memory','JSON wire budget exhausted')
    def string(text):
        add(2)
        for char in text:
            point=ord(char)
            if 0xd800<=point<=0xdfff:raise ValidationError('$.memory','invalid Unicode scalar in JSON')
            add(2 if char in '\\"\b\f\n\r\t' else 6 if point<32 else 1 if point<128 else 2 if point<2048 else 3 if point<65536 else 4)
    while pending:
        item,depth=pending.pop();seen+=1
        if depth>max_depth or seen>max_nodes:raise ValidationError('$.memory','JSON structural budget exhausted')
        if isinstance(item,dict):
            add(2+max(0,len(item)-1)+len(item))
            if seen+len(pending)+len(item)>max_nodes:raise ValidationError('$.memory','JSON node budget exhausted')
            for key,child in item.items():
                if not isinstance(key,str):raise ValidationError('$.memory','JSON object key must be a string')
                string(key);pending.append((child,depth+1))
        elif isinstance(item,list):
            add(2+max(0,len(item)-1))
            if seen+len(pending)+len(item)>max_nodes:raise ValidationError('$.memory','JSON node budget exhausted')
            pending.extend((child,depth+1) for child in item)
        elif isinstance(item,str):string(item)
        elif item is None:add(4)
        elif type(item) is bool:add(4 if item else 5)
        elif type(item) is int:
            if not -(2**127)<=item<2**128:raise ValidationError('$.memory','JSON integer exceeds canonical 128-bit domain')
            add(len(str(item)))
        else:raise ValidationError('$.memory','noncanonical JSON value')
    return size


def equal(left,right):
    """Strict JSON equality bounded by the already derived left-hand artifact."""
    pending=[(left,right)]
    def kind(value):
        if value is None:return 'null'
        if type(value) is bool:return 'bool'
        if type(value) is int:return 'int'
        if isinstance(value,str):return 'string'
        if isinstance(value,list):return 'array'
        if isinstance(value,dict):return 'object'
        return 'invalid'
    while pending:
        expected,actual=pending.pop();category=kind(expected)
        if category=='invalid' or category!=kind(actual):return False
        if category=='object':
            if len(expected)!=len(actual) or set(expected)!=set(actual) or any(not isinstance(k,str) for k in actual):return False
            pending.extend((v,actual[k]) for k,v in expected.items())
        elif category=='array':
            if len(expected)!=len(actual):return False
            pending.extend(zip(expected,actual))
        elif expected!=actual:return False
    return True
