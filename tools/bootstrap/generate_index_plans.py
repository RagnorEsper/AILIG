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


def metadata():
    # Index, source, row index, writable metadata (3 u64 per row).
    p=Plan()
    rows,row,rp,mp,start,count,next_,flags,word,pos,n,event,tmp,j,z,one=range(16)
    p.set(z,0);p.set(one,1);p.set(row,0);p.set(rp,0);p.set(mp,0)
    p.mark("row");p.eq(row,rows,"done")
    p.read(start,rp,2);p.inc(tmp,rp,2);p.read(count,tmp,2);p.inc(tmp,tmp);p.read(next_,tmp,2)
    p.eq(count,z,"bad");p.rule(tmp,start,count,24);p.write(mp,tmp,3)
    p.add(pos,start,start);p.add(pos,pos,pos);p.read(event,pos,0)
    p.inc(tmp,pos);p.read(n,tmp,0);p.inc(tmp,tmp);p.read(pos,tmp,0)
    p.set(flags,0);p.set(word,0);p.ne(event,one,"second")
    p.eq(n,z,"second");p.set(j,0)
    p.mark("scan");p.add(tmp,pos,j);p.read(tmp,tmp,1);p.eq(tmp,z,"second")
    p.inc(j,j);p.lt(j,n,"scan");p.set(flags,1)
    p.set(tmp,8);p.lt(tmp,n,"second")
    p.prefix(word,pos,n,1);p.rule(tmp,word,n,47);p.set(j,2);p.ne(tmp,j,"second")
    p.inc(flags,flags,2)
    p.mark("second")
    p.eq(count,one,"write");p.inc(pos,start);p.add(pos,pos,pos);p.add(pos,pos,pos)
    p.read(event,pos,0);p.ne(event,one,"write")
    p.inc(tmp,pos);p.read(n,tmp,0);p.set(j,5);p.ne(n,j,"write")
    p.inc(tmp,tmp);p.read(pos,tmp,0);p.prefix(tmp,pos,n,1)
    p.rule(tmp,tmp,n,47);p.set(j,4);p.ne(tmp,j,"write");p.inc(flags,flags,4)
    p.mark("write");p.inc(tmp,mp);p.rule(j,next_,flags,24);p.write(tmp,j,3)
    p.inc(tmp,tmp);p.write(tmp,word,3);p.inc(mp,mp,3);p.inc(rp,rp,4);p.inc(row,row);p.jmp("row")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def event_size():
    # Inputs start/stop/used. Metadata contains packed start/count,
    # next/flags and first word. Return count and 1(edge)/2(return).
    p=Plan()
    start,stop,used,index,total,count,base,words,flags,word,n,next_,tmp,z,one,invalid=range(16)
    p.set(z,0);p.set(one,1);p.set(invalid,-1)
    p.inc(tmp,start);p.lt(tmp,stop,"range");p.jmp("bad")
    p.mark("range");p.lt(stop,used,"init");p.jmp("bad")
    p.mark("init");p.sub(total,stop,start);p.set(index,0);p.set(count,0)
    p.mark("row");p.add(base,start,index);p.times3(base,base,tmp)
    p.read(words,base,0);p.shr(n,words,32);p.eq(n,z,"bad")
    p.inc(tmp,base);p.read(flags,tmp,0);p.shr(flags,flags,32);p.mask(flags,flags,1);p.eq(flags,z,"bad")
    p.inc(tmp,tmp);p.read(word,tmp,0)
    p.rule(tmp,index,total,24);p.op(9,next_,tmp,n,word,48)
    p.eq(next_,invalid,"bad");p.eq(next_,z,"ret")
    p.inc(tmp,invalid,-1);p.eq(next_,tmp,"edge")
    p.inc(tmp,index);p.ne(next_,tmp,"bad");p.lt(next_,total,"more");p.jmp("bad")
    p.mark("more");p.add(count,count,n);p.inc(count,count);p.mov(index,next_);p.jmp("row")
    p.mark("ret");p.inc(tmp,index);p.ne(tmp,total,"bad");p.add(count,count,n);p.inc(count,count,2)
    p.set(tmp,2);p.rule(tmp,count,tmp,24);p.halt(tmp)
    p.mark("edge");p.inc(tmp,index);p.ne(tmp,total,"bad");p.rule(tmp,count,one,24);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def event_fill():
    # Inputs start/last/count, return flag. Region1 is a writable
    # four-u32 event record array. Only word zero is an ordinal selector.
    p=Plan()
    row,last,expected,returns,base,word,src,n,i,dst,out,tmp,z,one,sep,entry=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(dst,0)
    p.set(sep,-1);p.mask(sep,sep,0xffffffff);p.inc(entry,sep,-1)
    p.mark("row");p.eq(row,last,"finish")
    p.times3(base,row,tmp);p.read(word,base,0);p.mask(src,word,0xffffffff);p.shr(n,word,32)
    p.mark("token");p.eq(n,z,"separator")
    p.write(dst,src,1);p.inc(dst,dst,4);p.inc(i,i);p.inc(src,src);p.inc(n,n,-1);p.jmp("token")
    p.mark("separator");p.write(dst,sep,1);p.inc(dst,dst,4);p.inc(i,i);p.inc(row,row);p.jmp("row")
    p.mark("finish");p.eq(returns,z,"patch");p.inc(tmp,entry,-1);p.write(dst,tmp,1);p.inc(i,i)
    p.mark("patch");p.ne(i,expected,"bad");p.set(tmp,4);p.write(tmp,entry,1);p.halt(i)
    p.mark("bad");p.halt(z)
    return p


