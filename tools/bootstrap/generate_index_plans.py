"""Optional editor/checker for AILIG field and symbol-index plans."""
import argparse
from pathlib import Path
from generate_json_plan import render

ROOT=Path(__file__).resolve().parents[2]


class Plan:
    def __init__(self):
        self.code=[]; self.labels={}
    def op(self,op,d=0,a=0,b=0,c=0,imm=0,note=""):
        self.code.append((op,d,a,b,c,imm,note or f"op{op} d{d} a{a} b{b} imm={imm}"))
    def mark(self,name): self.labels[name]=len(self.code)
    def set(self,d,n): self.op(1,d,imm=n)
    def mov(self,d,a): self.op(2,d,a)
    def add(self,d,a,b): self.op(3,d,a,b)
    def sub(self,d,a,b): self.op(4,d,a,b)
    def shr(self,d,a,n): self.op(5,d,a,imm=n)
    def mask(self,d,a,n): self.op(6,d,a,imm=n)
    def read(self,d,a,r): self.op(7,d,a,imm=r)
    def write(self,a,b,r): self.op(8,a=a,b=b,imm=r)
    def rule(self,d,a,b,action): self.op(9,d,a,b,imm=action)
    def eq(self,a,b,l): self.op(10,a=a,b=b,imm=l)
    def ne(self,a,b,l): self.op(11,a=a,b=b,imm=l)
    def lt(self,a,b,l): self.op(12,a=a,b=b,imm=l)
    def jmp(self,l): self.op(13,imm=l)
    def halt(self,a): self.op(14,a=a)
    def inc(self,d,a,n=1): self.op(15,d,a,imm=n)
    def count(self,d,r): self.op(17,d,imm=r)
    def prefix(self,d,a,b,r): self.op(20,d,a,b,imm=r)
    def times3(self,d,a,tmp):
        self.add(tmp,a,a);self.add(d,tmp,a)
    def pair(self,d,a,b,action,ra,rb):
        self.op(21,d,a,b,imm=action|(ra<<16)|(rb<<20),note=f"pair prefix rule {action}, regions {ra}/{rb}")


def fields():
    # Input: object span/count/mode. Region 0 = packed 3-word nodes,
    # region 1 = bounded NUL-delimited strings, 2 = expected key/schema.
    p=Plan()
    span,count,mode,k,expected,actual,event,step,temp,offset,next_span,z,one,two,three,schema=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(three,3);p.set(schema,191)
    p.set(k,1);p.set(expected,0)
    p.eq(count,z,"empty")
    p.mark("field")
    p.sub(temp,span,k);p.lt(temp,two,"bad")
    p.times3(offset,k,temp);p.read(actual,offset,0);p.shr(actual,actual,32)
    p.eq(actual,z,"bad")
    p.ne(mode,schema,"lookup")
    # Schema rejects empty field names and empty expected segments.
    p.read(temp,actual,1);p.eq(temp,z,"bad")
    p.read(temp,expected,2);p.eq(temp,z,"bad")
    p.pair(event,actual,expected,191,1,2);p.jmp("event")
    p.mark("lookup")
    p.pair(event,actual,expected,199,1,2)
    p.mark("event")
    p.shr(step,event,8);p.mask(event,event,255)
    p.ne(event,one,"more")
    p.eq(mode,schema,"schema_end")
    p.inc(temp,k,2);p.halt(temp)
    p.mark("schema_end")
    p.ne(count,one,"bad")
    p.inc(temp,offset,4);p.read(next_span,temp,0);p.shr(next_span,next_span,32)
    p.sub(temp,span,k);p.inc(temp,temp,-1);p.ne(temp,next_span,"bad")
    p.halt(one)
    p.mark("more")
    p.ne(event,three,"bad");p.ne(mode,schema,"restart")
    p.add(expected,expected,step);p.inc(expected,expected);p.jmp("stride")
    p.mark("restart");p.set(expected,0)
    p.mark("stride")
    p.inc(temp,offset,4);p.read(next_span,temp,0);p.shr(next_span,next_span,32)
    p.sub(temp,span,k);p.rule(step,next_span,temp,207)
    p.eq(step,z,"bad");p.lt(temp,step,"bad")
    p.add(k,k,step);p.inc(count,count,-1);p.ne(count,z,"field")
    # Nonempty objects cannot satisfy a schema unless its final field
    # returned event 1 above (a trailing space remains invalid).
    p.jmp("bad")
    p.mark("empty")
    p.ne(mode,schema,"bad");p.ne(span,one,"bad");p.read(temp,expected,2)
    p.ne(temp,z,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def symbols():
    # Input used slots; region 0 read-only slot bytes (112-byte stride),
    # region 1 writable zeroed u32 hash table. Existing name uniqueness
    # is a precondition; rehash doesn't need equality comparisons.
    p=Plan()
    used,cap,i,base,n,j,hash_,mask,bucket,temp,one,z,limit,pos,old,unused=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0);p.set(limit,96)
    p.count(cap,1);p.eq(cap,z,"bad");p.inc(mask,cap,-1)
    p.rule(temp,cap,mask,31);p.ne(temp,z,"bad");p.shr(temp,cap,1);p.lt(temp,used,"bad")
    p.mark("slot")
    p.eq(i,used,"done")
    p.inc(pos,base,8);p.read(n,pos,0);p.eq(n,z,"bad");p.lt(limit,n,"bad")
    p.inc(pos,pos);p.set(j,0);p.rule(hash_,z,z,32)
    p.mark("hash")
    p.eq(j,n,"probe_start");p.read(temp,pos,0);p.rule(hash_,hash_,temp,30)
    p.inc(j,j);p.inc(pos,pos);p.jmp("hash")
    p.mark("probe_start");p.rule(bucket,hash_,mask,31)
    p.mark("probe");p.read(old,bucket,1);p.eq(old,z,"insert")
    p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
    p.mark("insert");p.inc(i,i);p.write(bucket,i,1);p.inc(base,base,112);p.jmp("slot")
    p.mark("bad");p.halt(z)
    p.mark("done");p.halt(one)
    return p


