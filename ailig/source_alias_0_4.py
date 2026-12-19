"""Transparent, module-local source aliases; not nominal or recursive types."""
import re

IDENTIFIER = re.compile(r"[a-z][a-z0-9._-]{0,95}")
DECL = re.compile(r"alias ([a-z][a-z0-9._-]{0,95}) = ([a-z][a-z0-9<>,:._-]*)")
RESERVED = {'graph','graphref','graphview','edge','bool','char','unit','address','f32','f64','bytes','string','array','tuple',
            'record','variant','option','result','reference','pointer','slice','function'} | {
            f'{s}{w}' for s in 'iu' for w in (8,16,32,64,128)}


class AliasError(ValueError):
    def __init__(self, line, message):
        self.line = line
        super().__init__(message)


def csv(text, line):
    depth=0; start=0; result=[]
    for index, c in enumerate(text):
        if c=='<': depth+=1
        elif c=='>': depth-=1
        elif c==',' and depth==0:
            result.append(text[start:index]); start=index+1
        if depth<0: raise AliasError(line,'unbalanced alias type')
    if depth: raise AliasError(line,'unbalanced alias type')
    result.append(text[start:])
    if any(not part for part in result): raise AliasError(line,'empty alias type item')
    return result


def valid_lines(source):
    """Only LF and CRLF can separate statements, including in comments."""
    return not re.search(r"\r(?!\n)|[\v\f\x1c-\x1e\x85\u2028\u2029]", source)


def expand(source):
    if not valid_lines(source):
        raise AliasError(1, "expected LF or CRLF statement boundaries")
    raw=source.splitlines()
    if not any(line.strip().startswith('alias ') for line in raw): return source, []
    if len(source.encode('utf-8'))>1048576: raise AliasError(1,'alias source limit exceeded')
    aliases={}; started=False; meaningful=0
    for line, text in enumerate(raw,1):
        text=text.strip()
        if not text or text.startswith('#'): continue
        meaningful+=1
        if text.startswith('alias '):
            match=DECL.fullmatch(text)
            if meaningful<=3 or started: raise AliasError(line,'aliases must precede functions after profile')
            if not match: raise AliasError(line,'invalid alias declaration')
            name, value=match.groups()
            if name in RESERVED or name in aliases: raise AliasError(line,'duplicate or reserved alias name')
            aliases[name]=(line,value)
            if len(aliases)>64: raise AliasError(line,'alias count limit exceeded')
        elif meaningful>3: started=True
    memo={}
    def resolve(text,line,stack=(),depth=0):
        if depth>=128: raise AliasError(line,'alias type depth exceeded')
        if text in aliases:
            if text in stack: raise AliasError(line,'cyclic alias definition')
            if text not in memo:
                n,value=aliases[text]; memo[text]=resolve(value,n,stack+(text,),depth+1)
            return memo[text]
        if '<' not in text: return text
        if not text.endswith('>'): raise AliasError(line,'unbalanced alias type')
        kind,body=text[:-1].split('<',1)
        items=csv(body,line)
        if kind in {'graph','graphref','graphview'} and len(items)==3:
            items=[items[0],items[1],resolve(items[2],line,stack,depth+1)]
        elif kind in {'record','variant'}:
            fields=[]; size=len(kind)+2
            for item in items:
                name,sep,value=item.partition(':')
                if not sep: raise AliasError(line,'alias field requires name:type')
                field=name+':'+resolve(value,line,stack,depth+1); size+=len(field.encode('utf-8'))+1
                if size>16385: raise AliasError(line,'expanded alias type limit exceeded')
                fields.append(field)
            items=fields
        else:
            expanded_items=[]; size=len(kind)+2
            for item in items:
                value=resolve(item,line,stack,depth+1); size+=len(value.encode('utf-8'))+1
                if size>16385: raise AliasError(line,'expanded alias type limit exceeded')
                expanded_items.append(value)
            items=expanded_items
        result=kind+'<'+','.join(items)+'>'
        if len(result.encode('utf-8'))>16384: raise AliasError(line,'expanded alias type limit exceeded')
        return result
    definitions=[]
    for name,(line,body) in sorted(aliases.items()):
        definitions.append((name,line,resolve(name,line),body))
    def parameters(text,line):
        if not text: return text
        result=[]; size=0
        for item in csv(text,line):
            name,sep,value=item.strip().partition(':')
            if not sep: raise AliasError(line,'alias parameter requires name:type')
            value=name+':'+resolve(value,line); size+=len(value.encode('utf-8'))+1
            if size>1048576: raise AliasError(line,'expanded source limit exceeded')
            result.append(value)
        return ','.join(result)
    result=[]; output_size=0
    def append(text):
        nonlocal output_size
        output_size+=len(text.encode('utf-8'))+1
        if output_size>1048577: raise AliasError(1,'expanded source limit exceeded')
        result.append(text)
    for line,text in enumerate(raw,1):
        t=text.strip()
        if t.startswith('alias '): append(''); continue
        if t.startswith(('fn ','export fn ','block ')) and '(' in t:
            left,body=t.split('(',1); args,sep,tail=body.partition(')')
            if not sep: raise AliasError(line,'alias declaration requires closing parenthesis')
            if tail.startswith(' -> '): tail=' -> '+resolve(tail[4:],line)
            t=left+'('+parameters(args,line)+')'+tail
        elif t.startswith('let ') and ' = ' in t:
            left,right=t.split(' = ',1);name,sep,ty=left.partition(':')
            if sep: t=name+':'+resolve(ty,line)+' = '+right
        else: append(text); continue
        append(t)
    expanded='\n'.join(result)+('\n' if source.endswith('\n') else '')
    if len(expanded.encode('utf-8'))>1048576: raise AliasError(1,'expanded source limit exceeded')
    return expanded, definitions


def declarations(definitions):
    return [f'alias {name} = {original}' for name,_,_,original in definitions]


def compact(source):
    """Budget-preserving projection of already validated source, retaining aliases."""
    lines=[line.strip() for line in source.splitlines() if line.strip() and not line.strip().startswith('#')]
    header=lines[:3];body=lines[3:]
    aliases=sorted(line for line in body if line.startswith('alias '))
    remaining=[line for line in body if not line.startswith('alias ')]
    if remaining and remaining[0].startswith('epoch '):header.append(remaining.pop(0))
    result='\n'.join(header+aliases+remaining)+'\n'
    if len(result.encode('utf-8'))>1048576:result=result[:-1]
    if len(result.encode('utf-8'))>1048576:raise AliasError(1,'compact source exceeds policy')
    return result