def schedule():
    # Inputs base/count/function-mode. Region0 metadata; owned region1
    # request words. A sentinel preserves failure order after valid prefix.
    p=Plan()
    base,count,mode,state,budget,offset,phase,row,mp,flags,next_,event,used,tmp,z,one=range(16)
    p.set(z,0);p.set(one,1);p.set(used,0);p.set(state,2);p.mov(budget,count)
    p.inc(tmp,count);p.op(16,a=tmp,imm=1)
    p.mark("step");p.set(tmp,5);p.eq(state,tmp,"publish")
    p.eq(budget,z,"bad");p.inc(budget,budget,-1)
    p.shr(offset,state,3);p.lt(offset,count,"request");p.jmp("bad")
    p.mark("request");p.mask(phase,state,7);p.set(tmp,2);p.lt(phase,tmp,"bad")
    p.set(tmp,4);p.lt(tmp,phase,"bad")
    p.add(row,base,offset);p.times3(mp,row,tmp);p.inc(mp,mp);p.read(flags,mp,0)
    p.mask(next_,flags,0xffffffff);p.shr(flags,flags,32)
    p.eq(mode,z,"module")
    # Function block interval check occurs before semantic request.
    p.inc(tmp,row);p.lt(tmp,next_,"bound");p.jmp("bad")
    p.mark("bound");p.add(tmp,base,count);p.lt(tmp,next_,"bad")
    p.sub(next_,next_,base);p.inc(next_,next_,-1);p.shr(flags,flags,2);p.jmp("record")
    p.mark("module");p.shr(flags,flags,1)
    p.mark("record");p.mask(flags,flags,1)
    p.add(tmp,row,row);p.add(tmp,tmp,tmp);p.add(tmp,tmp,tmp);p.add(tmp,tmp,phase)
    p.write(used,tmp,1);p.inc(used,used)
    p.add(event,next_,next_);p.add(event,event,flags)
    p.op(9,state,state,event,count,45)
    p.set(tmp,-1);p.ne(state,tmp,"step")
    p.mark("bad");p.set(tmp,-1);p.mask(tmp,tmp,0xffffffff);p.write(used,tmp,1);p.inc(used,used)
    p.mark("publish");p.op(18,a=used,imm=1)
    return p