def lookup():
    # Input used, name length. Slots byte grant, buckets u32 grant,
    # query byte grant. Return bucket+1 (low32) and slot id (high32).
    p=Plan()
    used,n,capacity,i,h,mask,bucket,slot,base,pos,temp,z,one,limit,j,word=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,96)
    p.eq(n,z,"bad");p.lt(limit,n,"bad")
    p.count(capacity,1);p.eq(capacity,z,"bad");p.inc(mask,capacity,-1)
    p.rule(temp,capacity,mask,31);p.ne(temp,z,"bad")
    p.shr(temp,capacity,1);p.lt(temp,used,"bad")
    p.rule(h,z,z,32);p.set(i,0)
    p.mark("hash")
    p.read(temp,i,2);p.rule(h,h,temp,30);p.inc(i,i);p.lt(i,n,"hash")
    p.rule(bucket,h,mask,31);p.set(j,0)
    p.mark("probe")
    p.read(slot,bucket,1);p.eq(slot,z,"found");p.lt(used,slot,"bad")
    p.inc(base,slot,-1);p.rule(base,base,z,37)
    p.inc(pos,base,8);p.read(temp,pos,0);p.ne(temp,n,"collision")
    p.inc(pos,pos);p.set(i,0)
    p.mark("compare")
    p.sub(temp,n,i);p.set(word,8);p.lt(temp,word,"short")
    p.jmp("chunk")
    p.mark("short");p.mov(word,temp)
    p.mark("chunk")
    p.prefix(h,pos,word,0);p.prefix(temp,i,word,2);p.ne(h,temp,"collision")
    p.add(i,i,word);p.add(pos,pos,word);p.lt(i,n,"compare")
    p.mark("found");p.inc(bucket,bucket);p.rule(temp,bucket,slot,24);p.halt(temp)
    p.mark("collision");p.inc(j,j);p.eq(j,capacity,"bad")
    p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
    p.mark("bad");p.halt(z)
    return p


