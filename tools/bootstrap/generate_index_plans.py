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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    path=ROOT/"bootstrap/graph.ailig"
    original=source=path.read_text()
    for name,plan,before in (("fieldplan",fields(),"fn fillplan("),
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