def signature_plan():
    # Inputs token count, block flag, remaining parameter limit, name
    # record byte offset (r13). Regions: raw records, source, descriptors.
    p=Plan()
    count,block,limit,i,state,used,prev,ev,n,pos,word,j,tmp,other,z,bad=range(16)
    p.set(z,0);p.set(bad,-1);p.set(state,0);p.set(used,0);p.set(prev,0);p.set(i,0)
    p.set(tmp,4);p.lt(count,tmp,"bad")
    p.inc(tmp,other,4);p.op(19,ev,tmp,imm=0);p.set(tmp,1);p.ne(ev,tmp,"bad")
    p.inc(tmp,other,12);p.op(19,n,tmp,imm=0);p.eq(n,z,"bad");p.set(tmp,96);p.lt(tmp,n,"bad")
    p.mov(tmp,count);p.lt(limit,tmp,"limited");p.jmp("allocate")
    p.mark("limited");p.mov(tmp,limit)
    p.mark("allocate");p.add(tmp,tmp,tmp);p.inc(tmp,tmp,2);p.op(16,a=tmp,imm=2)
    for _ in range(4): p.add(count,count,count)
    p.mark("token");p.eq(i,count,"end")
    p.inc(tmp,i,4);p.op(19,ev,tmp,imm=0)
    p.inc(tmp,i,8);p.op(19,pos,tmp,imm=0)
    p.inc(tmp,i,12);p.op(19,n,tmp,imm=0)
    p.set(tmp,1);p.ne(ev,tmp,"word")
    p.mask(tmp,state,15);p.set(other,4);p.eq(tmp,other,"parameter")
    p.set(other,5);p.ne(tmp,other,"word")
    p.mark("parameter");p.set(tmp,96);p.lt(tmp,n,"bad");p.eq(n,z,"bad")
    p.eq(prev,z,"remember")
    p.inc(tmp,prev,11);p.op(19,ev,tmp,imm=0)
    p.inc(tmp,prev,7);p.op(19,word,tmp,imm=0);p.set(j,0)
    p.mark("compare");p.lt(j,ev,"left");p.lt(j,n,"left");p.jmp("remember")
    p.mark("left");p.set(other,0);p.lt(j,ev,"left_byte");p.jmp("right")
    p.mark("left_byte");p.add(tmp,word,j);p.read(other,tmp,1)
    p.mark("right");p.set(tmp,0);p.lt(j,n,"right_byte");p.jmp("pair")
    p.mark("right_byte");p.add(tmp,pos,j);p.read(tmp,tmp,1)
    p.mark("pair");p.rule(other,other,tmp,49);p.set(tmp,9);p.op(9,state,tmp,state,other,50)
    p.eq(state,bad,"bad");p.inc(j,j);p.jmp("compare")
    p.mark("remember");p.inc(prev,i);p.set(ev,1)
    p.mark("word");p.mov(other,ev);p.set(j,0);p.set(tmp,2);p.eq(ev,tmp,"digit")
    p.set(word,0);p.set(tmp,8);p.lt(tmp,n,"first");p.prefix(word,pos,n,1)
    p.mark("first");p.ne(i,z,"step");p.eq(block,z,"step")
    p.set(tmp,1);p.ne(ev,tmp,"bad");p.rule(tmp,word,n,38);p.set(j,6);p.ne(tmp,j,"bad")
    p.set(word,28262);p.jmp("step")
    p.mark("digit");p.add(tmp,pos,j);p.read(word,tmp,1);p.inc(j,j)
    p.mark("step");p.op(9,state,ev,state,word,50);p.eq(state,bad,"bad")
    p.mask(tmp,state,15);p.set(word,8);p.ne(tmp,word,"next")
    p.eq(prev,z,"bad");p.lt(used,limit,"record");p.jmp("bad")
    p.mark("record");p.add(tmp,used,used);p.inc(tmp,tmp,2);p.shr(word,state,8);p.write(tmp,word,2)
    p.inc(tmp,tmp);p.inc(word,prev,-1);p.shr(word,word,4);p.write(tmp,word,2);p.inc(used,used)
    p.mark("next");p.set(tmp,2);p.ne(other,tmp,"advance");p.lt(j,n,"more_digit")
    p.mark("advance");p.inc(i,i,16);p.jmp("token")
    p.mark("more_digit");p.set(ev,8);p.jmp("digit")
    p.mark("end");p.eq(block,z,"eof")
    p.set(ev,4);p.set(word,15917);p.op(9,state,ev,state,word,50);p.eq(state,bad,"bad")
    p.set(ev,1);p.set(word,1819242338);p.op(9,state,ev,state,word,50);p.eq(state,bad,"bad")
    p.mark("eof");p.set(ev,5);p.op(9,state,ev,state,z,50);p.eq(state,bad,"bad")
    p.write(z,state,2);p.set(tmp,1);p.write(tmp,used,2);p.op(18,a=tmp,imm=2)
    p.mark("bad");p.halt(z)
    return p