def insertion():
    # Input value, slot id, name length. Region 0 = single writable
    # 14-word slot, region 1 = single writable bucket, region 2 = name.
    p=Plan()
    value,slot,n,pos,dst,width,word,z,one,limit,temp=range(11)
    p.set(z,0);p.set(one,1);p.set(limit,96)
    p.eq(slot,z,"bad");p.eq(n,z,"bad");p.lt(limit,n,"bad")
    p.count(temp,2);p.ne(temp,n,"bad")
    p.read(temp,z,1);p.ne(temp,z,"bad")
    p.write(z,value,0);p.set(width,7);p.prefix(word,z,width,2)
    p.rule(word,word,n,34);p.write(one,word,0)
    p.set(pos,7);p.set(dst,2);p.set(width,8)
    p.mark("next");p.lt(pos,n,"copy");p.jmp("publish")
    p.mark("copy");p.prefix(word,pos,width,2);p.write(dst,word,0)
    p.inc(pos,pos,8);p.inc(dst,dst);p.jmp("next")
    p.mark("publish");p.write(z,slot,1);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def rows():
    # Inputs record count, line count. Index of token records (u32),
    # source bytes, zeroed 4-word row records. Return 1 closed/2 open,
    # zero invalid; no C header/link decisions.
    p=Plan()
    total,lines,start,row,open_,fn,block,z,one,two,three,stop,count,pos,tmp,flags=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(three,3)
    p.lt(lines,three,"bad");p.inc(lines,lines,-3)
    p.add(total,total,total);p.add(total,total,total)
    # Exact row boundaries for version, module and profile prologue.
    for at,expected in ((3,4),(7,12),(15,20)):
        p.set(pos,at);p.read(tmp,pos,0);p.set(flags,expected);p.ne(tmp,flags,"bad")
    # Check token classes by event, exact length and bounded word.
    for at,event,n,kind in ((0,7,9,1),(4,1,6,2),(12,1,7,3),(16,1,4,4)):
        p.set(pos,at);p.read(tmp,pos,0);p.set(flags,event);p.ne(tmp,flags,"bad")
        p.inc(pos,pos);p.read(tmp,pos,0);p.set(flags,n);p.ne(tmp,flags,"bad")
        p.inc(pos,pos);p.read(pos,pos,0);p.set(tmp,min(n,8));p.prefix(flags,pos,tmp,1)
        p.set(tmp,n);p.rule(flags,flags,tmp,38);p.set(tmp,kind);p.ne(flags,tmp,"bad")
        if kind==1:
            p.inc(pos,pos,8);p.read(tmp,pos,1);p.set(flags,ord("3"));p.ne(tmp,flags,"bad")
    p.set(pos,8);p.read(tmp,pos,0);p.ne(tmp,one,"bad")
    p.set(start,20);p.set(row,0);p.set(open_,0);p.set(fn,0);p.set(block,0)
    p.mark("row");p.eq(row,lines,"done")
    p.inc(pos,start,3);p.read(stop,pos,0)
    p.lt(total,stop,"bad");p.lt(start,stop,"extent");p.jmp("bad")
    p.mark("extent");p.sub(count,stop,start);p.mask(tmp,count,3);p.ne(tmp,z,"bad");p.shr(count,count,2)
    p.add(pos,row,row);p.add(pos,pos,pos)
    p.shr(tmp,start,2);p.write(pos,tmp,2)
    p.inc(pos,pos,2);p.write(pos,count,2);p.inc(pos,pos)
    p.set(flags,0)
    p.read(tmp,start,0);p.ne(tmp,one,"link")
    p.inc(tmp,start);p.read(tmp,tmp,0);p.eq(tmp,three,"keyword")
    p.set(flags,5);p.ne(tmp,flags,"ordinary")
    p.mark("keyword")
    p.inc(flags,start,2);p.read(flags,flags,0);p.prefix(flags,flags,tmp,1)
    p.rule(flags,flags,tmp,38);p.set(tmp,5);p.ne(flags,tmp,"block")
    p.ne(count,one,"ordinary");p.set(flags,1);p.jmp("link")
    p.mark("block");p.set(tmp,6);p.ne(flags,tmp,"ordinary");p.set(flags,2);p.jmp("link")
    p.mark("ordinary");p.set(flags,0)
    p.mark("link");p.rule(flags,flags,open_,615)
    p.eq(flags,z,"advance");p.eq(flags,one,"begin");p.eq(flags,two,"end")
    p.ne(flags,three,"bad");p.eq(block,fn,"nextblock");p.write(block,row,2)
    p.mark("nextblock");p.mov(block,pos);p.jmp("advance")
    p.mark("begin");p.mov(fn,pos);p.mov(block,pos);p.set(open_,1);p.jmp("advance")
    p.mark("end");p.write(fn,row,2);p.write(block,row,2);p.set(open_,0)
    p.mark("advance");p.mov(start,stop);p.inc(row,row);p.jmp("row")
    p.mark("done");p.ne(start,total,"bad");p.inc(open_,open_);p.halt(open_)
    p.mark("bad");p.halt(z)
    return p


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    path=ROOT/"bootstrap/graph.ailig"
    original=source=path.read_text()
    for name,plan,before in (("fieldplan",fields(),"fn fillplan("),
                             ("insertplan",insertion(),"# BEGIN GENERATED JSON PLAN"),
                             ("lookupplan",lookup(),"export fn main("),
                             ("rowplan",rows(),"# BEGIN GENERATED SCOPEPLAN"),
                             ("scopeplan",symbols(),"fn tokenplan(")):
        start=f"# BEGIN GENERATED {name.upper()}\n"
        end=f"# END GENERATED {name.upper()}\n"
        code=render(plan.code,plan.labels,name,start,end)
        if start in source:
            first,rest=source.split(start,1);_,last=rest.split(end,1)
        else:
            first,last=source.split(before,1);last=before+last
        source=first+code+last
    if args.check:
        if source!=original: raise SystemExit("index plans are stale")
    else:
        path.write_text(source)

if __name__=="__main__": main()
