"""Reviewable assembler for the checked-in pure AILIG JSON index selector.

Only used to edit/check the selector; not part of runtime or reconstruction.
Registers: size,pos,used,depth,node,frame,control,begin,kind,text,
           t0,t1,t2,t3,t4,has_null.
Regions: 0 source bytes, 1 owned node words, 2 owned 33x3 frame words.
Node = [packed raw/text offsets, packed bytes/span, packed count/ordinal].
Region 1 reserves a three-word context header before the nodes.
Frame = [node word index, control, previous key text offset or 0].
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
START = "# BEGIN GENERATED JSON PLAN\n"
END = "# END GENERATED JSON PLAN\n"


def generate():
    code, labels = [], {}
    def mark(name): labels[name] = len(code)
    def ins(op, d=0, a=0, b=0, c=0, imm=0, note=""):
        code.append((op,d,a,b,c,imm,note))
    size,pos,used,depth,node,frame,ctrl,begin,kind,txt,t0,t1,t2,t3,t4,nil = range(16)
    def set_(d,v): ins(1,d,imm=v,note=f"r{d} = {v}")
    def mov(d,a): ins(2,d,a,note=f"r{d} = r{a}")
    def add(d,a,b): ins(3,d,a,b,note=f"r{d} = r{a} + r{b}")
    def sub(d,a,b): ins(4,d,a,b,note=f"r{d} = r{a} - r{b}")
    def shr(d,a,n): ins(5,d,a,imm=n,note=f"r{d} = r{a} >> {n}")
    def and_(d,a,n): ins(6,d,a,imm=n,note=f"r{d} = r{a} & {n}")
    def at(d,a,region): ins(7,d,a,imm=region,note=f"r{d} = region{region}[r{a}]")
    def put(a,b,region): ins(8,a=a,b=b,imm=region,note=f"region{region}[r{a}] = r{b}")
    def rule(d,a,b,action): ins(9,d,a,b,imm=action,note=f"r{d} = rule {action}(r{a},r{b})")
    def branch(op,a,b,label): ins(op,a=a,b=b,imm=label,note=f"if r{a} { {10:'==',11:'!=',12:'<'}[op]} r{b}: {label}")
    def eq(a,b,l): branch(10,a,b,l)
    def ne(a,b,l): branch(11,a,b,l)
    def lt(a,b,l): branch(12,a,b,l)
    def jump(l): ins(13,imm=l,note=f"jump {l}")
    def addi(d,a,n): ins(15,d,a,imm=n,note=f"r{d} = r{a} + {n}")
    def resize(a,region): ins(16,a=a,imm=region,note=f"resize region{region} to r{a}")
    def count(d,region): ins(17,d,imm=region,note=f"r{d} = count region{region}")
    def frame_at():
        add(frame,depth,depth); add(frame,frame,depth)
    def setcontrol():
        addi(t0,frame,1); put(t0,ctrl,2)
    def incr(): addi(pos,pos,1)
    def advance_or_bad(loop):
        set_(t0,1); ne(t2,t0,"bad"); incr(); jump(loop)

    # Initialize empty private storage. Source extent is authoritative.
    count(size,0)
    for r in (pos,used,depth,nil): set_(r,0)
    set_(t0,67108864); lt(t0,size,"limit")
    set_(t0,99);resize(t0,2)
    mark("start")
    eq(pos,size,"bad")
    set_(t0,5);ins(20,kind,pos,t0,imm=0,note="bounded padded 5-byte prefix")
    rule(kind,kind,depth,111);set_(t0,0);eq(kind,t0,"bad")
    count(t0,1);rule(t0,t0,t0,27);addi(t2,used,1);lt(t2,t0,"space")
    set_(t1,4194304);rule(t0,used,t1,183)
    lt(used,t0,"grow");jump("limit")
    mark("grow")
    lt(t1,t0,"limit");addi(t0,t0,1);add(t1,t0,t0);add(t0,t0,t1);resize(t0,1)
    mark("space")
    addi(used,used,1);add(node,used,used);add(node,node,used)
    frame_at();put(frame,node,2);set_(ctrl,0);setcontrol()
    addi(t0,frame,2);put(t0,ctrl,2)
    mov(begin,pos);put(node,begin,1)
    set_(t0,1);eq(kind,t0,"object")
    set_(t0,2);eq(kind,t0,"array")
    set_(t0,3);eq(kind,t0,"string")
    set_(t0,8);eq(kind,t0,"number")
    set_(t0,7);eq(kind,t0,"single")
    set_(t0,4);eq(kind,t0,"null")
    set_(t0,6);eq(kind,t0,"false")
    set_(t0,5);ne(kind,t0,"bad");jump("four")
    mark("null");set_(nil,1)
    mark("four");set_(t0,4);jump("literal")
    mark("false");set_(t0,5);jump("literal")
    mark("single");set_(t0,1)
    mark("literal");add(pos,pos,t0);lt(size,pos,"bad");jump("finish")
    mark("object");set_(ctrl,9);jump("container_start")
    mark("array");set_(ctrl,2)
    mark("container_start");setcontrol();incr();jump("container")
    mark("string")
    incr();mov(txt,pos);rule(t0,begin,txt,24);put(node,t0,1)
    mark("string_loop")
    eq(pos,size,"bad");at(t0,pos,0);sub(t1,pos,txt);rule(t2,t0,t1,119)
    set_(t0,0);eq(t2,t0,"string_end");advance_or_bad("string_loop")
    mark("string_end");incr();jump("finish")
    mark("number");incr()
    mark("number_loop")
    eq(pos,size,"finish");at(t0,pos,0);sub(t1,pos,begin);rule(t2,t0,t1,127)
    set_(t0,0);eq(t2,t0,"finish");advance_or_bad("number_loop")

    mark("container")
    frame_at();addi(t0,frame,1);at(ctrl,t0,2)
    and_(t0,ctrl,7);set_(t1,0);eq(t0,t1,"finish")
    eq(pos,size,"bad");at(t0,pos,0);rule(t2,t0,ctrl,559)
    eq(t2,t1,"bad");and_(t3,t2,255);shr(ctrl,t2,8);setcontrol()
    set_(t0,2);eq(t3,t0,"child")
    set_(t0,3);eq(t3,t0,"child")
    set_(t0,1);eq(t3,t0,"close")
    set_(t0,4);eq(t3,t0,"delimiter")
    set_(t0,5);ne(t3,t0,"bad")
    mark("delimiter");incr();jump("container")
    mark("close");incr();jump("finish")
    mark("child")
    set_(t0,32);eq(depth,t0,"bad");addi(depth,depth,1);jump("start")

    # Finalize one preorder node. Child subtree sizes are differences
    # between monotonic node indices, never raw pointers.
    mark("finish")
    frame_at();at(node,frame,2);addi(t0,frame,1);at(ctrl,t0,2)
    at(begin,node,1);and_(begin,begin,0xffffffff);sub(t0,pos,begin)
    rule(t3,node,node,27);addi(t1,used,1);sub(t1,t1,t3)
    rule(t2,t0,t1,24);addi(t0,node,1);put(t0,t2,1)
    shr(t2,ctrl,8);rule(t2,t2,t3,24);addi(t0,node,2);put(t0,t2,1)
    set_(t0,0);eq(depth,t0,"publish")
    addi(depth,depth,-1);frame_at();addi(t0,frame,1);at(ctrl,t0,2)
    and_(t0,ctrl,7);set_(t1,7);ne(t0,t1,"container")
    # Completed object key: compare raw string offsets. Map delimiter
    # quotes to zero, then share the scalar lexicographic rule 151.
    at(txt,node,1);shr(txt,txt,32);set_(t0,0);eq(txt,t0,"bad")
    addi(t4,frame,2);at(t1,t4,2);eq(t1,t0,"remember")
    mov(t0,txt)
    mark("key_loop")
    at(t2,t1,0);at(t3,t0,0);rule(t2,t2,t2,26);rule(t3,t3,t3,26)
    rule(t2,t2,t3,151);set_(t3,1);eq(t2,t3,"remember")
    set_(t3,2);ne(t2,t3,"bad");addi(t1,t1,1);addi(t0,t0,1);jump("key_loop")
    mark("remember");put(t4,txt,2);jump("container")
    mark("publish")
    add(t0,used,used);add(t0,t0,nil);rule(t0,t0,pos,24)
    ins(18,a=t0,imm=1,note="publish node owner, packed consumed/used/null")
    mark("bad");set_(t0,0);ins(14,a=t0,note="invalid; no publication")
    mark("limit");set_(t0,-1);ins(14,a=t0,note="resource limit; no publication")

    return render(code, labels, "jsonplan", START, END)

def render(code,labels,name,start,end):
    def word(i):
        op,d,a,b,c,imm,_=code[i]
        imm=labels[imm] if isinstance(imm,str) else imm
        if not -(1<<31) <= imm <= 0xffffffff:
            raise ValueError(f"{name}: instruction {i} immediate outside 32-bit encoding: {imm}")
        return op | d<<8 | a<<12 | b<<16 | c<<20 | (imm&0xffffffff)<<32
    lines=[start.rstrip(),f"# {len(code)} instructions; generated by tools/bootstrap/generate_json_plan.py.",
           f"fn {name}(pc:u64) -> u64","  block entry(pc:u64)",
           f"    let k:u64 = {len(code)}","    let v:bool = u64.lt pc k",
           "    branch v then b(pc) else invalid()","  block invalid()",
           "    let w:u64 = 0","    return w"]
    chunks=list(range(0,len(code),16))
    function=name
    def route(lo,hi,name):
        lines.append(f"  block {name}(pc:u64)")
        if hi-lo==1:
            lines.extend([f"    let w:u64 = call {function}{chunks[lo]:03d} pc","    return w"])
            return
        mid=(lo+hi)//2
        lines.extend([f"    let k:u64 = {chunks[mid]}","    let v:bool = u64.lt pc k",
                      f"    branch v then {name}l(pc) else {name}r(pc)"])
        route(lo,mid,name+"l");route(mid,hi,name+"r")
    route(0,len(chunks),"b");lines.append("end")
    def tree(lo,hi,name):
        lines.append(f"  block {name}(pc:u64)")
        if hi-lo==1:
            # Instruction/label notes remain in the reviewable assembler.
            # Compact generated selectors keep bootstrap source below 1 MiB.
            lines.extend([f"    let w:u64 = {word(lo)}","    return w"])
            return
        mid=(lo+hi)//2
        lines.extend([f"    let k:u64 = {mid}","    let v:bool = u64.lt pc k"])
        if hi-lo==2:
            # The two terminal continuations are shared within this chunk.
            # Values are explicit constants and branch targets stay distinct.
            lines.extend([f"    let x:u64 = {word(lo)}",f"    let y:u64 = {word(mid)}",
                          "    branch v then left(x) else right(y)"])
            return
        lines.append(f"    branch v then {name}l(pc) else {name}r(pc)")
        tree(lo,mid,name+"l");tree(mid,hi,name+"r")
    for lo in chunks:
        lines.extend([f"fn {function}{lo:03d}(pc:u64) -> u64","  block entry(pc:u64)","    jump b(pc)"])
        hi=min(lo+16,len(code))
        tree(lo,hi,"b")
        if hi-lo>=2:
            lines.extend(["  block left(w:u64)","    return w",
                          "  block right(w:u64)","    return w"])
        lines.append("end")
    lines.append(end.rstrip())
    return "\n".join(lines)+"\n"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    path=ROOT/"bootstrap/graph.ailig"
    source=path.read_text()
    generated=generate()
    if START in source:
        first,rest=source.split(START,1)
        _,last=rest.split(END,1)
    else:
        first,last=source.split("fn logicaland(",1)
        last="fn logicaland("+last
    result=first+generated+last
    if args.check:
        if result!=source:
            raise SystemExit("JSON plan is stale")
    else:
        path.write_text(result)

if __name__=="__main__":
    main()