def parameter_plan():
    # Input parameter count. Regions: descriptors, raw header, source,
    # exact zero-filled 112-byte records (type, length, name, padding).
    p=Plan()
    count,i,slot,cursor,type_,idx,pos,n,word,width,tmp,remain,z,one,limit,unused=range(16)
    p.set(z,0);p.set(i,0);p.set(slot,0);p.set(one,1);p.set(limit,96);p.eq(count,z,"bad")
    p.add(tmp,count,count);p.add(width,tmp,tmp);p.add(word,width,width)
    p.add(tmp,tmp,width);p.add(tmp,tmp,word);p.op(16,a=tmp,imm=3)
    p.mark("item");p.eq(i,count,"done")
    p.add(tmp,i,i);p.inc(tmp,tmp,2);p.read(type_,tmp,0);p.inc(tmp,tmp);p.read(idx,tmp,0)
    for _ in range(4): p.add(idx,idx,idx)
    p.inc(tmp,idx,8);p.op(19,pos,tmp,imm=1);p.inc(tmp,idx,12);p.op(19,n,tmp,imm=1)
    p.eq(n,z,"bad");p.lt(limit,n,"bad");p.count(tmp,2);p.add(word,pos,n);p.lt(tmp,word,"bad")
    p.write(slot,type_,3);p.inc(cursor,slot);p.set(width,4);p.lt(n,width,"first_short");p.jmp("first")
    p.mark("first_short");p.mov(width,n)
    p.mark("first");p.prefix(word,pos,width,2);p.rule(word,n,word,24);p.write(cursor,word,3)
    p.add(pos,pos,width);p.sub(remain,n,width);p.inc(cursor,cursor)
    p.mark("copy");p.eq(remain,z,"advance");p.set(width,8);p.lt(remain,width,"short");p.jmp("chunk")
    p.mark("short");p.mov(width,remain)
    p.mark("chunk");p.prefix(word,pos,width,2);p.write(cursor,word,3)
    p.add(pos,pos,width);p.inc(cursor,cursor);p.sub(remain,remain,width);p.jmp("copy")
    p.mark("advance");p.inc(slot,slot,14);p.inc(i,i);p.jmp("item")
    p.mark("done");p.op(18,a=count,imm=3)
    p.mark("bad");p.halt(z)
    return p


def payload_plan():
    # Input type tag, quoted token length. Region0 borrowed bytes.
    p=Plan()
    tag,n,i,state,word,z,bad,one=range(8)
    p.set(z,0);p.set(bad,-1);p.set(one,1);p.set(i,2);p.lt(n,i,"bad")
    p.inc(n,n,-1);p.set(i,1);p.set(state,0)
    p.mark("byte");p.eq(i,n,"end");p.read(word,i,0)
    p.op(9,state,word,tag,state,54);p.eq(state,bad,"bad");p.inc(i,i);p.jmp("byte")
    p.mark("end");p.set(word,256);p.op(9,state,word,tag,state,54);p.eq(state,bad,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    path=ROOT/"bootstrap/graph.ailig"
    original=source=path.read_text()
    for name,plan,before in (("eventfill",event_fill(),"# BEGIN GENERATED FIELDPLAN"),
                             ("eventsize",event_size(),"# BEGIN GENERATED FIELDPLAN"),
                             ("fieldplan",fields(),"fn fillplan("),
                             ("insertplan",insertion(),"# BEGIN GENERATED JSON PLAN"),
                             ("lookupplan",lookup(),"export fn main("),
                             ("metaplan",metadata(),"fn rowkeyword("),
                             ("paramplan",parameter_plan(),"fn rowkeyword("),
                             ("payloadplan",payload_plan(),"fn rowkeyword("),
                             ("rowplan",rows(),"# BEGIN GENERATED SCOPEPLAN"),
                             ("scheduleplan",schedule(),"# BEGIN GENERATED SCOPEPLAN"),
                             ("scopeplan",symbols(),"fn tokenplan("),
                             ("signatureplan",signature_plan(),"fn tokenplan(")):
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
