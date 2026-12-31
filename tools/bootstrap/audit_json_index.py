"""Differential and independent metadata oracle for the native JSON index."""
import json
import random
import struct
import subprocess


def encoded(value, offset=0):
    """Independent preorder metadata built from Python's JSON serializer."""
    if isinstance(value, (list, dict)):
        obj = isinstance(value, dict)
        raw = b"{" if obj else b"["
        rows = []
        for i, entry in enumerate(sorted(value.items()) if obj else value):
            if i:
                raw += b","
            if obj:
                key, entry = entry
                keyraw, keys = encoded(key, offset+len(raw))
                raw += keyraw+b":"
                rows.extend(keys)
            child, children = encoded(entry, offset+len(raw))
            raw += child
            rows.extend(children)
        raw += b"}" if obj else b"]"
        return raw, [(offset,0,len(raw),len(rows)+1,len(value))]+rows
    raw = json.dumps(value, ensure_ascii=True, separators=(",",":")).encode()
    return raw, [(offset,offset+1 if isinstance(value,str) else 0,len(raw),1,0)]


def contains_null(value):
    return (value is None or isinstance(value,list) and any(map(contains_null,value))
            or isinstance(value,dict) and any(map(contains_null,value.values())))


def audit(portable, native):
    rng=random.Random(0xA1116)
    def value(depth):
        tag=rng.randrange(7 if depth<5 else 5)
        if tag==0:return None
        if tag==1:return bool(rng.randrange(2))
        if tag==2:return rng.randrange(10**20)
        if tag==3:return "".join(rng.choice(" !#az09_~") for _ in range(rng.randrange(25)))
        if tag==4:return 0
        if tag==5:return [value(depth+1) for _ in range(rng.randrange(6))]
        return {k:value(depth+1) for k in rng.sample(
            [""," ","!","a","aa","ab","b","z","~","0","a ","a!"],rng.randrange(7))}
    samples=[{"":[1,{},[False]]," ":0,"!":1,"a":None},
             [0]*1025, "["*128, "x"*128]
    samples.extend(value(0) for _ in range(512))
    cases=[]; expected={}
    for obj in samples:
        raw,rows=encoded(obj)
        # Python serialization must match the independently built bytes.
        assert raw==json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
        expected[len(cases)] = ("ok %d %d %d"%(len(raw),len(rows),contains_null(obj))+
            "".join(";%d,%d,%d,%d,%d"%row for row in rows)).encode()
        cases.append(raw)
        cases.append(raw[:rng.randrange(len(raw))])
        i=rng.randrange(len(raw))
        cases.append(raw[:i]+bytes([rng.randrange(256)])+raw[i+1:])
    cases.extend([b"",b"n",b"nul",b"fals",b"tru",b"trueX",
                  b'"'+b"x"*129+b'"',b"["*33+b"0"+b"]"*33,
                  b'{"a":0,"a":1}',b'{"!":0," ":1}',b'{"a":0,"a ":1}',
                  b'{"a ":0,"a":1}',b'{"z":{"a":0},"b":1}',
                  b'{"a":0,}',b'[0,]',b'"\\x"',b'"\x00"',b'01'])
    data=b"".join(struct.pack("<I",len(raw))+raw for raw in cases)
    outputs=[]
    for exe in (portable,native):
        result=subprocess.run([exe,"--index-stream"],input=data,capture_output=True,
                              check=True,timeout=60)
        lines=result.stdout.splitlines()
        assert len(lines)==len(cases),(exe,len(lines),len(cases))
        outputs.append(lines)
    for i,(old,new) in enumerate(zip(*outputs)):
        assert old==new,(i,cases[i][:300],old[:300],new[:300])
        if i in expected:
            assert new==expected[i],(i,cases[i][:300],new[:300],expected[i][:300])
    print(f"PASS: {len(cases)} JSON index differential cases; {len(expected)} independent metadata oracles")
