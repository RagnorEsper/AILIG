"""Optional editor/checker for AILIG field and symbol-index plans."""
import argparse
from pathlib import Path
from generate_json_plan import generate as generate_json, render
from selector_registry import SELECTORS, SHARDS, RULE_EXPORTS, shard

ROOT=Path(__file__).resolve().parents[2]


class Plan:
    def __init__(self):
        self.code=[]; self.labels={}
    def op(self,op,d=0,a=0,b=0,c=0,imm=0,note=""):
        if not all(0 <= reg < 16 for reg in (d,a,b,c)):
            raise ValueError(f"register outside word-machine ABI: {(op,d,a,b,c)}")
        self.code.append((op,d,a,b,c,imm,note or f"op{op} d{d} a{a} b{b} imm={imm}"))
    def mark(self,name):
        if name in self.labels:
            raise ValueError("duplicate plan label: "+name)
        self.labels[name]=len(self.code)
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


def scope_upsert_plan():
    # Full writable dense/bucket grants; duplicate, growth request or
    # atomic in-capacity insertion. Result 1 inserted, 2 duplicate, 3 grow.
    p=Plan()
    used,n,value,cap,i,h,mask,bucket,slot,base,pos,tmp,z,one,j,word=range(16)
    p.set(z,0);p.set(one,1);p.set(tmp,96);p.eq(n,z,"bad");p.lt(tmp,n,"bad")
    p.set(tmp,-1);p.eq(value,tmp,"bad");p.count(tmp,2);p.ne(tmp,n,"bad")
    p.count(cap,1);p.shr(tmp,cap,1);p.lt(tmp,used,"bad")
    p.set(word,1048576);p.lt(word,tmp,"bad")
    p.set(word,112);p.rule(word,tmp,word,111);p.count(pos,0);p.ne(word,pos,"bad")
    p.eq(cap,z,"grow");p.inc(mask,cap,-1);p.rule(tmp,cap,mask,31);p.ne(tmp,z,"bad")
    p.rule(h,z,z,32);p.set(i,0)
    p.mark("hash");p.read(tmp,i,2);p.rule(h,h,tmp,30);p.inc(i,i);p.lt(i,n,"hash")
    p.rule(bucket,h,mask,31);p.set(j,0)
    p.mark("probe");p.read(slot,bucket,1);p.eq(slot,z,"empty");p.lt(used,slot,"bad")
    p.inc(base,slot,-1);p.rule(base,base,z,37)
    p.inc(pos,base,8);p.read(tmp,pos,0);p.ne(tmp,n,"collision")
    p.inc(pos,pos);p.set(i,0)
    p.mark("compare");p.sub(tmp,n,i);p.set(word,8);p.lt(tmp,word,"short");p.jmp("chunk")
    p.mark("short");p.mov(word,tmp)
    p.mark("chunk");p.prefix(h,pos,word,0);p.prefix(tmp,i,word,2);p.ne(h,tmp,"collision")
    p.add(i,i,word);p.add(pos,pos,word);p.lt(i,n,"compare");p.set(tmp,2);p.halt(tmp)
    p.mark("collision");p.inc(j,j);p.eq(j,cap,"bad")
    p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
    p.mark("empty");p.shr(tmp,cap,1);p.eq(used,tmp,"grow")
    p.rule(base,used,z,37);p.mov(pos,base);p.inc(j,base,112);p.set(word,8)
    p.mark("clear");p.op(23,a=pos,b=z,c=word,imm=0);p.inc(pos,pos,8);p.lt(pos,j,"clear")
    p.op(23,a=base,b=value,c=word,imm=0);p.inc(pos,base,8);p.write(pos,n,0);p.inc(pos,pos)
    p.op(24,a=z,b=pos,c=n,imm=2);p.inc(tmp,used);p.write(bucket,tmp,1);p.halt(one)
    p.mark("grow");p.set(tmp,1048576);p.eq(used,tmp,"bad");p.set(tmp,3);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def pending_call_append_plan():
    # Retained byte owner and logical count; growth and publication
    # determined by the rule, not by the host continuation.
    p=Plan()
    count,target,vertices,cap,need,tmp,newcap,z,one,limit,at,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,1048576)
    p.lt(limit,vertices,"bad");p.lt(target,vertices,"extent");p.jmp("bad")
    p.mark("extent");p.lt(count,limit,"capacity");p.jmp("bad")
    p.mark("capacity");p.count(cap,0);p.mask(tmp,cap,3);p.ne(tmp,z,"bad");p.shr(cap,cap,2)
    p.lt(limit,cap,"bad");p.lt(cap,count,"bad");p.inc(need,count)
    p.lt(cap,need,"growth");p.jmp("write")
    p.mark("growth");p.rule(newcap,cap,need,271);p.lt(newcap,need,"bad");p.lt(limit,newcap,"bad")
    p.add(tmp,newcap,newcap);p.add(tmp,tmp,tmp);p.op(16,a=tmp,imm=0)
    p.mark("write");p.add(at,count,count);p.add(at,at,at);p.op(22,a=at,b=target,imm=0);p.halt(need)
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


def token_layout_owned():
    # One V6 transaction: raw records/source -> three retained byte
    # owners (index, rows, metadata). The summary is one caller word.
    # No raw pointer or owner address becomes a register.
    p=Plan()
    n,size,i,extent,line,event,offset,length,prevline,prevend,rowstart,lines,tmp,other,z,bodybytes=range(16)
    p.set(z,0);p.set(i,0);p.set(prevline,0);p.set(prevend,0);p.set(rowstart,0);p.set(lines,0);p.set(bodybytes,0)
    p.eq(n,z,"protocol");p.lt(size,n,"protocol");p.set(tmp,1048577);p.lt(size,tmp,"extent");p.jmp("protocol")
    p.mark("extent");p.set(tmp,16);p.rule(extent,n,tmp,111);p.count(tmp,0);p.ne(tmp,extent,"protocol")
    p.count(tmp,1);p.ne(tmp,size,"protocol")
    for region in (2,3,4):
        p.count(tmp,region);p.ne(tmp,z,"protocol")
    p.count(tmp,5);p.set(other,1);p.ne(tmp,other,"protocol")
    p.op(16,a=extent,imm=2)
    p.mark("token");p.op(19,line,i,imm=0);p.inc(tmp,i,4);p.op(19,event,tmp,imm=0)
    p.inc(tmp,tmp,4);p.op(19,offset,tmp,imm=0);p.inc(tmp,tmp,4);p.op(19,length,tmp,imm=0)
    p.rule(tmp,offset,length,24);p.rule(other,size,event,24);p.rule(tmp,tmp,other,599)
    p.set(other,-1);p.eq(tmp,other,"protocol");p.mov(n,tmp)
    p.rule(tmp,line,offset,24);p.rule(other,prevline,prevend,24);p.rule(tmp,tmp,other,607);p.eq(tmp,z,"protocol")
    p.mov(prevend,n);p.eq(line,prevline,"store")
    p.eq(i,z,"newrow");p.inc(tmp,rowstart,12);p.shr(other,i,2);p.op(22,a=tmp,b=other,imm=2)
    p.mark("newrow");p.mov(rowstart,i);p.inc(lines,lines)
    p.mark("store");p.mov(prevline,line);p.op(22,a=i,b=event,imm=2)
    p.inc(tmp,i,4);p.op(22,a=tmp,b=length,imm=2);p.inc(tmp,tmp,4);p.op(22,a=tmp,b=offset,imm=2)
    p.set(tmp,80);p.lt(i,tmp,"advance");p.add(bodybytes,bodybytes,length)
    p.mark("advance");p.inc(i,i,16);p.ne(i,extent,"token")
    p.inc(tmp,rowstart,12);p.shr(other,i,2);p.op(22,a=tmp,b=other,imm=2);p.write(z,bodybytes,5)
    # Same register file, now byte offsets. Exact protocol prologue
    # rules and line linkage are shared with selector 39.
    total,_size,start,row,open_,fn,block,zero,one,two,three,stop,count,pos,tmp,flags=range(16)
    p.mov(total,extent);p.mov(start,lines);p.set(zero,0);p.set(one,1);p.set(two,2);p.set(three,3)
    p.lt(start,three,"invalid");p.inc(_size,start,-3) # body row count
    p.set(tmp,16);p.rule(tmp,_size,tmp,111);p.op(16,a=tmp,imm=3)
    for at,expected in ((12,4),(28,12),(60,20)):
        p.set(pos,at);p.op(19,tmp,pos,imm=2);p.set(flags,expected);p.ne(tmp,flags,"invalid")
    for at,ev,n,kind in ((0,7,9,1),(16,1,6,2),(48,1,7,3),(64,1,4,4)):
        p.set(pos,at);p.op(19,tmp,pos,imm=2);p.set(flags,ev);p.ne(tmp,flags,"invalid")
        p.inc(pos,pos,4);p.op(19,tmp,pos,imm=2);p.set(flags,n);p.ne(tmp,flags,"invalid")
        p.inc(pos,pos,4);p.op(19,pos,pos,imm=2);p.set(tmp,min(n,8));p.prefix(flags,pos,tmp,1)
        p.set(tmp,n);p.rule(flags,flags,tmp,38);p.set(tmp,kind);p.ne(flags,tmp,"invalid")
        if kind==1:
            p.inc(pos,pos,8);p.read(tmp,pos,1);p.set(flags,ord("3"));p.ne(tmp,flags,"invalid")
    p.set(pos,32);p.op(19,tmp,pos,imm=2);p.ne(tmp,one,"invalid")
    p.set(start,80);p.set(row,0);p.set(open_,0);p.set(fn,0);p.set(block,0)
    p.mark("row");p.eq(row,_size,"rowdone")
    p.inc(pos,start,12);p.op(19,stop,pos,imm=2);p.add(stop,stop,stop);p.add(stop,stop,stop)
    p.lt(total,stop,"invalid");p.lt(start,stop,"rowextent");p.jmp("invalid")
    p.mark("rowextent");p.sub(count,stop,start);p.mask(tmp,count,15);p.ne(tmp,zero,"invalid");p.shr(count,count,4)
    p.set(tmp,16);p.rule(pos,row,tmp,111);p.shr(tmp,start,4);p.op(22,a=pos,b=tmp,imm=3)
    p.inc(pos,pos,8);p.op(22,a=pos,b=count,imm=3);p.inc(pos,pos,4)
    p.set(flags,0);p.op(19,tmp,start,imm=2);p.ne(tmp,one,"link")
    p.inc(tmp,start,4);p.op(19,tmp,tmp,imm=2);p.eq(tmp,three,"keyword")
    p.set(flags,5);p.ne(tmp,flags,"ordinary")
    p.mark("keyword");p.inc(flags,start,8);p.op(19,flags,flags,imm=2);p.prefix(flags,flags,tmp,1)
    p.rule(flags,flags,tmp,38);p.set(tmp,5);p.ne(flags,tmp,"block")
    p.ne(count,one,"ordinary");p.set(flags,1);p.jmp("link")
    p.mark("block");p.set(tmp,6);p.ne(flags,tmp,"ordinary");p.set(flags,2);p.jmp("link")
    p.mark("ordinary");p.set(flags,0)
    p.mark("link");p.rule(flags,flags,open_,615);p.eq(flags,zero,"rowadvance");p.eq(flags,one,"begin");p.eq(flags,two,"close")
    p.ne(flags,three,"invalid");p.eq(block,fn,"nextblock");p.op(22,a=block,b=row,imm=3)
    p.mark("nextblock");p.mov(block,pos);p.jmp("rowadvance")
    p.mark("begin");p.mov(fn,pos);p.mov(block,pos);p.set(open_,1);p.jmp("rowadvance")
    p.mark("close");p.op(22,a=fn,b=row,imm=3);p.op(22,a=block,b=row,imm=3);p.set(open_,0)
    p.mark("rowadvance");p.mov(start,stop);p.inc(row,row);p.jmp("row")
    p.mark("rowdone");p.ne(start,total,"invalid");p.inc(open_,open_)
    p.read(tmp,zero,5);p.rule(tmp,tmp,open_,24);p.write(zero,tmp,5)
    p.set(tmp,24);p.rule(tmp,_size,tmp,111);p.op(16,a=tmp,imm=4)
    # Metadata directly from the same owners (selector 40 semantics).
    rows,row,rp,mp,start,count,next_,flags,word,pos,n,event,tmp,j,z,one=range(16)
    p.mov(rows,_size);p.set(z,0);p.set(one,1);p.set(row,0);p.set(rp,0);p.set(mp,0)
    p.mark("meta");p.eq(row,rows,"success")
    p.op(19,start,rp,imm=3);p.inc(tmp,rp,8);p.op(19,count,tmp,imm=3);p.inc(tmp,tmp,4);p.op(19,next_,tmp,imm=3)
    p.eq(count,z,"protocol");p.lt(next_,rows,"metarow");p.jmp("protocol")
    p.mark("metarow");p.rule(tmp,start,count,24);p.set(j,8);p.op(23,a=mp,b=tmp,c=j,imm=4)
    p.set(tmp,16);p.rule(pos,start,tmp,111);p.op(19,event,pos,imm=2)
    p.inc(tmp,pos,4);p.op(19,n,tmp,imm=2);p.inc(tmp,tmp,4);p.op(19,pos,tmp,imm=2)
    p.set(flags,0);p.set(word,0);p.ne(event,one,"second");p.eq(n,z,"second");p.set(j,0)
    p.mark("scan");p.add(tmp,pos,j);p.read(tmp,tmp,1);p.eq(tmp,z,"second")
    p.inc(j,j);p.lt(j,n,"scan");p.set(flags,1)
    p.set(tmp,8);p.lt(tmp,n,"second");p.prefix(word,pos,n,1);p.rule(tmp,word,n,47);p.set(j,2);p.ne(tmp,j,"second");p.inc(flags,flags,2)
    p.mark("second");p.eq(count,one,"metawrite");p.inc(pos,start);p.set(tmp,16);p.rule(pos,pos,tmp,111)
    p.op(19,event,pos,imm=2);p.ne(event,one,"metawrite")
    p.inc(tmp,pos,4);p.op(19,n,tmp,imm=2);p.set(j,5);p.ne(n,j,"metawrite")
    p.inc(tmp,tmp,4);p.op(19,pos,tmp,imm=2);p.prefix(tmp,pos,n,1);p.rule(tmp,tmp,n,47);p.set(j,4);p.ne(tmp,j,"metawrite");p.inc(flags,flags,4)
    p.mark("metawrite");p.inc(tmp,mp,8);p.rule(j,next_,flags,24)
    p.set(n,8);p.op(23,a=tmp,b=j,c=n,imm=4);p.inc(tmp,tmp,8);p.op(23,a=tmp,b=word,c=n,imm=4)
    p.inc(mp,mp,24);p.inc(rp,rp,16);p.inc(row,row);p.jmp("meta")
    p.mark("success");p.set(z,1);p.halt(z)
    p.mark("invalid");p.set(z,0);p.halt(z)
    p.mark("protocol");p.set(z,2);p.halt(z)
    return p


def token_layout_release():
    # Four retained owners: index, rows, metadata, event workspace.
    p=Plan();p.set(0,0)
    for region in range(4):p.op(16,a=0,imm=region)
    p.set(0,1);p.halt(0)
    return p


def token_event_owned():
    # Size, grow (only if needed), fill into a single retained owner.
    # Return exactly the selector 41 count/return-kind word.
    p=Plan()
    start,stop,used,index,total,count,base,words,flags,word,n,next_,tmp,z,one,invalid=range(16)
    p.set(z,0);p.set(one,1);p.set(invalid,-1)
    p.inc(tmp,start);p.lt(tmp,stop,"range");p.jmp("bad")
    p.mark("range");p.lt(stop,used,"init");p.jmp("bad")
    p.mark("init");p.sub(total,stop,start);p.set(index,0);p.set(count,0)
    p.mark("size");p.add(base,start,index);p.times3(base,base,tmp)
    p.read(words,base,0);p.shr(n,words,32);p.eq(n,z,"bad")
    p.inc(tmp,base);p.read(flags,tmp,0);p.shr(flags,flags,32);p.mask(flags,flags,1);p.eq(flags,z,"bad")
    p.inc(tmp,tmp);p.read(word,tmp,0)
    p.rule(tmp,index,total,24);p.op(9,next_,tmp,n,word,48)
    p.eq(next_,invalid,"bad");p.eq(next_,z,"ret")
    p.inc(tmp,invalid,-1);p.eq(next_,tmp,"edge")
    p.inc(tmp,index);p.ne(next_,tmp,"bad");p.lt(next_,total,"more");p.jmp("bad")
    p.mark("more");p.add(count,count,n);p.inc(count,count);p.mov(index,next_);p.jmp("size")
    p.mark("ret");p.inc(tmp,index);p.ne(tmp,total,"bad");p.add(count,count,n);p.inc(count,count,2);p.set(flags,2);p.jmp("reserve")
    p.mark("edge");p.inc(tmp,index);p.ne(tmp,total,"bad");p.set(flags,1);p.inc(stop,stop,-1)
    p.mark("reserve");p.eq(count,z,"bad");p.set(tmp,2097154);p.lt(tmp,count,"bad")
    p.set(tmp,16);p.rule(tmp,count,tmp,111);p.count(base,1);p.lt(base,tmp,"grow");p.jmp("fill")
    p.mark("grow");p.op(16,a=tmp,imm=1)
    p.mark("fill");p.set(index,0);p.set(total,0);p.set(invalid,-1);p.mask(invalid,invalid,0xffffffff)
    p.mark("row");p.eq(start,stop,"finish")
    p.times3(base,start,tmp);p.read(words,base,0);p.mask(word,words,0xffffffff);p.shr(n,words,32)
    p.mark("token");p.eq(n,z,"separator");p.op(22,a=total,b=word,imm=1);p.inc(total,total,16);p.inc(index,index);p.inc(word,word);p.inc(n,n,-1);p.jmp("token")
    p.mark("separator");p.op(22,a=total,b=invalid,imm=1);p.inc(total,total,16);p.inc(index,index);p.inc(start,start);p.jmp("row")
    p.mark("finish");p.eq(flags,one,"patch");p.inc(tmp,invalid,-2);p.op(22,a=total,b=tmp,imm=1);p.inc(index,index)
    p.mark("patch");p.ne(index,count,"bad");p.set(tmp,16);p.inc(base,invalid,-1);p.op(22,a=tmp,b=base,imm=1)
    p.rule(tmp,count,flags,24);p.halt(tmp)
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

def signature_plan(full=False):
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
    p.mark("allocate");p.add(tmp,tmp,tmp);p.inc(tmp,tmp,2)
    if full:
        p.set(word,8);p.rule(tmp,tmp,word,111)
    p.op(16,a=tmp,imm=2)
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
    p.mark("record")
    if full:
        p.set(tmp,16);p.rule(tmp,used,tmp,111);p.inc(tmp,tmp,16);p.shr(word,state,8)
        p.set(ev,8);p.op(23,a=tmp,b=word,c=ev,imm=2)
        p.inc(tmp,tmp,8);p.inc(word,prev,-1);p.shr(word,word,4);p.op(23,a=tmp,b=word,c=ev,imm=2)
    else:
        p.add(tmp,used,used);p.inc(tmp,tmp,2);p.shr(word,state,8);p.write(tmp,word,2)
        p.inc(tmp,tmp);p.inc(word,prev,-1);p.shr(word,word,4);p.write(tmp,word,2)
    p.inc(used,used)
    p.mark("next");p.set(tmp,2);p.ne(other,tmp,"advance");p.lt(j,n,"more_digit")
    p.mark("advance");p.inc(i,i,16);p.jmp("token")
    p.mark("more_digit");p.set(ev,8);p.jmp("digit")
    p.mark("end");p.eq(block,z,"eof")
    p.set(ev,4);p.set(word,15917);p.op(9,state,ev,state,word,50);p.eq(state,bad,"bad")
    p.set(ev,1);p.set(word,1819242338);p.op(9,state,ev,state,word,50);p.eq(state,bad,"bad")
    p.mark("eof");p.set(ev,5);p.op(9,state,ev,state,z,50);p.eq(state,bad,"bad")
    if full:
        # Materialize the exact parameter owner, retaining only the
        # accepted result type as the scalar. The descriptor owner is
        # private and automatically cleaned by V5.
        p.mov(bad,state);p.mov(count,used)
        count,i,slot,cursor,type_,idx,pos,n,word,width,tmp,remain,z,one,limit,result=range(16)
        p.set(z,0);p.set(i,0);p.set(slot,0);p.set(limit,96);p.eq(count,z,"materialized")
        p.set(tmp,112);p.rule(tmp,count,tmp,111);p.op(16,a=tmp,imm=3)
        p.mark("item");p.eq(i,count,"materialized")
        p.set(tmp,16);p.rule(tmp,i,tmp,111);p.inc(tmp,tmp,16);p.set(width,8)
        p.prefix(type_,tmp,width,2);p.inc(tmp,tmp,8);p.prefix(idx,tmp,width,2)
        p.set(tmp,16);p.rule(idx,idx,tmp,111)
        p.inc(tmp,idx,8);p.op(19,pos,tmp,imm=0);p.inc(tmp,idx,12);p.op(19,n,tmp,imm=0)
        p.eq(n,z,"bad");p.lt(limit,n,"bad");p.count(tmp,1);p.add(word,pos,n);p.lt(tmp,word,"bad")
        p.op(23,a=slot,b=type_,c=width,imm=3);p.inc(cursor,slot,8);p.op(22,a=cursor,b=n,imm=3)
        p.inc(cursor,cursor,4);p.op(24,a=pos,b=cursor,c=n,imm=0x31)
        p.inc(slot,slot,112);p.inc(i,i);p.jmp("item")
        p.mark("materialized");p.inc(result,result);p.halt(result)
    else:
        p.write(z,state,2);p.set(tmp,1);p.write(tmp,used,2);p.op(18,a=tmp,imm=2)
    p.mark("bad")
    if full:p.set(z,0)
    p.halt(z)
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


def operation_plan():
    # Region 0 = borrowed operation spelling, initial length/output/state.
    p=Plan()
    n,out,state,i,start,stage,index,byte,action,low,high,tmp,width,z,bad,one=range(16)
    p.set(z,0);p.set(bad,-1);p.set(one,1);p.set(i,0);p.set(start,0);p.set(stage,11);p.set(index,0)
    p.mark("character");p.set(byte,256);p.eq(i,n,"classify");p.read(byte,i,0)
    p.mark("classify");p.op(9,action,byte,index,stage,58)
    p.eq(action,one,"first");p.set(tmp,2);p.eq(action,tmp,"extra")
    p.ne(action,stage,"bad");p.set(tmp,13);p.lt(tmp,stage,"bad")
    p.set(low,0);p.set(high,0);p.eq(index,z,"apply");p.set(width,8)
    p.lt(index,width,"short");p.jmp("prefix")
    p.mark("short");p.mov(width,index)
    p.mark("prefix");p.prefix(low,start,width,0);p.eq(width,index,"apply")
    p.add(tmp,start,width);p.sub(width,index,width);p.prefix(high,tmp,width,0)
    p.mark("apply");p.op(9,tmp,stage,high,out,55);p.op(9,state,tmp,state,low,56)
    p.eq(state,bad,"bad");p.inc(stage,stage);p.set(index,0);p.inc(start,i)
    p.eq(i,n,"done");p.inc(i,i);p.jmp("character")
    p.mark("first");p.set(tmp,8);p.lt(index,tmp,"consume");p.jmp("bad")
    p.mark("extra");p.set(tmp,8);p.lt(index,tmp,"bad");p.set(tmp,10);p.lt(index,tmp,"consume");p.jmp("bad")
    p.mark("consume");p.eq(i,n,"bad");p.inc(index,index);p.inc(i,i);p.jmp("character")
    p.mark("done");p.halt(state)
    p.mark("bad");p.halt(bad)
    return p


# Shared protocol: requests 1 lookup, 2 callee/target, 3 bind, 4 payload,
# 5 operation; 6 accepted, 7 advance (cursor written by AILIG), 0 rejected.
# Context ABI words are indexed explicitly, not native pointers.
BODY_I,BODY_STATE,BODY_CURRENT,BODY_OUTPUT,BODY_PREV,BODY_LOCAL,BODY_PAYLOAD,BODY_ENEXT,BODY_EEND,BODY_ANEXT,BODY_AEND,BODY_PHASE,BODY_REQ,BODY_VALUE,BODY_REPLY,BODY_DIGIT,BODY_REF=range(17)


def body_plan():
    # Inputs event,length,total,edge. Byte grants current/previous;
    # expected params, function signatures, function params (u64);
    # writable continuation (region5). No callback can access tables.
    p=Plan()
    ev,n,total,edge,i,state,current,out,ref,word,j,phase,tmp,aux,z,bad=range(16)
    def get(reg,k): p.set(tmp,k);p.read(reg,tmp,5)
    def put(k,reg):
        r=aux if reg==tmp else tmp
        p.set(r,k);p.write(r,reg,5)
    def constant(k,v): p.set(aux,v);put(k,aux)
    def transition(event,reference,value):
        p.op(9,tmp,event,reference,out,55);p.op(9,state,tmp,state,value,56)
        p.eq(state,bad,"bad")
    def emit(code,continuation,ordinal=None,val=None):
        put(BODY_STATE,state);put(BODY_CURRENT,current)
        if ordinal is not None: put(BODY_REQ,ordinal)
        if val is not None: put(BODY_VALUE,val)
        constant(BODY_PHASE,continuation);p.set(tmp,code);p.halt(tmp)
    def next_type(dest,first,end,region,label):
        # The signature range is already checked at registration. Reads
        # remain bounded by the actual 14-word parameter record grant.
        get(aux,first);get(tmp,end);p.set(dest,-1)
        p.lt(aux,tmp,label+"_read");p.jmp(label+"_end")
        p.mark(label+"_read");p.rule(tmp,aux,z,37);p.shr(tmp,tmp,3);p.read(dest,tmp,region)
        p.inc(aux,aux);put(first,aux);p.mark(label+"_end")
    p.set(z,0);p.set(bad,-1)
    get(i,BODY_I);get(state,BODY_STATE);get(current,BODY_CURRENT);get(out,BODY_OUTPUT);get(phase,BODY_PHASE)
    p.eq(i,total,"finish");p.lt(total,i,"bad")
    for value,label in ((1,"looked"),(2,"callee_reply"),(3,"argument_reply"),(4,"payload_reply"),(5,"local_bound"),(6,"operation_reply"),(7,"parameter_bound")):
        p.set(tmp,value);p.eq(phase,tmp,label)
    p.ne(phase,z,"bad")
    # Dotted detection belongs to the plan. Synthetic separators have
    # length zero and are never read.
    p.set(word,0);p.set(tmp,1);p.ne(ev,tmp,"classify")
    p.set(j,0);p.set(aux,46)
    p.mark("dot");p.eq(j,n,"classify");p.read(tmp,j,0);p.eq(tmp,aux,"dotted")
    p.inc(j,j);p.jmp("dot")
    p.mark("dotted");p.set(word,1)
    p.mark("classify");p.op(9,phase,ev,word,state,59)
    p.set(tmp,12);p.lt(tmp,phase,"bad")
    p.set(tmp,9);p.eq(phase,tmp,"advance")
    p.set(tmp,10);p.lt(phase,tmp,"non_end")
    p.set(ref,-1);p.set(tmp,12);p.ne(phase,tmp,"close")
    next_type(ref,BODY_ANEXT,BODY_AEND,4,"endarg")
    p.mark("close");p.set(j,10);p.mov(word,z);transition(j,ref,word)
    get(j,BODY_LOCAL);p.eq(j,bad,"bad")
    p.set(tmp,10);p.ne(phase,tmp,"bind_local")
    get(j,BODY_PAYLOAD);p.shr(word,state,4);emit(4,4,j,word)
    p.mark("payload_reply");get(tmp,BODY_REPLY);p.set(aux,1);p.ne(tmp,aux,"bad")
    p.mark("bind_local");get(j,BODY_LOCAL);p.eq(j,bad,"bad");p.shr(word,state,4);emit(3,5,j,word)
    p.mark("local_bound");get(tmp,BODY_REPLY);p.set(aux,1);p.ne(tmp,aux,"bad")
    put(BODY_LOCAL,bad);put(BODY_PAYLOAD,bad);p.jmp("advance")
    p.mark("non_end")
    for value,label in ((7,"callee"),(8,"argument"),(6,"operation"),(5,"parameter")):
        p.set(tmp,value);p.eq(phase,tmp,label)
    p.set(tmp,2);p.ne(phase,tmp,"payload_check");put(BODY_LOCAL,i)
    p.mark("payload_check");p.set(tmp,3);p.eq(phase,tmp,"remember_payload");p.set(tmp,4);p.ne(phase,tmp,"reference")
    p.mark("remember_payload");put(BODY_PAYLOAD,i)
    p.mark("reference")
    for value in (1,2,4):
        p.set(tmp,value);p.eq(phase,tmp,"lookup")
    p.mov(ref,current);p.jmp("token")
    p.mark("lookup");emit(1,1,i)
    p.mark("looked");get(ref,BODY_REPLY);p.jmp("token")
    p.mark("callee");emit(2,2,i)
    p.mark("callee_reply");get(j,BODY_REPLY);p.eq(j,bad,"bad")
    p.add(j,j,j);p.read(ref,j,3);p.inc(j,j);p.read(word,j,3)
    p.mask(j,word,0xffffffff);put(BODY_ANEXT,j);p.shr(word,word,32);p.add(word,word,j);put(BODY_AEND,word)
    p.mov(word,z);transition(ev,ref,word);p.jmp("advance")
    p.mark("argument");emit(1,3,i)
    p.mark("argument_reply");get(word,BODY_REPLY)
    next_type(ref,BODY_ANEXT,BODY_AEND,4,"argument")
    transition(ev,ref,word);p.jmp("advance")
    p.mark("operation");emit(5,6,i)
    p.mark("operation_reply");get(state,BODY_REPLY);p.eq(state,bad,"bad");p.jmp("advance")
    p.mark("parameter");get(tmp,BODY_PREV);p.eq(tmp,bad,"remember_prev")
    p.count(ref,1);p.set(j,0)
    p.mark("compare");p.lt(j,ref,"left");p.lt(j,n,"left");p.jmp("remember_prev")
    p.mark("left");p.set(word,0);p.lt(j,ref,"left_byte");p.jmp("right")
    p.mark("left_byte");p.read(word,j,1)
    p.mark("right");p.set(aux,0);p.lt(j,n,"right_byte");p.jmp("pair")
    p.mark("right_byte");p.read(aux,j,0)
    p.mark("pair");p.rule(word,word,aux,49);p.set(aux,9);transition(aux,current,word)
    p.inc(j,j);p.jmp("compare")
    p.mark("remember_prev");put(BODY_PREV,i);p.mov(ref,current)
    p.mark("token");p.set(j,0);p.set(tmp,2);p.eq(ev,tmp,"digit")
    p.set(word,0);p.eq(n,z,"single");p.set(tmp,8);p.lt(tmp,n,"single");p.prefix(word,z,n,0)
    p.mark("single");transition(ev,ref,word);p.jmp("after")
    p.mark("digit");p.eq(j,n,"advance");p.read(word,j,0);p.mov(aux,ev)
    p.eq(j,z,"digit_step");p.set(aux,8)
    p.mark("digit_step");p.inc(j,j);transition(aux,ref,word)
    p.mark("after");p.mask(tmp,state,15);p.set(aux,8);p.ne(tmp,aux,"next_digit")
    get(word,BODY_PREV);p.eq(word,bad,"bad");put(BODY_DIGIT,j);put(BODY_REF,ref)
    p.shr(ref,state,8);emit(3,7,word,ref)
    p.mark("parameter_bound");get(tmp,BODY_REPLY);p.set(aux,1);p.ne(tmp,aux,"bad")
    next_type(current,BODY_ENEXT,BODY_EEND,2,"expected")
    get(j,BODY_DIGIT);get(ref,BODY_REF)
    p.mark("next_digit");p.set(tmp,2);p.ne(ev,tmp,"advance");p.lt(j,n,"digit")
    p.mark("advance");p.inc(i,i);put(BODY_I,i);emit(7,0)
    p.mark("finish");p.ne(phase,z,"bad");p.ne(edge,z,"edge")
    p.set(j,5);p.mov(word,z);transition(j,current,word);p.ne(state,z,"bad");p.jmp("accepted")
    p.mark("edge");p.mask(tmp,state,15);p.set(aux,9);p.ne(tmp,aux,"bad");p.ne(current,bad,"bad")
    p.mark("accepted");p.set(tmp,6);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def flow_plan():
    # Inputs event,length,total. Region0 token bytes, 1 signatures,
    # 2 params, 3 continuation: index,state,expected,next,end,count,
    # two destination ids,phase,request ordinal,reply.
    p=Plan()
    ev,n,total,i,state,expected,ref,word,j,phase,tmp,aux,z,bad,count,unused=range(16)
    def get(reg,k): p.set(tmp,k);p.read(reg,tmp,3)
    def put(k,reg):
        r=aux if reg==tmp else tmp
        p.set(r,k);p.write(r,reg,3)
    def constant(k,v): p.set(aux,v);put(k,aux)
    def step(event,reference,value):
        p.op(9,tmp,event,reference,z,55);p.op(9,state,tmp,state,value,64);p.eq(state,bad,"bad")
    def request(code,cont):
        put(1,state);put(2,expected);put(9,i);constant(8,cont);p.set(tmp,code);p.halt(tmp)
    def next_type(label):
        get(j,3);get(tmp,4);p.set(expected,-1)
        p.lt(j,tmp,label+"_read");p.jmp(label+"_done")
        p.mark(label+"_read");p.rule(tmp,j,z,37);p.shr(tmp,tmp,3);p.read(expected,tmp,2)
        p.inc(j,j);put(3,j);p.mark(label+"_done")
    p.set(z,0);p.set(bad,-1);get(i,0);get(state,1);get(expected,2);get(phase,8)
    p.eq(i,total,"finish");p.lt(total,i,"bad")
    for value,label in ((1,"symbol_reply"),(2,"target_reply"),(3,"argument_reply")):
        p.set(tmp,value);p.eq(phase,tmp,label)
    p.ne(phase,z,"bad");p.op(9,phase,ev,state,z,63);p.set(tmp,3);p.lt(tmp,phase,"bad")
    p.set(tmp,1);p.eq(phase,tmp,"symbol");p.set(tmp,2);p.eq(phase,tmp,"target")
    p.set(tmp,3);p.eq(phase,tmp,"argument");p.mov(ref,expected);p.jmp("word")
    p.mark("symbol");request(1,1)
    p.mark("symbol_reply");get(ref,10);p.jmp("word")
    p.mark("target");request(2,2)
    p.mark("target_reply");get(j,10);p.eq(j,bad,"bad");get(count,5)
    p.set(tmp,2);p.lt(count,tmp,"slot");p.jmp("bad")
    p.mark("slot");p.inc(tmp,count,6);p.write(tmp,j,3);p.inc(count,count);put(5,count)
    p.add(j,j,j);p.read(ref,j,1);p.inc(j,j);p.read(word,j,1)
    p.mask(j,word,0xffffffff);put(3,j);p.shr(word,word,32);p.add(word,word,j);put(4,word)
    next_type("target");p.jmp("word")
    p.mark("argument");request(1,3)
    p.mark("argument_reply");get(word,10);p.mov(ref,expected);next_type("argument");p.jmp("step")
    p.mark("word");p.set(word,0);p.eq(n,z,"step");p.set(tmp,8);p.lt(tmp,n,"step");p.prefix(word,z,n,0)
    p.mark("step");step(ev,ref,word);p.inc(i,i);put(0,i);put(1,state);put(2,expected);constant(8,0);p.set(tmp,7);p.halt(tmp)
    p.mark("finish");p.ne(phase,z,"bad");get(count,5);p.eq(count,z,"bad")
    p.set(j,5);step(j,bad,z);p.ne(state,z,"bad");p.set(tmp,6);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def emission_preflight():
    # Raw validated token records, exact source, and supplied module name.
    # Return 1+the mask of supported scalar types, or zero. No C text or
    # per-row type scan is needed on the native emission route.
    p=Plan()
    count,i,line,prevline,ev,pos,n,j,byte,word,meta,tag,mask,tmp,z,one=range(16)
    p.set(z,0);p.set(one,1);p.set(mask,0);p.set(j,0);p.count(n,2)
    p.mark("module");p.eq(j,n,"init");p.read(byte,j,2);p.op(9,tmp,byte,one,z,69)
    p.ne(tmp,one,"bad");p.inc(j,j);p.jmp("module")
    p.mark("init");p.set(tmp,5);p.lt(count,tmp,"bad")
    for _ in range(4): p.add(count,count,count)
    p.set(i,80);p.set(prevline,0);p.set(tag,0)
    p.mark("token");p.eq(i,count,"done");p.op(19,line,i,imm=0)
    p.eq(line,prevline,"meta");p.set(tag,0);p.mov(prevline,line)
    p.mark("meta");p.inc(tmp,i,4);p.op(19,ev,tmp,imm=0)
    p.inc(tmp,i,8);p.op(19,pos,tmp,imm=0);p.inc(tmp,i,12);p.op(19,n,tmp,imm=0)
    p.set(j,0)
    p.mark("text");p.eq(j,n,"packed");p.add(tmp,pos,j);p.read(byte,tmp,1)
    p.op(9,tmp,byte,ev,z,69);p.ne(tmp,one,"bad");p.inc(j,j);p.jmp("text")
    p.mark("packed");p.set(word,0);p.set(tmp,8);p.lt(tmp,n,"classify")
    p.eq(n,z,"bad");p.prefix(word,pos,n,1)
    p.mark("classify");p.rule(meta,n,ev,24)
    p.set(tmp,4);p.eq(tag,tmp,"scalar");p.set(tmp,5);p.ne(tag,tmp,"header")
    p.mark("scalar");p.op(9,tag,word,meta,z,70);p.eq(tag,z,"bad")
    p.set(tmp,3);p.lt(tmp,tag,"bad")
    p.set(byte,1);p.eq(tag,one,"add");p.set(byte,2);p.set(tmp,2);p.eq(tag,tmp,"add");p.set(byte,4)
    p.mark("add");p.rule(tmp,mask,byte,31);p.ne(tmp,z,"header");p.add(mask,mask,byte)
    p.mark("header");p.op(9,tag,word,meta,z,71);p.inc(i,i,16);p.jmp("token")
    p.mark("done");p.inc(mask,mask);p.halt(mask)
    p.mark("bad");p.halt(z)
    return p


def name_order():
    # Region0 previous name, region1 current name. Exact unsigned lexical
    # order including prefix relations; no reads beyond supplied bytes.
    p=Plan()
    left,right,i,a,b,answer,z,one=range(8)
    p.set(z,0);p.set(one,1);p.set(i,0);p.count(left,0);p.count(right,1)
    p.mark("compare");p.lt(i,left,"read_left");p.lt(i,right,"read_left");p.halt(z)
    p.mark("read_left");p.set(a,0);p.lt(i,left,"left_byte");p.jmp("read_right")
    p.mark("left_byte");p.read(a,i,0)
    p.mark("read_right");p.set(b,0);p.lt(i,right,"right_byte");p.jmp("rule")
    p.mark("right_byte");p.read(b,i,1)
    p.mark("rule");p.op(9,answer,a,b,z,68);p.eq(answer,z,"next");p.eq(answer,one,"yes");p.halt(z)
    p.mark("next");p.inc(i,i);p.jmp("compare")
    p.mark("yes");p.halt(one)
    return p


def topology_plan():
    # CSR input, zeroed degree grant, queue doubles as complete order.
    # mode=0 requires unique root 0 (reachable CFG), mode=1 all roots.
    p=Plan()
    n,m,mode,i,j,end,target,degree,head,tail,cur,tmp,z,one,start,spare=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(j,0)
    p.eq(n,z,"bad");p.lt(one,mode,"bad")
    p.read(tmp,z,0);p.ne(tmp,z,"bad")
    p.mark("row");p.eq(i,n,"last");p.inc(tmp,i);p.read(end,tmp,0)
    p.lt(end,j,"bad");p.lt(m,end,"bad")
    p.mark("edge");p.eq(j,end,"nextrow");p.read(target,j,1)
    p.lt(target,n,"count");p.jmp("bad")
    p.mark("count");p.read(degree,target,2);p.inc(degree,degree);p.write(target,degree,2)
    p.inc(j,j);p.jmp("edge")
    p.mark("nextrow");p.inc(i,i);p.jmp("row")
    p.mark("last");p.ne(j,m,"bad");p.set(i,0);p.set(head,0);p.set(tail,0)
    p.mark("roots");p.eq(i,n,"process");p.read(degree,i,2)
    p.ne(degree,z,"nextroot");p.eq(mode,one,"enqueue_root");p.ne(i,z,"bad")
    p.mark("enqueue_root");p.write(tail,i,3);p.inc(tail,tail)
    p.mark("nextroot");p.inc(i,i);p.jmp("roots")
    p.mark("process");p.eq(head,tail,"finish");p.read(cur,head,3);p.inc(head,head)
    p.read(j,cur,0);p.inc(tmp,cur);p.read(end,tmp,0)
    p.mark("visit");p.eq(j,end,"process");p.read(target,j,1);p.read(degree,target,2)
    p.eq(degree,z,"bad");p.inc(degree,degree,-1);p.write(target,degree,2)
    p.ne(degree,z,"nextedge");p.eq(tail,n,"bad");p.write(tail,target,3);p.inc(tail,tail)
    p.mark("nextedge");p.inc(j,j);p.jmp("visit")
    p.mark("finish");p.ne(tail,n,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def loan_plan():
    # One row = (metadata, left slot, right slot); state slots contain
    # local/entry-origin/owner bytes. The free-result grant is write-only
    # by convention. Returns live+1, zero on any violation.
    p=Plan()
    n,arity,live,i,off,meta,a,b,left,right,dst,res,tmp,z,one,spare=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(off,0)
    p.mark("next");p.eq(i,n,"done")
    p.read(meta,off,0);p.inc(off,off);p.read(a,off,0);p.inc(off,off);p.read(b,off,0);p.inc(off,off)
    p.add(dst,i,arity);p.lt(a,dst,"left");p.jmp("bad")
    p.mark("left");p.lt(b,dst,"right");p.jmp("bad")
    p.mark("right");p.read(left,a,1);p.read(right,b,1)
    p.rule(meta,meta,live,75);p.op(9,res,meta,left,right,74)
    p.eq(res,z,"bad");p.sub(res,res,one);p.mask(tmp,res,0xffffff);p.write(dst,tmp,1)
    p.shr(live,res,24);p.mask(live,live,255)
    p.shr(tmp,res,32);p.write(i,tmp,2)
    p.inc(i,i);p.jmp("next")
    p.mark("done");p.inc(live,live);p.halt(live)
    p.mark("bad");p.halt(z)
    return p


def loan_entry_plan(direct=False):
    # state region: three incoming, three owners, live, initialized
    # tags and output slot grants are exact to the admitted block.
    p=Plan()
    j,arity,i,base,bit,live,tag,roots,owner,slot,tmp,z,one,ref,spare,spare2=range(16)
    p.set(z,0);p.set(one,1);p.set(ref,2);p.set(i,0);p.set(bit,1)
    p.add(base,j,j);p.add(base,base,base);p.add(base,base,base)
    p.inc(tmp,base,7);p.ne(j,z,"existing");p.write(tmp,one,0);p.jmp("live")
    p.mark("existing");p.read(slot,tmp,0);p.ne(slot,one,"bad")
    p.mark("live");p.inc(tmp,base,6);p.read(live,tmp,0)
    p.mark("port");p.eq(i,arity,"done")
    if direct:
        # r14 receives the validated byte base of this block.
        p.add(spare2,i,i);p.add(spare2,spare2,spare2)
        p.add(spare2,spare2,spare);p.inc(spare2,spare2,117912)
        p.op(19,tag,spare2,imm=1)
    else:p.read(tag,i,1)
    p.ne(tag,ref,"next")
    p.add(tmp,base,i);p.ne(j,z,"incoming");p.write(tmp,bit,0)
    p.mark("incoming");p.read(roots,tmp,0);p.inc(tmp,tmp,3);p.read(owner,tmp,0)
    p.op(9,slot,bit,roots,owner,77);p.rule(tmp,slot,live,78)
    p.eq(tmp,z,"bad");p.write(i,slot,2)
    p.mark("next");p.add(bit,bit,bit);p.inc(i,i);p.jmp("port")
    p.mark("done");p.inc(live,live);p.halt(live)
    p.mark("bad");p.halt(z)
    return p


def loan_edge_plan(direct=False,integrated=False,module=False):
    # Edges: target vertex + three slots (512 means non-reference).
    # State region is a flattened array of 8 u32 cells per vertex.
    # Initial: edges, live byte, cumulative returned origins, ret slot or 512.
    p=Plan()
    n,live,summary,ret,offset,target,port,slot,seen,carried,tmp,init,mask,roots,owner,z=range(16)
    p.set(z,0)
    if direct:
        # Initial r4/r5: current block index and number of blocks.
        # Region 0 is the complete block byte grant. Retain edge base in
        # offset; use the state-table index for both target views.
        p.set(tmp,2);p.lt(tmp,n,"bad");p.lt(offset,target,"extent");p.jmp("bad")
        p.mark("extent");p.set(tmp,117944);p.rule(mask,target,tmp,111)
        if module:
            # The CFG pass has already validated every local target.
            p.set(tmp,17);p.read(offset,tmp,5)
        else:
            p.count(init,0);p.ne(init,mask,"bad")
            p.set(tmp,8);p.rule(mask,target,tmp,111);p.count(init,2);p.ne(init,mask,"bad")
            p.set(tmp,117944);p.rule(offset,offset,tmp,111)
        p.inc(tmp,offset,117928)
        p.op(19,mask,tmp,imm=0);p.ne(mask,n,"bad");p.inc(offset,offset,117264)
    else:p.set(offset,0)
    p.eq(n,z,"terminal")
    p.mark("edge")
    if direct:
        p.inc(tmp,offset,308);p.op(19,target,tmp,imm=0)
    else:p.read(target,offset,0);p.inc(offset,offset)
    p.add(target,target,target);p.add(target,target,target);p.add(target,target,target)
    p.inc(tmp,target,7);p.read(init,tmp,2);p.eq(init,z,"ports")
    p.inc(tmp,target,6);p.read(mask,tmp,2);p.ne(mask,live,"bad")
    p.mark("ports");p.set(port,0);p.set(seen,0);p.set(carried,0)
    p.mark("port");p.set(tmp,3);p.eq(port,tmp,"commit")
    if direct:
        p.inc(tmp,offset,304);p.op(19,slot,tmp,imm=0);p.set(tmp,3);p.lt(tmp,slot,"bad")
        p.lt(port,slot,"typed_port");p.jmp("next")
        p.mark("typed_port");p.set(tmp,14743);p.rule(tmp,target,tmp,111)
        if module:p.set(slot,274);p.read(slot,slot,5);p.add(tmp,tmp,slot)
        p.inc(tmp,tmp,117912);p.add(slot,port,port);p.add(slot,slot,slot);p.add(tmp,tmp,slot)
        p.op(19,roots,tmp,imm=0);p.set(tmp,2);p.ne(roots,tmp,"next")
        p.inc(tmp,offset,312);p.add(tmp,tmp,slot);p.op(19,slot,tmp,imm=0)
    else:
        p.read(slot,offset,0);p.inc(offset,offset);p.set(tmp,512);p.eq(slot,tmp,"next")
    if integrated:
        p.set(tmp,16);p.read(tmp,tmp,5);p.lt(slot,tmp,"slot_valid");p.jmp("bad")
        p.mark("slot_valid")
    p.read(slot,slot,1);p.op(9,seen,slot,live,seen,80);p.eq(seen,z,"bad")
    p.shr(roots,slot,8);p.mask(roots,roots,255);p.shr(owner,slot,16);p.mask(owner,owner,255)
    p.add(tmp,target,port);p.inc(tmp,tmp,3);p.eq(init,z,"save")
    p.read(mask,tmp,2);p.ne(mask,owner,"bad")
    p.mark("save");p.write(tmp,owner,2);p.rule(carried,carried,owner,81)
    p.add(tmp,target,port);p.read(mask,tmp,2);p.rule(mask,mask,roots,81);p.write(tmp,mask,2)
    p.mark("next");p.inc(port,port);p.jmp("port")
    p.mark("commit");p.ne(carried,live,"bad");p.inc(tmp,target,6);p.write(tmp,live,2)
    p.inc(tmp,tmp);p.set(mask,1);p.write(tmp,mask,2)
    if direct:p.inc(offset,offset,324)
    p.inc(n,n,-1);p.ne(n,z,"edge");p.jmp("done")
    p.mark("terminal");p.ne(live,z,"bad");p.set(tmp,512);p.eq(ret,tmp,"done")
    if integrated:
        p.set(tmp,16);p.read(tmp,tmp,5);p.lt(ret,tmp,"ret_valid");p.jmp("bad")
        p.mark("ret_valid")
    p.read(slot,ret,1);p.shr(roots,slot,8);p.mask(roots,roots,255)
    p.eq(roots,z,"bad");p.set(tmp,3);p.lt(tmp,roots,"bad");p.rule(summary,summary,roots,81)
    p.mark("done");p.inc(summary,summary);p.halt(summary)
    p.mark("bad");p.halt(z)
    return p


def asm_operation_plan(rows=False,extended=False):
    # One metadata word per validated op. Rule 84 returns requested
    # emitter actions, not machine code. Expand heap-cell check requests
    # in the plan rather than in the effect adapter. Return count+1.
    p=Plan()
    n,heap,alloc,i,off,meta,program,code,out,k,packed,tmp,z,one,marker,spare=range(16)
    p.set(z,0);p.set(one,1);p.set(marker,17);p.set(i,0);p.set(out,0)
    p.mark("operation");p.eq(i,n,"done")
    if rows:
        p.set(tmp,440);p.rule(off,i,tmp,111);p.inc(off,off,392);p.set(tmp,4);p.prefix(meta,off,tmp,0)
        p.inc(off,off,28);p.prefix(spare,off,tmp,0);p.set(tmp,256);p.rule(spare,spare,tmp,111);p.add(meta,meta,spare)
    else:p.read(meta,i,0)
    if extended:
        p.mask(tmp,meta,255)
        for binary_kind in range(24,29):
            p.set(spare,binary_kind);p.eq(tmp,spare,"binary"+str(binary_kind))
        p.rule(program,meta,heap,84);p.jmp("request")
        for binary_kind in range(24,29):
            p.mark("binary"+str(binary_kind));p.set(program,4|((27+binary_kind-24)<<8)|(9<<16));p.jmp("request")
    else:p.rule(program,meta,heap,84)
    p.mark("request");p.eq(program,z,"next");p.mask(code,program,255);p.shr(program,program,8)
    p.set(tmp,255);p.eq(code,tmp,"bad");p.eq(code,marker,"checks")
    p.op(9,packed,i,code,z,85);p.write(out,packed,1);p.inc(out,out);p.jmp("request")
    p.mark("checks");p.set(k,0);p.set(code,18)
    p.mark("cell");p.eq(k,alloc,"request");p.op(9,packed,i,code,k,85)
    p.write(out,packed,1);p.inc(out,out);p.inc(k,k);p.jmp("cell")
    p.mark("next");p.inc(i,i);p.jmp("operation")
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def asm_term_plan(rows=False):
    # Each edge record: target index, target base, arity, three slots.
    # Emit triples {request, byte-offset-or-target, destination-offset}.
    p=Plan()
    n,base,predicate,ret,off,out,edge,target,dest,arity,i,slot,tmp,z,code,extra=range(16)
    def emit(c,a,b):
        p.set(code,c);p.write(out,code,1);p.inc(out,out)
        p.write(out,a,1);p.inc(out,out);p.write(out,b,1);p.inc(out,out)
    def octets(reg):
        p.add(reg,reg,reg);p.add(reg,reg,reg);p.add(reg,reg,reg)
    p.set(z,0);p.set(out,0);p.set(off,0);p.set(edge,0)
    p.eq(n,z,"return");p.set(tmp,2);p.ne(n,tmp,"edge")
    p.add(tmp,base,predicate);octets(tmp);emit(1,tmp,z)
    p.mark("edge");p.eq(edge,n,"done")
    if rows:
        p.inc(tmp,off,308);p.set(extra,4);p.prefix(target,tmp,extra,0)
        p.set(tmp,117944);p.rule(tmp,target,tmp,111);p.inc(tmp,tmp,117936);p.prefix(dest,tmp,extra,2)
        p.inc(tmp,off,304);p.prefix(arity,tmp,extra,0);p.set(tmp,3);p.lt(tmp,arity,"bad")
        p.inc(off,off,312)
    else:
        p.read(target,off,0);p.inc(off,off)
        p.read(dest,off,0);p.inc(off,off);p.read(arity,off,0);p.inc(off,off)
    p.set(i,0)
    p.mark("port");p.eq(i,arity,"jump")
    if rows:
        p.set(tmp,4);p.prefix(slot,off,tmp,0);p.inc(off,off,4)
    else:p.read(slot,off,0);p.inc(off,off)
    p.add(tmp,base,slot);octets(tmp);p.add(extra,dest,i);octets(extra);emit(2,tmp,extra)
    p.inc(i,i);p.jmp("port")
    p.mark("jump");emit(3,target,z);p.set(tmp,3);p.sub(tmp,tmp,arity)
    if rows:p.add(tmp,tmp,tmp);p.add(tmp,tmp,tmp)
    p.add(off,off,tmp)
    p.inc(edge,edge);p.eq(edge,n,"done");emit(4,z,z);p.jmp("edge")
    p.mark("return");p.add(tmp,base,ret);octets(tmp);emit(5,tmp,z)
    p.mark("done");p.inc(out,out);p.halt(out)
    if rows:p.mark("bad");p.halt(z)
    return p


def memory_asm_plan(rows=False,args=False,extended=False):
    # Input count, profile, borrowed flag, width, third, length.
    # Region 0 op kinds; region 1 packed requests. Include prologue,
    # literal expansion and return in the same bounded schedule.
    p=Plan()
    n,profile,borrow,width,third,length,i,out,program,code,k,tmp,z,one,packed,unused=range(16)
    def emit(c,extra=z):
        p.set(code,c);p.op(9,packed,i,code,extra,85);p.write(out,packed,1);p.inc(out,out)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(out,0)
    p.ne(profile,z,"frame");emit(30);p.jmp("operation")
    p.mark("frame");emit(31);p.ne(profile,one,"byte")
    p.eq(borrow,z,"align");p.set(tmp,8);p.ne(width,tmp,"smallbound");emit(32);p.jmp("align")
    p.mark("smallbound");emit(33)
    p.mark("align");p.set(tmp,8);p.eq(width,tmp,"arguments");emit(34)
    p.mark("arguments");emit(35);p.eq(third,z,"operation");emit(36);p.jmp("operation")
    p.mark("byte");p.set(tmp,3);p.ne(profile,tmp,"array");emit(37)
    p.eq(third,z,"operation");emit(38);p.jmp("operation")
    p.mark("array");emit(39);emit(35)
    p.mark("operation");p.eq(i,n,"return")
    if args:
        # unused holds the frame base; width & borrow are dead after the
        # prologue and now hold kind and a lazily validated per-op grant.
        p.set(tmp,440);p.rule(packed,i,tmp,111);p.inc(packed,packed,392);p.set(tmp,4);p.prefix(width,packed,tmp,0)
        p.set(borrow,0)
        if extended:
            for binary_kind in range(24,29):
                p.set(tmp,binary_kind);p.eq(width,tmp,"binary"+str(binary_kind))
            p.rule(program,width,profile,88);p.jmp("request")
            for binary_kind in range(24,29):
                p.mark("binary"+str(binary_kind));p.eq(profile,z,"bad")
                p.set(program,13|((42+binary_kind-24)<<8)|(28<<16));p.jmp("request")
        else:p.rule(program,width,profile,88)
    else:
        if rows:
            p.set(tmp,440);p.rule(unused,i,tmp,111);p.inc(unused,unused,392);p.set(tmp,4);p.prefix(tmp,unused,tmp,0)
        else:p.read(tmp,i,0)
        p.rule(program,tmp,profile,88)
    p.mark("request");p.eq(program,z,"next");p.mask(code,program,255);p.shr(program,program,8)
    p.set(tmp,255);p.eq(code,tmp,"bad")
    if args:
        p.set(k,0);p.set(tmp,11);p.lt(code,tmp,"grant")
        for c in (11,28):
            p.set(tmp,c);p.eq(code,tmp,"dst")
        for c in (12,13):
            p.set(tmp,c);p.eq(code,tmp,"first")
        for c in (14,15,25,26,27)+((42,43,44,45,46) if extended else ()):
            p.set(tmp,c);p.eq(code,tmp,"second")
        p.set(tmp,20);p.eq(code,tmp,"move");p.jmp("request_emit")
        p.mark("grant");p.ne(borrow,z,"grant_ready")
        p.set(tmp,440);p.rule(packed,i,tmp,111);p.inc(packed,packed,396);p.set(tmp,4)
        p.prefix(k,packed,tmp,0);p.inc(packed,packed,4);p.prefix(one,packed,tmp,0)
        p.set(tmp,65536);p.rule(one,one,tmp,111);p.add(one,one,i);p.add(one,one,third)
        p.op(9,borrow,width,k,one,305);p.rule(tmp,borrow,unused,306);p.eq(tmp,z,"bad")
        p.mark("grant_ready");p.set(k,0);p.set(tmp,1);p.eq(code,tmp,"pointer")
        p.set(tmp,2);p.eq(code,tmp,"scalar");p.set(tmp,6);p.eq(code,tmp,"grant_dst")
        p.set(tmp,9);p.eq(code,tmp,"literal");p.jmp("request_emit")
        p.mark("pointer");p.mask(k,borrow,65535);p.jmp("request_emit")
        p.mark("scalar");p.shr(k,borrow,16);p.mask(k,k,65535);p.jmp("request_emit")
        p.mark("grant_dst");p.shr(k,borrow,32);p.jmp("request_emit")
        p.mark("dst");p.add(k,i,third);p.inc(k,k,2);p.jmp("octets")
        p.mark("first");p.set(tmp,440);p.rule(packed,i,tmp,111);p.inc(packed,packed,396);p.jmp("read_slot")
        p.mark("second");p.set(tmp,440);p.rule(packed,i,tmp,111);p.inc(packed,packed,400)
        p.mark("read_slot");p.set(tmp,4);p.prefix(k,packed,tmp,0)
        p.mark("octets");p.set(tmp,8);p.rule(k,k,tmp,111);p.jmp("request_emit")
        p.mark("move");p.set(tmp,440);p.rule(packed,i,tmp,111);p.inc(packed,packed,396);p.set(tmp,4)
        p.prefix(k,packed,tmp,0);p.inc(packed,packed,4);p.prefix(one,packed,tmp,0)
        p.set(tmp,65536);p.rule(one,one,tmp,111);p.add(one,one,i)
        p.op(9,packed,width,k,one,307);p.shr(k,packed,32);p.set(tmp,65536);p.rule(k,k,tmp,111)
        p.mask(tmp,packed,65535);p.add(k,k,tmp)
        p.mark("request_emit");p.op(9,packed,i,code,k,85)
    else:
        p.set(tmp,9);p.eq(code,tmp,"literal")
        p.op(9,packed,i,code,z,85)
    p.write(out,packed,1);p.inc(out,out);p.jmp("request")
    p.mark("literal");p.set(k,0)
    p.mark("item");p.eq(k,length,"request");p.op(9,packed,i,code,k,85);p.write(out,packed,1)
    p.inc(out,out);p.inc(k,k);p.jmp("item")
    p.mark("next");p.inc(i,i);p.jmp("operation")
    p.mark("return");p.ne(profile,z,"returnmemory");emit(40);p.jmp("done")
    p.mark("returnmemory");emit(41)
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def record_asm_plan():
    # Input input/output field counts, sizes and alignments. Regions:
    # 0 input pairs offset/width, 1 output triples src/dst/width,
    # 2 zeroed byte occupancy (u32), 3 output triples (code,a,b).
    p=Plan()
    ni,no,si,so,ai,ao,i,off,out,a,b,w,z,one,code,tmp=range(16)
    def emit(c,x=z,y=z):
        p.set(code,c);p.write(out,code,3);p.inc(out,out)
        p.write(out,x,3);p.inc(out,out);p.write(out,y,3);p.inc(out,out)
    p.set(z,0);p.set(one,1);p.set(out,0);p.set(off,0);p.set(i,0)
    emit(1);emit(2,z,ai);emit(2,one,ao);emit(3,si,so)
    p.mark("field");p.eq(i,ni,"padding_start");p.read(a,off,0);p.inc(off,off)
    p.read(w,off,0);p.inc(off,off);p.add(b,a,w);p.lt(si,b,"bad")
    p.mark("occupy");p.eq(a,b,"next");p.write(a,one,2);p.inc(a,a);p.jmp("occupy")
    p.mark("next");p.inc(i,i);p.jmp("field")
    p.mark("padding_start");p.set(i,0)
    p.mark("padding");p.eq(i,si,"zero_start");p.read(tmp,i,2);p.ne(tmp,z,"padding_next");emit(4,i)
    p.mark("padding_next");p.inc(i,i);p.jmp("padding")
    p.mark("zero_start");p.set(i,0)
    p.mark("zero");p.eq(i,so,"copy_start");emit(5,i);p.inc(i,i);p.jmp("zero")
    p.mark("copy_start");p.set(i,0);p.set(off,0)
    p.mark("copy");p.eq(i,no,"done");p.read(a,off,1);p.inc(off,off);p.read(b,off,1);p.inc(off,off)
    p.read(w,off,1);p.inc(off,off);p.set(tmp,1);p.eq(w,tmp,"byte")
    p.set(tmp,2);p.eq(w,tmp,"word");p.set(tmp,4);p.eq(w,tmp,"dword")
    p.set(tmp,8);p.ne(w,tmp,"bad");emit(9,a,b);p.jmp("copy_next")
    p.mark("byte");emit(6,a,b);p.jmp("copy_next")
    p.mark("word");emit(7,a,b);p.jmp("copy_next")
    p.mark("dword");emit(8,a,b)
    p.mark("copy_next");p.inc(i,i);p.jmp("copy")
    p.mark("done");emit(10);p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def cir_encode_plan():
    # count, source flag, literal count. Metadata: normalized descriptors
    # from rules 519/91 plus argc high byte. Output: packed requests.
    p=Plan()
    n,source,length,i,out,meta,route,flags,code,k,tmp,z,one,two,packed,spare=range(16)
    def emit(c,extra=z):
        p.set(code,c);p.op(9,packed,i,code,extra,85);p.write(out,packed,1);p.inc(out,out)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(i,0);p.set(out,0)
    p.mark("operation");p.eq(i,n,"done");p.read(meta,i,0);p.shr(route,meta,48);p.mask(route,route,255)
    p.shr(flags,meta,40);p.mask(flags,flags,255);p.lt(two,route,"bad")
    p.eq(source,z,"comma");p.ne(route,one,"header");emit(2);p.jmp("shape")
    p.mark("header");emit(1);p.jmp("shape")
    p.mark("comma");p.eq(i,z,"shape");emit(3)
    p.mark("shape");p.ne(route,one,"attrs");emit(4);p.ne(source,z,"callargs");emit(6)
    p.mark("callargs");p.shr(tmp,meta,56);p.set(k,3);p.eq(tmp,k,"three");emit(7);p.jmp("callend")
    p.mark("three");emit(8)
    p.mark("callend");p.ne(source,z,"callfinish");emit(17)
    p.mark("callfinish");emit(19);p.jmp("next")
    p.mark("attrs");emit(5);p.ne(source,z,"payload");emit(6)
    p.mark("payload");p.ne(route,two,"generic");emit(9);p.jmp("result")
    p.mark("generic");p.mask(tmp,flags,1);p.eq(tmp,z,"inputs");emit(10);p.set(k,0)
    p.mark("literal");p.eq(k,length,"literalend");emit(11,k);p.inc(k,k);p.jmp("literal")
    p.mark("literalend");emit(12);p.jmp("inputs_end")
    p.mark("inputs");emit(13);p.shr(tmp,meta,32);p.mask(tmp,tmp,255);p.eq(tmp,z,"inputs_end");emit(14)
    p.mark("inputs_end");emit(15)
    p.mark("result");p.ne(source,z,"finish");emit(16)
    p.mark("finish");emit(18)
    p.mark("next");p.inc(i,i);p.jmp("operation")
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def cir_block_plan(path=False):
    # source, first-block flag, arity, edge count, true arity, false arity.
    # Packed requests: index = parameter/edge argument; extra = edge.
    p=Plan()
    source,first,arity,edges,yes,no,i,out,code,z,one,two,edge,limit,packed,tmp=range(16)
    def emit(c,extra=z):
        p.set(code,c);p.op(9,packed,i,code,extra,85);p.write(out,packed,1);p.inc(out,out)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(out,0);p.set(i,0)
    if path:
        # In path mode first is a zero-based block index. The plan reads
        # immutable block rows directly and emits a cursor before each row.
        p.set(first,0);p.count(limit,0);p.eq(limit,z,"bad")
        p.set(tmp,117944*255);p.lt(tmp,limit,"bad")
        p.mark("block");p.set(tmp,117944);p.rule(edge,first,tmp,111)
        p.inc(tmp,edge,117944);p.count(limit,0);p.lt(limit,tmp,"bad")
        for offset,register in ((117924,arity),(117928,edges),(117568,yes),(117892,no)):
            p.inc(tmp,edge,offset);p.op(19,register,tmp,imm=0)
        p.set(tmp,3);p.lt(arity,two,"bad");p.lt(tmp,arity,"bad")
        p.lt(two,edges,"bad");p.eq(edges,z,"valid")
        p.lt(tmp,yes,"bad");p.eq(edges,one,"valid");p.lt(tmp,no,"bad")
        p.mark("valid");p.mov(i,first);emit(20);p.set(i,0)
        p.ne(first,z,"begin");p.eq(source,z,"begin");p.eq(arity,two,"short")
        emit(22);p.jmp("begin");p.mark("short");emit(21)
        p.mark("begin")
    p.eq(source,z,"cir");emit(1)
    p.mark("srcparam");p.eq(i,arity,"srcend");p.eq(i,z,"srcvalue");emit(19)
    p.mark("srcvalue");emit(2);p.inc(i,i);p.jmp("srcparam")
    p.mark("srcend");emit(3);p.jmp("ops")
    p.mark("cir")
    if path:p.ne(first,z,"later")
    else:p.eq(first,z,"later")
    emit(4);p.jmp("ops")
    p.mark("later");emit(5)
    p.mark("ops");emit(6);p.ne(source,z,"term");emit(7);p.set(i,0)
    p.mark("param");p.eq(i,arity,"term");emit(8);p.inc(i,i);p.jmp("param")
    p.mark("term");p.eq(edges,z,"return");p.ne(edges,two,"jump")
    emit(9);emit(10);emit(11);p.set(edge,1);p.mov(limit,no);p.jmp("args")
    p.mark("jump");p.ne(edges,one,"bad");emit(15);p.set(edge,0);p.mov(limit,yes)
    p.mark("args");p.set(i,0)
    p.mark("arg");p.eq(i,limit,"edgeend");p.eq(i,z,"argvalue");emit(19)
    p.mark("argvalue");emit(12,edge);p.inc(i,i);p.jmp("arg")
    p.mark("edgeend");p.eq(edges,one,"jumpend");p.eq(edge,z,"trueend");emit(13,edge)
    p.set(edge,0);p.mov(limit,yes);p.jmp("args")
    p.mark("trueend");emit(14,edge);p.jmp("done")
    p.mark("jumpend");emit(16,edge);p.jmp("done")
    p.mark("return");emit(17)
    p.mark("done")
    if path:
        p.inc(first,first);p.set(tmp,117944);p.rule(edge,first,tmp,111)
        p.count(limit,0);p.ne(edge,limit,"block")
        # Close source or seal the complete CIR body exactly once.
        p.set(i,0);p.eq(source,z,"seal");emit(23);p.jmp("finished")
        p.mark("seal")
        for request in range(24,31):emit(request)
        p.mark("finished")
    p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def record_encode_plan():
    # mode: descriptor CIR=0/source=1, projection source=2/CIR=3.
    # Input widths (0), requests (1), primitive IDs (2), width map (3).
    p=Plan()
    mode,ni,no,i,out,code,z,one,two,three,width,known,count,tmp,packed,spare=range(16)
    def emit(c,extra=z):
        p.set(code,c);p.op(9,packed,i,code,extra,85);p.write(out,packed,1);p.inc(out,out)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(three,3);p.set(i,0);p.set(out,0)
    p.eq(mode,two,"source");p.eq(mode,three,"types");p.lt(one,mode,"bad")
    emit(1)
    p.mark("field");p.eq(i,ni,"fields_end");p.eq(i,z,"field_value");emit(2)
    p.mark("field_value");emit(3);p.inc(i,i);p.jmp("field")
    p.mark("fields_end");emit(4);p.jmp("done")
    p.mark("source");emit(5);emit(6);emit(7);emit(8);emit(9);emit(6);emit(10)
    p.mark("get");p.eq(i,ni,"make");emit(11);p.inc(i,i);p.jmp("get")
    p.mark("make");emit(12);emit(8);emit(13);p.set(i,0)
    p.mark("value");p.eq(i,no,"return");emit(14);p.inc(i,i);p.jmp("value")
    p.mark("return");emit(15);p.jmp("done")
    p.mark("types");p.set(count,3)
    p.mark("type");p.eq(i,ni,"api");p.read(width,i,0);p.read(known,width,3)
    p.ne(known,z,"store");p.set(tmp,7);p.eq(count,tmp,"bad")
    p.mov(known,count);p.write(width,known,3);emit(16,known);p.inc(count,count)
    p.mark("store");p.write(i,known,2);p.inc(i,i);p.jmp("type")
    p.mark("api");emit(17,count);emit(18);p.set(i,0)
    p.mark("extract");p.eq(i,ni,"construct");emit(19);p.inc(i,i);p.jmp("extract")
    p.mark("construct");emit(20);p.set(i,0)
    p.mark("output");p.eq(i,no,"close");emit(21);p.inc(i,i);p.jmp("output")
    p.mark("close");emit(22)
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def source_scan_plan():
    # Byte grants: source and constant format including NUL. Writable
    # region 2 receives (offset,length) pairs for completed assignments.
    # Rules 319/351/375/383 are the existing module scanning policies.
    p=Plan()
    se,fe,si,fi,assigned,out,fc,byte,width,mode,discard,start,n,tmp,z,one=range(16)
    p.count(se,0);p.count(fe,1);p.set(z,0);p.set(one,1)
    p.set(si,0);p.set(fi,0);p.set(assigned,0);p.set(out,0)
    p.mark("format");p.eq(fi,fe,"done");p.read(fc,fi,1);p.eq(fc,z,"done")
    p.set(tmp,32);p.eq(fc,tmp,"space");p.set(tmp,37);p.eq(fc,tmp,"conversion")
    p.read(byte,si,0);p.ne(byte,fc,"done");p.inc(si,si);p.inc(fi,fi);p.jmp("format")
    p.mark("space");p.read(byte,si,0);p.rule(tmp,byte,z,319);p.eq(tmp,z,"space_end")
    p.inc(si,si);p.jmp("space")
    p.mark("space_end");p.inc(fi,fi);p.jmp("format")
    p.mark("conversion");p.inc(fi,fi);p.read(fc,fi,1);p.set(discard,0);p.set(tmp,42)
    p.ne(fc,tmp,"width_start");p.set(discard,1);p.inc(fi,fi)
    p.mark("width_start");p.set(width,0)
    p.mark("width");p.read(fc,fi,1);p.set(tmp,48);p.lt(fc,tmp,"specifier")
    p.set(tmp,57);p.lt(tmp,fc,"specifier");p.rule(width,fc,width,383)
    p.set(tmp,-1);p.eq(width,tmp,"done");p.inc(fi,fi);p.jmp("width")
    p.mark("specifier");p.set(tmp,8);p.prefix(fc,fi,tmp,1)
    p.add(tmp,fi,tmp);p.set(byte,0);p.lt(tmp,fe,"ninth");p.jmp("kind")
    p.mark("ninth");p.read(byte,tmp,1)
    p.mark("kind");p.rule(mode,fc,byte,375);p.eq(mode,z,"done")
    p.mask(tmp,mode,255);p.add(fi,fi,tmp);p.shr(mode,mode,8)
    p.eq(discard,z,"bounded");p.ne(mode,z,"done");p.ne(width,z,"done");p.mov(width,se)
    p.mark("bounded");p.eq(width,z,"done");p.ne(mode,z,"field")
    p.mark("wordspace");p.read(byte,si,0);p.rule(tmp,byte,z,319);p.eq(tmp,z,"field")
    p.inc(si,si);p.jmp("wordspace")
    p.mark("field");p.mov(start,si);p.set(n,0)
    p.mark("span");p.eq(n,width,"span_end");p.read(byte,si,0);p.rule(tmp,byte,mode,351)
    p.eq(tmp,z,"span_end");p.inc(n,n);p.inc(si,si);p.jmp("span")
    p.mark("span_end");p.eq(n,z,"done");p.ne(discard,z,"format")
    p.write(out,start,2);p.inc(out,out);p.write(out,n,2);p.inc(out,out);p.inc(assigned,assigned)
    p.jmp("format")
    p.mark("done");p.inc(assigned,assigned);p.halt(assigned)
    return p


def source_find_plan():
    # Search or count an exact pattern in bounded bytes (no NUL required).
    # Uses the generic prefix reads to compare chunks of up to eight bytes.
    p=Plan()
    countmode,n,m,last,pos,off,remaining,width,a,b,aa,bb,count,z,one,eight=range(16)
    p.count(n,0);p.count(m,1);p.set(z,0);p.set(one,1);p.set(eight,8)
    p.set(count,0);p.set(pos,0);p.eq(m,z,"empty");p.lt(n,m,"miss");p.sub(last,n,m)
    p.mark("candidate");p.set(off,0)
    p.mark("chunk");p.sub(remaining,m,off);p.mov(width,remaining)
    p.lt(eight,remaining,"wide");p.jmp("compare")
    p.mark("wide");p.mov(width,eight)
    p.mark("compare");p.add(a,pos,off);p.prefix(aa,a,width,0);p.prefix(bb,off,width,1)
    p.ne(aa,bb,"next");p.add(off,off,width);p.ne(off,m,"chunk")
    p.ne(countmode,z,"foundcount");p.inc(pos,pos);p.halt(pos)
    p.mark("foundcount");p.inc(count,count)
    p.mark("next");p.eq(pos,last,"miss");p.inc(pos,pos);p.jmp("candidate")
    p.mark("empty");p.ne(countmode,z,"miss");p.halt(one)
    p.mark("miss");p.eq(countmode,z,"absent");p.inc(count,count);p.halt(count)
    p.mark("absent");p.halt(z)
    return p


def source_number_plan():
    # count=0: one decimal number, return consumed bytes+1.
    # count>0: exact bracketed list of count u64 values. The declaration
    # rules 47/49 are reused via effect bindings 97/98.
    p=Plan()
    count,pos,i,start,n,number,byte,tmp,z,one,lo,hi,maxdigits,kind,unused,spare=range(16)
    p.set(z,0);p.set(one,1);p.set(lo,48);p.set(hi,57);p.set(maxdigits,20)
    p.set(pos,0);p.set(i,0);p.eq(count,z,"number")
    p.read(byte,pos,0);p.set(tmp,91);p.ne(byte,tmp,"bad");p.inc(pos,pos)
    p.mark("number");p.set(number,0);p.set(n,0)
    p.mark("digit");p.read(byte,pos,0);p.lt(byte,lo,"number_end");p.lt(hi,byte,"number_end")
    p.eq(n,maxdigits,"bad");p.rule(tmp,byte,number,97);p.eq(tmp,z,"bad")
    p.rule(number,number,byte,98);p.inc(n,n);p.inc(pos,pos);p.jmp("digit")
    p.mark("number_end");p.eq(n,z,"bad");p.write(i,number,1);p.eq(count,z,"done")
    p.inc(i,i);p.eq(i,count,"close");p.set(tmp,44);p.ne(byte,tmp,"bad");p.inc(pos,pos);p.jmp("number")
    p.mark("close");p.set(tmp,93);p.ne(byte,tmp,"bad");p.inc(pos,pos)
    p.mark("done");p.inc(pos,pos);p.halt(pos)
    p.mark("bad");p.halt(z)
    return p


def source_index_plan(byte_rows=False):
    # Exact line count (including terminating LF), normalized byte grant,
    # and an owned u32 tuple array {start,length,kind}. Publish only after
    # the entire byte grant and expected line count have been consumed.
    p=Plan()
    rows,n,pos,start,index,out,byte,length,first,second,width,tmp,z,one,eight,lf=range(16)
    if not byte_rows:p.count(n,0)
    p.set(z,0);p.set(one,1);p.set(eight,8);p.set(lf,10)
    p.times3(tmp,rows,width)
    if byte_rows:p.add(tmp,tmp,tmp);p.add(tmp,tmp,tmp)
    p.op(16,a=tmp,imm=1)
    p.set(pos,0);p.set(start,0);p.set(index,0);p.set(out,0)
    p.mark("byte");p.eq(pos,n,"done");p.read(byte,pos,0)
    p.ne(byte,lf,"next");p.sub(length,pos,start);p.set(first,0);p.set(second,0)
    p.eq(length,z,"classify");p.mov(width,length);p.lt(eight,length,"wide");p.jmp("prefix")
    p.mark("wide");p.mov(width,eight)
    p.mark("prefix");p.prefix(first,start,width,0);p.eq(width,length,"classify")
    p.add(tmp,start,width);p.sub(width,length,width);p.lt(eight,width,"second");p.jmp("tail")
    p.mark("second");p.mov(width,eight)
    p.mark("tail");p.prefix(second,tmp,width,0)
    p.mark("classify");p.op(9,byte,first,length,second,100)
    if byte_rows:
        for reg in (start,length,byte):
            p.op(22,a=out,b=reg,imm=1);p.inc(out,out,4)
        p.write(pos,z,0)
    else:
        p.write(out,start,1);p.inc(out,out);p.write(out,length,1);p.inc(out,out);p.write(out,byte,1);p.inc(out,out)
    p.inc(index,index);p.inc(start,pos)
    p.mark("next");p.inc(pos,pos);p.jmp("byte")
    p.mark("done");p.ne(start,n,"bad");p.ne(index,rows,"bad");p.inc(index,index)
    if byte_rows:p.halt(index)
    else:p.op(18,a=index,imm=1)
    p.mark("bad");p.halt(z)
    return p


def memory_check_plan():
    # Count, arity, parameter tag, array flag|width<<8, length, return slot.
    # Metadata packed: kind/route/first/second in 8/8/16/16 bits.
    # Second slot 65535 means absent, not an unresolved reference.
    # Region 1 is the writable type table; the VM owns live/expiry state.
    p=Plan()
    n,arity,param,array,length,ret,i,meta,kind,route,a,b,x,y,live,alloc=range(16)
    p.set(i,0);p.set(live,0);p.set(alloc,0);p.set(x,0);p.write(x,param,1)
    p.set(x,1);p.write(x,x,1);p.set(y,3);p.ne(arity,y,"operation")
    p.set(x,2);p.set(y,1);p.write(x,y,1)
    p.mark("operation");p.eq(i,n,"return");p.read(meta,i,0)
    p.mask(kind,meta,255);p.shr(route,meta,8);p.mask(route,route,255)
    p.shr(a,meta,16);p.mask(a,a,65535);p.shr(b,meta,32);p.mask(b,b,65535)
    p.set(x,1);p.eq(route,x,"allocate")
    p.add(x,i,arity);p.lt(a,x,"second");p.jmp("bad")
    p.mark("second");p.set(y,65535);p.eq(b,y,"absent")
    p.lt(b,x,"read_second");p.jmp("bad")
    p.mark("read_second");p.read(y,b,1);p.jmp("left")
    p.mark("absent");p.set(y,0)
    p.mark("left");p.read(x,a,1)
    p.set(b,4);p.eq(route,b,"add");p.set(b,2);p.eq(route,b,"index")
    p.set(b,3);p.eq(route,b,"expire");p.set(b,0);p.ne(route,b,"bad")
    p.rule(x,x,y,105);p.set(y,1);p.eq(param,y,"local")
    p.op(9,x,kind,x,y,109);p.jmp("result")
    p.mark("local");p.op(9,x,kind,x,live,109)
    p.mark("result");p.set(y,1);p.lt(x,y,"bad");p.set(y,3);p.lt(y,x,"bad")
    p.add(y,i,arity);p.write(y,x,1);p.set(y,2);p.ne(x,y,"release")
    p.inc(live,live)
    p.mark("release");p.set(y,4);p.ne(kind,y,"next");p.write(a,y,1);p.inc(live,live,-1);p.jmp("next")
    p.mark("allocate");p.set(x,0);p.ne(alloc,x,"bad");p.eq(length,x,"bad")
    p.set(x,512);p.lt(x,length,"bad");p.add(alloc,i,arity);p.set(x,5);p.write(alloc,x,1)
    p.set(live,1);p.jmp("next")
    p.mark("index");p.rule(x,x,y,106);p.set(y,2);p.ne(x,y,"bad")
    p.add(y,i,arity);p.write(y,x,1);p.jmp("next")
    p.mark("expire");p.set(x,0);p.ne(y,x,"bad");p.op(9,x,live,alloc,a,107)
    p.set(y,3);p.ne(x,y,"bad");p.mov(b,alloc);p.add(y,i,arity)
    p.mark("expiry");p.eq(b,y,"expired");p.read(x,b,1);p.rule(x,x,x,108);p.write(b,x,1)
    p.inc(b,b);p.jmp("expiry")
    p.mark("expired");p.set(x,3);p.write(y,x,1);p.set(live,0);p.jmp("next")
    p.mark("add");p.set(b,1);p.ne(x,b,"bad");p.ne(y,b,"bad");p.shr(x,array,8)
    p.set(y,8);p.ne(x,y,"bad");p.ne(param,b,"add_valid")
    p.mask(x,array,1);p.set(y,0);p.eq(x,y,"bad")
    p.mark("add_valid");p.add(y,i,arity);p.write(y,b,1)
    p.mark("next");p.inc(i,i);p.jmp("operation")
    p.mark("return");p.mask(x,array,1);p.set(y,0);p.eq(x,y,"return_slot");p.eq(alloc,y,"bad")
    p.mark("return_slot");p.add(x,n,arity);p.lt(ret,x,"return_type");p.jmp("bad")
    p.mark("return_type");p.read(x,ret,1);p.set(y,0);p.rule(x,x,y,105)
    p.set(kind,5);p.op(9,x,kind,x,live,109);p.set(y,1);p.ne(x,y,"bad");p.halt(y)
    p.mark("bad");p.set(x,0);p.halt(x)
    return p


def byte_check_plan():
    # Count, arity, span|unit<<1, return slot. Same metadata layout.
    p=Plan()
    n,arity,flags,ret,i,meta,kind,a,b,dest,x,y,indexed,writes,z,one=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(indexed,0);p.set(writes,0)
    p.set(x,5);p.write(z,x,1);p.write(one,one,1)
    p.set(x,3);p.ne(arity,x,"operation");p.set(x,2);p.write(x,one,1)
    p.mark("operation");p.eq(i,n,"return");p.read(meta,i,0);p.mask(kind,meta,255)
    p.add(dest,i,arity);p.set(x,13);p.eq(kind,x,"constant")
    p.shr(a,meta,16);p.mask(a,a,65535);p.shr(b,meta,32);p.mask(b,b,65535)
    p.lt(a,dest,"left");p.jmp("bad")
    p.mark("left");p.read(x,a,1);p.set(y,65535);p.eq(b,y,"absent")
    p.lt(b,dest,"right");p.jmp("bad")
    p.mark("right");p.read(y,b,1);p.jmp("policy")
    p.mark("absent");p.set(y,0)
    p.mark("policy");p.rule(x,x,y,105);p.op(9,x,kind,x,flags,104);p.eq(x,z,"bad")
    p.set(y,5);p.eq(kind,y,"indexed");p.set(y,19);p.eq(kind,y,"indexed")
    p.set(y,2);p.ne(kind,y,"store");p.inc(writes,writes);p.jmp("store")
    p.mark("indexed");p.inc(indexed,indexed);p.jmp("store")
    p.mark("constant");p.mov(x,one)
    p.mark("store");p.write(dest,x,1);p.inc(i,i);p.jmp("operation")
    p.mark("return");p.eq(writes,z,"return_slot");p.ne(indexed,one,"bad")
    p.mark("return_slot");p.add(x,n,arity);p.lt(ret,x,"return_type");p.jmp("bad")
    p.mark("return_type");p.read(x,ret,1);p.ne(x,one,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def memory_lookup_plan():
    # Input start,end,arity,query length, operation stride.
    # Byte grants: 64-byte parameter names; operation records with id at 0;
    # exact query bytes. Return first matching logical slot+1 or zero.
    p=Plan()
    i,end,arity,n,stride,base,off,width,at,a,b,region,z,one,eight,tmp=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8);p.set(tmp,64)
    p.eq(n,z,"miss");p.lt(n,tmp,"candidate");p.jmp("miss")
    p.mark("candidate");p.lt(i,end,"select");p.jmp("miss")
    p.mark("select");p.lt(i,arity,"parameter")
    p.sub(base,i,arity);p.rule(base,base,stride,111);p.set(region,1)
    p.add(at,base,n);p.read(tmp,at,1);p.jmp("length")
    p.mark("parameter");p.set(tmp,64);p.rule(base,i,tmp,111);p.set(region,0)
    p.add(at,base,n);p.read(tmp,at,0)
    p.mark("length");p.ne(tmp,z,"next");p.set(off,0)
    p.mark("chunk");p.sub(width,n,off);p.lt(eight,width,"wide");p.jmp("compare")
    p.mark("wide");p.mov(width,eight)
    p.mark("compare");p.add(at,base,off);p.prefix(b,off,width,2);p.eq(region,z,"param_read")
    p.prefix(a,at,width,1);p.jmp("match")
    p.mark("param_read");p.prefix(a,at,width,0)
    p.mark("match");p.ne(a,b,"next");p.add(off,off,width);p.ne(off,n,"chunk")
    p.inc(i,i);p.halt(i)
    p.mark("next");p.inc(i,i);p.jmp("candidate")
    p.mark("miss");p.halt(z)
    return p


def record_layout_plan():
    # Count and initial align/size packed as in module rule 887.
    # Metadata: field width (low byte), resolved source width (high byte).
    # Result region: offsets followed by size and alignment.
    p=Plan()
    n,state,i,meta,layout,offset,align,size,tmp,z,one,limit,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(limit,64)
    p.mark("field");p.eq(i,n,"finish");p.read(meta,i,0);p.rule(layout,meta,state,113)
    p.set(tmp,-1);p.eq(layout,tmp,"bad");p.mask(offset,layout,255);p.write(i,offset,1)
    p.shr(state,layout,8);p.inc(i,i);p.jmp("field")
    p.mark("finish");p.shr(align,state,8);p.mask(size,state,255);p.rule(size,align,size,114)
    p.eq(size,z,"bad");p.lt(limit,size,"bad");p.write(i,size,1);p.inc(i,i);p.write(i,align,1);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def borrowed_type_plan(extended=False):
    # n, arity, unit|boolean<<1, prior allocations, prior heap count.
    # Two u64s per op: kind/heap/left/right/third, then call shape.
    # Missing operand=65535. Types and allocation ordinals are writable.
    p=Plan()
    n,arity,flags,alloc,heap,i,at,meta,kind,a,b,c,x,y,z,tmp=range(16)
    p.set(i,0);p.set(at,0)
    p.mark("op");p.eq(i,n,"done");p.read(meta,at,0);p.mask(kind,meta,255)
    p.shr(a,meta,16);p.mask(a,a,65535);p.shr(b,meta,32);p.mask(b,b,65535)
    p.shr(c,meta,48);p.add(z,i,arity);p.set(tmp,13);p.eq(kind,tmp,"constant")
    p.lt(a,z,"left");p.jmp("bad")
    p.mark("left");p.read(x,a,1);p.set(tmp,65535);p.eq(b,tmp,"absent")
    p.lt(b,z,"right");p.jmp("bad")
    p.mark("right");p.read(y,b,1);p.jmp("class")
    p.mark("absent");p.set(y,0)
    p.mark("class");p.set(tmp,12);p.eq(kind,tmp,"call")
    if extended:
        p.set(tmp,24);p.lt(kind,tmp,"legacy")
        p.set(tmp,28);p.lt(tmp,kind,"bad")
        p.set(tmp,1);p.ne(x,tmp,"bad");p.ne(y,tmp,"bad")
        p.set(tmp,65535);p.ne(c,tmp,"bad");p.jmp("num")
        p.mark("legacy")
    p.set(tmp,6);p.lt(kind,tmp,"memory");p.set(tmp,11);p.lt(tmp,kind,"bad")
    p.set(tmp,1);p.ne(x,tmp,"bad");p.ne(y,tmp,"bad")
    p.set(tmp,6);p.eq(kind,tmp,"num");p.mask(tmp,flags,2);p.set(x,0);p.eq(tmp,x,"bad")
    p.set(x,7);p.jmp("result")
    p.mark("memory");p.set(tmp,1);p.eq(kind,tmp,"allocate")
    p.set(tmp,4);p.eq(kind,tmp,"release")
    p.set(tmp,2);p.eq(kind,tmp,"effect");p.set(tmp,3);p.ne(kind,tmp,"bad")
    p.mark("effect");p.rule(x,x,y,105);p.set(tmp,1);p.op(9,x,kind,x,tmp,109)
    p.set(tmp,1);p.eq(x,tmp,"result");p.set(tmp,3);p.ne(x,tmp,"bad")
    p.jmp("unit")
    p.mark("allocate");p.set(tmp,1);p.ne(x,tmp,"bad");p.set(tmp,0);p.ne(y,tmp,"bad")
    p.set(tmp,65535);p.ne(c,tmp,"bad");p.set(tmp,5);p.eq(alloc,tmp,"bad")
    p.write(i,alloc,2);p.inc(alloc,alloc);p.shr(tmp,meta,8);p.mask(tmp,tmp,1)
    p.add(heap,heap,tmp);p.set(x,2);p.jmp("result")
    p.mark("release");p.set(tmp,2);p.ne(x,tmp,"bad");p.set(tmp,0);p.ne(y,tmp,"bad")
    p.set(tmp,65535);p.ne(c,tmp,"bad");p.set(x,3)
    p.mark("unit");p.mask(tmp,flags,1);p.set(y,0);p.eq(tmp,y,"bad");p.jmp("result")
    p.mark("call");p.set(tmp,2);p.ne(x,tmp,"bad");p.inc(tmp,at);p.read(meta,tmp,0)
    p.shr(tmp,meta,8);p.mask(tmp,tmp,255);p.ne(y,tmp,"bad")
    p.set(tmp,2);p.ne(y,tmp,"call_arity");p.eq(a,b,"bad")
    p.mark("call_arity");p.mask(tmp,meta,255);p.set(x,3);p.eq(tmp,x,"call_third")
    p.set(tmp,65535);p.ne(c,tmp,"bad");p.jmp("call_result")
    p.mark("call_third");p.lt(c,z,"third");p.jmp("bad")
    p.mark("third");p.read(x,c,1);p.set(tmp,1);p.ne(x,tmp,"bad")
    p.mark("call_result");p.shr(x,meta,16);p.mask(x,x,255);p.jmp("result")
    p.mark("constant");p.set(tmp,65535);p.ne(a,tmp,"bad");p.ne(b,tmp,"bad");p.ne(c,tmp,"bad")
    p.mark("num");p.set(x,1)
    p.mark("result");p.write(z,x,1);p.inc(i,i);p.inc(at,at,2);p.jmp("op")
    p.mark("done");p.rule(x,alloc,heap,105);p.inc(x,x);p.halt(x)
    p.mark("bad");p.set(x,0);p.halt(x)
    return p


def borrowed_edge_plan():
    # arity, number of initialized slots; metadata slot|tag<<16.
    p=Plan()
    n,count,i,meta,slot,tag,actual,j,prior,tmp,z,one,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0)
    p.mark("port");p.eq(i,n,"done");p.read(meta,i,0)
    p.mask(slot,meta,65535);p.shr(tag,meta,16)
    p.lt(slot,count,"check");p.jmp("bad")
    p.mark("check");p.read(actual,slot,1);p.ne(actual,tag,"bad")
    p.set(tmp,2);p.ne(tag,tmp,"next");p.set(j,0)
    p.mark("prior");p.eq(j,i,"next");p.read(prior,j,0);p.mask(prior,prior,65535)
    p.eq(slot,prior,"bad");p.inc(j,j);p.jmp("prior")
    p.mark("next");p.inc(i,i);p.jmp("port")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def borrowed_interface_plan():
    # n, unit|boolean<<1, entry. Metadata arity/second/result bytes.
    # Regions: descriptor IDs, function signature+export, six zeroed slots.
    p=Plan()
    n,flags,entry,count,i,meta,shape,returns,code,sig,desc,tmp,z,one,two,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(count,2)
    p.write(z,one,1);p.write(one,two,1)
    p.mask(tmp,flags,1);p.eq(tmp,z,"boolean");p.set(desc,3);p.write(count,desc,1);p.inc(count,count)
    p.mark("boolean");p.mask(tmp,flags,2);p.eq(tmp,z,"start")
    p.set(desc,7);p.write(count,desc,1);p.inc(count,count)
    p.mark("start");p.set(i,0)
    p.mark("function");p.eq(i,n,"done");p.read(meta,i,0);p.mask(tmp,meta,255)
    p.set(desc,3);p.eq(tmp,desc,"triple");p.ne(tmp,two,"bad")
    p.shr(tmp,meta,8);p.mask(tmp,tmp,255);p.set(shape,0)
    p.eq(tmp,one,"result");p.ne(tmp,two,"bad");p.set(shape,1);p.jmp("result")
    p.mark("triple");p.set(shape,2);p.shr(tmp,meta,8);p.mask(tmp,tmp,255);p.ne(tmp,two,"bad")
    p.mark("result");p.shr(tmp,meta,16);p.mask(tmp,tmp,255);p.set(returns,0)
    p.eq(tmp,one,"key");p.ne(tmp,two,"bad");p.set(returns,1)
    p.mark("key");p.add(code,shape,shape);p.add(code,code,returns);p.read(sig,code,3)
    p.ne(sig,z,"export");p.set(tmp,8);p.add(desc,code,tmp);p.write(count,desc,1)
    p.inc(count,count);p.mov(sig,count);p.write(code,sig,3)
    p.mark("export");p.set(tmp,0);p.ne(i,entry,"publish");p.set(tmp,1)
    p.mark("publish");p.inc(sig,sig,-1);p.rule(sig,sig,tmp,105);p.write(i,sig,2)
    p.inc(i,i);p.jmp("function")
    p.mark("done");p.inc(count,count);p.halt(count)
    p.mark("bad");p.halt(z)
    return p


def borrowed_call_scan():
    # n, stride, kind offset, callee offset, function bound, emit flag.
    # Direct byte grant of operations, exact u32 output grant when emitting.
    p=Plan()
    n,stride,kindoff,targetoff,limit,emit,i,base,at,kind,target,out,z,one,call,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(call,12);p.set(i,0);p.set(base,0);p.set(out,0)
    p.mark("op");p.eq(i,n,"done");p.add(at,base,kindoff);p.op(19,kind,at,imm=0)
    p.ne(kind,call,"next");p.add(at,base,targetoff);p.op(19,target,at,imm=0)
    p.lt(target,limit,"edge");p.jmp("bad")
    p.mark("edge");p.eq(emit,z,"count");p.write(out,target,1)
    p.mark("count");p.inc(out,out)
    p.mark("next");p.add(base,base,stride);p.inc(i,i);p.jmp("op")
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def borrowed_arena_append():
    # Region 0: active path prefix (184-byte descriptors). Region 1:
    # retained byte owner. Inputs: path count, used rows, capacity.
    p=Plan()
    n,used,cap,base,count,start,tmp,at,prev,limit,need,bytes_,z,one,stride,res=range(16)
    p.set(z,0);p.set(one,1);p.set(stride,184)
    p.eq(n,z,"bad");p.set(tmp,64);p.lt(tmp,n,"bad")
    p.rule(tmp,n,stride,111);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(limit,1137);p.lt(limit,cap,"bad");p.lt(cap,used,"bad")
    p.set(tmp,117944);p.rule(bytes_,cap,tmp,111);p.count(at,1);p.ne(bytes_,at,"bad")
    p.inc(base,n,-1);p.rule(base,base,stride,111)
    p.inc(at,base,128);p.op(19,count,at,imm=0)
    p.set(tmp,255);p.lt(count,tmp,"room");p.jmp("bad")
    p.mark("room");p.inc(at,base,176);p.op(19,start,at,imm=0)
    p.eq(count,z,"new");p.add(tmp,start,count);p.ne(tmp,used,"bad");p.jmp("previous")
    p.mark("new");p.ne(start,z,"bad");p.mov(start,used)
    p.mark("previous");p.eq(n,one,"first")
    p.sub(prev,base,stride);p.inc(at,prev,128);p.op(19,tmp,at,imm=0)
    p.eq(tmp,z,"bad");p.set(res,255);p.lt(res,tmp,"bad")
    p.inc(at,prev,176);p.op(19,res,at,imm=0);p.add(tmp,tmp,res)
    p.ne(tmp,start,"bad");p.jmp("grow")
    p.mark("first");p.ne(start,z,"bad")
    p.mark("grow");p.inc(need,used);p.lt(limit,need,"budget")
    p.lt(cap,need,"resize");p.jmp("publish")
    p.mark("resize");p.add(cap,cap,cap);p.eq(cap,z,"initial")
    p.lt(limit,cap,"clamp");p.jmp("allocate")
    p.mark("initial");p.set(cap,1);p.jmp("allocate")
    p.mark("clamp");p.mov(cap,limit)
    p.mark("allocate");p.set(tmp,117944);p.rule(bytes_,cap,tmp,111);p.op(16,a=bytes_,imm=1)
    p.mark("publish");p.inc(at,base,176);p.op(22,a=at,b=start,imm=0)
    p.inc(at,base,128);p.inc(count,count);p.op(22,a=at,b=count,imm=0);p.halt(need)
    p.mark("budget");p.set(res,-1);p.halt(res)
    p.mark("bad");p.halt(z)
    return p


def borrowed_arena_partition():
    # Validate all offsets before exposing any raw block pointers.
    # Read-only paths and owner bytes, actual used row count.
    p=Plan()
    n,used,i,base,end,count,start,tmp,cap,z,one,stride,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(stride,184)
    p.eq(n,z,"bad");p.set(tmp,64);p.lt(tmp,n,"bad")
    p.rule(tmp,n,stride,111);p.count(cap,0);p.ne(tmp,cap,"bad")
    p.set(tmp,1137);p.lt(tmp,used,"bad");p.set(tmp,117944)
    p.rule(tmp,used,tmp,111);p.count(cap,1);p.ne(cap,tmp,"bad")
    p.set(i,0);p.set(base,0);p.set(end,0)
    p.mark("row");p.inc(tmp,base,128);p.op(19,count,tmp,imm=0)
    p.eq(count,z,"bad");p.set(tmp,255);p.lt(tmp,count,"bad")
    p.inc(tmp,base,176);p.op(19,start,tmp,imm=0);p.ne(start,end,"bad")
    p.add(end,end,count);p.lt(used,end,"bad")
    p.inc(i,i);p.add(base,base,stride);p.lt(i,n,"row")
    p.ne(end,used,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def compose_stage(p,plan,prefix,regions,line_length=False,*,failure="bad",owned=False):
    marks={}
    for label,pc in plan.labels.items():marks.setdefault(pc,[]).append(label)
    for pc,(op,d,a,b,c,imm,note) in enumerate(plan.code):
        for label in marks.get(pc,[]):p.mark(prefix+label)
        if op==14:
            p.mov(15,a);p.jmp(prefix+"exit");continue
        if line_length and op==17 and imm==0:
            p.set(d,8);p.read(d,d,5);continue
        if op in (7,8,17,19,20,22,23) or (owned and op==16):imm=regions[imm]
        elif op==21:
            imm=(imm&65535)|(regions[(imm>>16)&15]<<16)|(regions[(imm>>20)&15]<<20)
        elif op in (16,18,24,25):raise ValueError("unsupported block stage instruction")
        elif isinstance(imm,str):imm=prefix+imm
        p.op(op,d,a,b,c,imm,note)
    p.mark(prefix+"exit")
    if failure is not None:p.set(14,0);p.eq(15,14,failure)


def borrowed_module_semantics():
    # 0 control, 1 arena, 2 signatures, 3 metadata, 4 opcodes,
    # 5 types, 6 descriptors, 7 V5 owner. Metadata[2*i:2*i+2] is
    # consumed before writing ordinal i, so no unread input is clobbered.
    # Control: base, blocks, query, output, edge, n, arity, flags,
    # allocations, heap, function, functions, result, index, edges left, first target.
    # 16..19 hold path byte base, descriptor byte base, arena rows and prefix end.
    p=Plan()
    def save(reg,index):
        p.set(14,index);p.write(14,reg,0)
    def get(reg,index):
        p.set(14,index);p.read(reg,14,0)
    def args(*indices):
        for reg,index in enumerate(indices):get(reg,index)
    for r,size in ((0,20),(3,512),(5,258)):
        p.count(13,r);p.set(14,size);p.ne(13,14,"bad")
    p.set(13,0);p.eq(0,13,"bad");p.set(14,64);p.lt(14,0,"bad")
    p.set(14,1137);p.lt(14,1,"bad")
    for r,n,width in ((1,1,117944),(2,0,72),(6,0,184)):
        p.set(14,width);p.rule(12,n,14,111);p.count(14,r);p.ne(12,14,"bad")
    save(0,11);save(1,18);save(13,10);save(13,19)
    p.mark("function");args(10,11,18,19);p.eq(0,1,"complete")
    p.set(4,184);p.rule(4,0,4,111);save(4,17)
    for off,reg in ((128,5),(132,6),(136,7),(144,8),(176,9)):
        p.inc(10,4,off);p.op(19,reg,10,imm=6)
    p.ne(9,3,"bad");p.add(3,3,5);p.lt(2,3,"bad");save(3,19)
    p.set(10,0);p.eq(5,10,"bad");p.set(11,255);p.lt(11,5,"bad")
    p.set(11,117944);p.rule(9,9,11,111);save(9,16)
    p.add(6,6,7);p.add(6,6,7);save(6,7);save(5,1);save(8,12)
    save(10,8);save(10,9);save(10,13)
    p.inc(11,9,117120);p.set(12,6);p.prefix(11,11,12,1)
    p.set(12,65536);p.set(13,int.from_bytes(b"try","little"));p.rule(13,13,12,111)
    p.inc(13,13,int.from_bytes(b"en","little"));p.ne(11,13,"bad")
    p.mark("block");get(0,13);get(1,1);p.eq(0,1,"finish")
    p.set(2,117944);p.rule(3,0,2,111);get(4,16);p.add(3,3,4);save(3,0)
    p.inc(4,3,112976);p.op(19,0,4,imm=1);save(0,5)
    p.inc(4,3,117924);p.op(19,1,4,imm=1);save(1,6)
    p.set(4,2);p.lt(1,4,"bad");p.set(4,3);p.lt(4,1,"bad")
    p.add(4,0,1);p.set(5,258);p.lt(5,4,"bad")
    # Walk block name then parameter names. Stop at the field boundary
    # even for an unterminated descriptor. Compare adjacent names once.
    p.set(4,0);p.inc(5,3,117120);get(6,13);p.set(7,117944);p.set(8,0)
    p.mark("identifier");p.set(9,0);p.eq(6,8,"byte");p.set(6,1)
    p.mark("byte");p.set(10,64);p.eq(9,10,"bad");p.add(10,5,9);p.read(11,10,1)
    p.eq(6,8,"ordered");p.sub(10,10,7);p.read(12,10,1);p.rule(12,12,11,151)
    p.set(13,2);p.eq(12,13,"ordered");p.set(13,1);p.ne(12,13,"bad");p.set(6,0)
    p.mark("ordered");p.eq(11,8,"name_end");p.rule(12,11,9,145)
    p.set(13,1);p.ne(12,13,"bad");p.set(13,46);p.eq(11,13,"bad")
    p.set(13,45);p.eq(11,13,"bad");p.inc(9,9);p.jmp("byte")
    p.mark("name_end");p.eq(9,8,"bad");p.ne(6,8,"bad");p.eq(4,1,"names_done")
    p.inc(5,4,1);p.set(7,64);p.rule(5,5,7,111);p.add(5,5,3);p.mov(6,4)
    p.set(10,4);p.rule(10,4,10,111);p.add(10,10,3);p.inc(10,10,117912)
    p.op(19,11,10,imm=1);p.eq(11,8,"bad");p.set(12,7);p.ne(11,12,"tag")
    get(12,7);p.mask(12,12,2);p.eq(12,8,"bad")
    p.mark("tag");p.write(4,11,5);p.inc(4,4);p.jmp("identifier")
    p.mark("names_done")
    # Bound the two fields compared by PAIR_PREFIX before metadata lookup.
    p.set(4,0);p.inc(5,3,336)
    p.mark("fields");p.eq(4,0,"symbols")
    for name,offset,size in (("opcode",64,24),("callee",328,64)):
        p.inc(6,5,offset);p.inc(7,6,size);p.set(8,0)
        p.mark(name);p.eq(6,7,"bad");p.read(9,6,1);p.inc(6,6);p.ne(9,8,name)
    p.inc(4,4);p.inc(5,5,440);p.jmp("fields")
    p.mark("symbols")
    compose_stage(p,memory_symbol_resolution(True),"symbols_",{0:1,1:1,7:0})
    args(5,10,11)
    compose_stage(p,borrowed_semantic_metadata(True,True),"meta_",{0:1,1:2,2:3,3:4,7:0})
    args(5,6,7,8,9)
    compose_stage(p,borrowed_type_plan(True),"types_",{0:3,1:5,2:3})
    p.inc(15,15,-1);p.mask(0,15,255);save(0,8);p.shr(0,15,8);save(0,9)
    args(5)
    compose_stage(p,borrowed_allocation_publish(True),"alloc_",{0:1,1:3,7:0})
    get(4,0);p.inc(5,4,117928);p.op(19,6,5,imm=1);save(6,14)
    p.set(7,0);p.eq(6,7,"return");p.inc(5,4,256);p.read(8,5,1);p.ne(8,7,"bad")
    p.inc(5,4,117264);save(5,4);p.set(7,2);p.lt(7,6,"bad");p.ne(6,7,"edge")
    p.inc(5,4,117184);save(5,2);p.inc(5,4,117932);save(5,3)
    p.set(3,7);p.set(2,1);p.jmp("resolve")
    p.mark("return");p.inc(5,4,256);save(5,2);p.inc(5,4,112980);save(5,3)
    get(3,12);p.set(2,1);p.jmp("resolve")
    p.mark("edge");get(4,4);p.inc(5,4,64);save(5,2);p.inc(5,4,312);save(5,3)
    p.inc(5,4,304);p.op(19,2,5,imm=1);p.set(3,0)
    p.mark("resolve");args(5,6)
    compose_stage(p,memory_reference_slots(True),"ref_",{0:1,1:1,2:1,4:5,7:0})
    get(0,14);p.set(1,0);p.eq(0,1,"next")
    get(2,3);get(3,0);p.inc(3,3,117932);p.eq(2,3,"edge")
    args(1,5,6);p.add(1,1,2)
    compose_stage(p,borrowed_edge_rows(True),"edge_",{0:1,1:1,2:5,7:0})
    p.inc(15,15,-1);get(0,4);p.inc(1,0,308);p.op(22,a=1,b=15,imm=1)
    get(2,14);p.inc(2,2,-1);save(2,14);p.set(3,0);p.eq(2,3,"last")
    save(15,15);p.inc(0,0,324);save(0,4);p.jmp("edge")
    p.mark("last");get(0,0);p.inc(0,0,117928);p.op(19,1,0,imm=1);p.set(2,2);p.ne(1,2,"next")
    get(0,15);p.eq(0,15,"bad")
    p.mark("next");get(0,13);p.inc(0,0);save(0,13);p.jmp("block")
    p.mark("finish");get(0,1);p.set(1,117944);p.set(2,112976);p.set(3,117924)
    get(4,8);get(5,9);get(6,11);p.set(7,117936);get(8,16)
    for off,shift in ((117924,256),(117916,65536),(None,16777216)):
        if off is None:get(9,12)
        else:p.inc(9,8,off);p.op(19,9,9,imm=1)
        p.set(10,shift);p.rule(9,9,10,111);p.add(6,6,9)
    compose_stage(p,borrowed_frame_plan(True),"frame_",{0:1,1:0})
    get(4,17)
    for cell,off in ((0,156),(1,140),(2,180),(8,152),(9,160)):
        get(5,cell);p.inc(6,4,off);p.op(22,a=6,b=5,imm=6)
    get(0,10);p.inc(0,0);save(0,10);p.jmp("function")
    p.mark("complete");p.ne(2,3,"bad");p.set(0,1);p.halt(0)
    p.mark("bad");p.set(0,0);p.halt(0)
    return p


def borrowed_block_semantics():
    # Seven fixed grants plus V5 owner. The type scratch tail retains the
    # arguments across stages. Slots 0..257 remain reserved for actual types.
    p=Plan()
    def restore(*indices):
        for reg,index in enumerate(indices):
            p.set(14,258+index);p.read(reg,14,5)
    p.count(13,5);p.set(14,266);p.ne(13,14,"bad")
    for reg in range(7):
        p.set(14,258+reg);p.write(14,reg,5)
    compose_stage(p,memory_symbol_resolution(),"symbols_",{0:0,1:1})
    restore(0,5,6)
    compose_stage(p,borrowed_semantic_metadata(True),"metadata_",{0:1,1:2,2:3,3:4})
    restore(0,1,2,3,4)
    compose_stage(p,borrowed_type_plan(True),"types_",{0:3,1:5,2:6})
    p.set(14,265);p.write(14,15,5)
    restore(0)
    compose_stage(p,borrowed_allocation_publish(),"publish_",{0:1,1:6})
    restore(7);p.halt(0)
    p.mark("bad");p.set(0,0);p.halt(0)
    return p


def borrowed_module_signatures():
    # Sealed path partition, used block prefix, private 72-byte signatures.
    # Return the unique entry index + 1. Names must be strictly ordered.
    p=Plan()
    n,used,unit,boolean,i,path,dest,entry,j,at,v,tmp,tag,arity,z,one=range(16)
    p.set(z,0);p.set(one,1);p.eq(n,z,"bad");p.set(tmp,64);p.lt(tmp,n,"bad")
    p.set(tmp,1137);p.lt(tmp,used,"bad")
    for r,length,stride in ((0,n,184),(1,used,117944),(2,n,72)):
        p.set(tmp,stride);p.rule(tmp,length,tmp,111);p.count(v,r);p.ne(v,tmp,"bad")
    p.set(i,0);p.set(path,0);p.set(dest,0);p.set(entry,0)
    p.mark("function");p.inc(at,path,64);p.set(j,0);p.set(arity,0)
    p.eq(i,z,"name");p.set(arity,1)
    p.mark("name");p.set(tmp,64);p.eq(j,tmp,"bad");p.read(v,at,0)
    p.eq(arity,z,"sorted");p.inc(tmp,at,-184);p.read(tmp,tmp,0);p.rule(tmp,tmp,v,151)
    p.eq(tmp,one,"less");p.set(tag,2);p.ne(tmp,tag,"bad");p.jmp("sorted")
    p.mark("less");p.set(arity,0)
    p.mark("sorted");p.eq(v,z,"endname");p.rule(tmp,v,j,145);p.ne(tmp,one,"bad")
    p.set(tmp,46);p.eq(v,tmp,"bad");p.set(tmp,45);p.eq(v,tmp,"bad")
    p.inc(j,j);p.inc(at,at);p.jmp("name")
    p.mark("endname");p.eq(j,z,"bad");p.ne(arity,z,"bad")
    p.inc(at,path,64);p.set(tmp,64);p.op(24,a=at,b=dest,c=tmp,imm=32)
    p.inc(tmp,path,144);p.op(19,tag,tmp,imm=0)
    p.set(tmp,4);p.ne(j,tmp,"helper");p.op(19,v,at,imm=0);p.set(tmp,int.from_bytes(b"main","little"))
    p.ne(v,tmp,"helper");p.ne(tag,one,"bad");p.ne(entry,z,"bad");p.inc(entry,i);p.jmp("block")
    p.mark("helper");p.eq(tag,one,"block");p.set(tmp,2);p.ne(tag,tmp,"bad")
    p.mark("block");p.inc(at,path,176);p.op(19,v,at,imm=0)
    p.lt(v,used,"valid");p.jmp("bad")
    p.mark("valid");p.set(tmp,117944);p.rule(at,v,tmp,111);p.inc(at,at,117912)
    p.op(19,v,at,imm=1);p.set(tmp,2);p.ne(v,tmp,"bad")
    p.inc(at,at,4);p.op(19,v,at,imm=1);p.inc(at,at,8);p.op(19,arity,at,imm=1)
    p.eq(arity,tmp,"two");p.ne(v,tmp,"bad");p.set(tmp,3);p.ne(arity,tmp,"bad")
    p.inc(at,at,-4);p.op(19,tmp,at,imm=1);p.ne(tmp,one,"bad");p.jmp("publish")
    p.mark("two");p.eq(v,one,"publish");p.ne(v,tmp,"bad")
    p.mark("publish");p.set(tmp,256);p.rule(v,v,tmp,111);p.add(v,v,arity)
    p.set(tmp,65536);p.rule(tag,tag,tmp,111);p.add(v,v,tag)
    p.inc(at,dest,64);p.set(tmp,8);p.op(23,a=at,b=v,c=tmp,imm=2)
    p.inc(at,path,132);p.op(22,a=at,b=unit,imm=0);p.inc(at,at,4);p.op(22,a=at,b=boolean,imm=0)
    p.inc(i,i);p.inc(path,path,184);p.inc(dest,dest,72);p.lt(i,n,"function")
    p.halt(entry);p.mark("bad");p.halt(z)
    return p


def borrowed_module_calls(fused=False):
    # Count and emit complete module CSR. Grants: path descriptor prefix,
    # used arena bytes, n+1 u32 offsets, exact edge region (empty on count).
    # Both passes independently validate the partition and operation bounds.
    p=Plan()
    n,used,emit,f,pathbase,blockbase,remaining,opbase,num,total,pathops,out,tmp,kind,z,one=range(16)
    p.set(z,0);p.set(one,1);p.eq(n,z,"bad");p.set(tmp,64);p.lt(tmp,n,"bad")
    p.lt(one,emit,"bad");p.set(tmp,184);p.rule(tmp,n,tmp,111);p.count(kind,0);p.ne(tmp,kind,"bad")
    p.set(tmp,1137);p.lt(tmp,used,"bad");p.set(tmp,117944);p.rule(used,used,tmp,111)
    p.count(tmp,1);p.ne(tmp,used,"bad");p.inc(tmp,n);p.count(kind,2)
    if fused:p.lt(kind,tmp,"bad")
    else:p.ne(tmp,kind,"bad")
    if not fused:p.count(tmp,3);p.eq(emit,one,"init");p.ne(tmp,z,"bad")
    p.mark("init");p.set(f,0);p.set(pathbase,0);p.set(blockbase,0);p.set(total,0);p.set(out,0)
    p.mark("function");p.eq(f,n,"finish")
    if not fused:p.eq(emit,z,"row");p.read(tmp,f,2);p.ne(tmp,out,"bad");p.jmp("bounds")
    p.mark("row");p.write(f,out,2)
    p.mark("bounds");p.inc(tmp,pathbase,176);p.op(19,kind,tmp,imm=0)
    p.set(tmp,117944);p.rule(kind,kind,tmp,111);p.ne(kind,blockbase,"bad")
    p.inc(tmp,pathbase,128);p.op(19,remaining,tmp,imm=0)
    p.eq(remaining,z,"bad");p.set(tmp,255);p.lt(tmp,remaining,"bad");p.set(pathops,0)
    p.mark("block");p.eq(remaining,z,"pathdone")
    p.lt(blockbase,used,"inblock");p.jmp("bad")
    p.mark("inblock");p.inc(tmp,blockbase,112976);p.op(19,num,tmp,imm=1)
    p.set(tmp,256);p.lt(tmp,num,"bad");p.add(total,total,num);p.set(tmp,10000);p.lt(tmp,total,"bad")
    p.add(pathops,pathops,num);p.set(tmp,510);p.lt(tmp,pathops,"bad")
    p.inc(opbase,blockbase,336)
    p.mark("operation");p.eq(num,z,"nextblock")
    p.inc(tmp,opbase,392);p.op(19,kind,tmp,imm=1);p.set(tmp,12);p.ne(kind,tmp,"nextop")
    p.inc(tmp,opbase,408);p.op(19,kind,tmp,imm=1);p.lt(kind,n,"edge");p.jmp("bad")
    p.mark("edge");p.eq(emit,z,"count");p.count(tmp,3);p.lt(out,tmp,"write");p.jmp("bad")
    p.mark("write");p.write(out,kind,3)
    p.mark("count");p.inc(out,out)
    p.mark("nextop");p.inc(opbase,opbase,440);p.inc(num,num,-1);p.jmp("operation")
    p.mark("nextblock");p.inc(blockbase,blockbase,117944);p.inc(remaining,remaining,-1);p.jmp("block")
    p.mark("pathdone");p.inc(tmp,pathbase,180);p.op(19,kind,tmp,imm=0);p.ne(kind,pathops,"bad")
    p.inc(f,f);p.inc(pathbase,pathbase,184);p.jmp("function")
    p.mark("finish");p.ne(blockbase,used,"bad")
    if fused:p.jmp("lastrow")
    else:p.eq(emit,z,"lastrow")
    p.read(tmp,n,2);p.ne(tmp,out,"bad");p.count(tmp,3);p.ne(tmp,out,"bad");p.jmp("done")
    p.mark("lastrow");p.write(n,out,2)
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def borrowed_path_calls():
    # One bounded repetition traverses the complete, contiguous block grant.
    # n, function bound, verified operation count, emit. Region 0 is the
    # 117944-byte block ABI (m4 ops at 336, count at 112976).
    # Region 1 is an exact u32 call-edge grant in emit mode, empty otherwise.
    # Result is edge count+1; caller must not consume partial writes on failure.
    p=Plan()
    n,limit,expected,emit,i,base,j,at,num,total,out,kind,tmp,z,one,cap=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0);p.set(total,0);p.set(out,0)
    p.eq(n,z,"bad");p.set(tmp,255);p.lt(tmp,n,"bad")
    p.eq(limit,z,"bad");p.set(tmp,64);p.lt(tmp,limit,"bad")
    p.set(tmp,510);p.lt(tmp,expected,"bad");p.lt(one,emit,"bad")
    p.set(tmp,117944);p.rule(tmp,n,tmp,111);p.count(cap,0);p.ne(tmp,cap,"bad")
    p.count(cap,1);p.eq(emit,one,"output");p.ne(cap,z,"bad")
    p.mark("output");p.lt(expected,cap,"bad")
    p.mark("block");p.eq(i,n,"finish")
    p.inc(at,base,112976);p.op(19,num,at,imm=0)
    p.set(tmp,256);p.lt(tmp,num,"bad")
    p.add(total,total,num);p.lt(expected,total,"bad")
    p.set(j,0);p.inc(at,base,336)
    p.mark("operation");p.eq(j,num,"next_block")
    p.inc(tmp,at,392);p.op(19,kind,tmp,imm=0)
    p.set(tmp,12);p.ne(kind,tmp,"next_operation")
    p.inc(tmp,at,408);p.op(19,kind,tmp,imm=0)
    p.lt(kind,limit,"edge");p.jmp("bad")
    p.mark("edge");p.eq(emit,z,"count")
    p.lt(out,cap,"write");p.jmp("bad")
    p.mark("write");p.write(out,kind,1)
    p.mark("count");p.inc(out,out)
    p.mark("next_operation");p.inc(at,at,440);p.inc(j,j);p.jmp("operation")
    p.mark("next_block");p.inc(base,base,117944);p.inc(i,i);p.jmp("block")
    p.mark("finish");p.ne(total,expected,"bad");p.eq(emit,z,"done");p.ne(out,cap,"bad")
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def borrowed_cfg_plan():
    # n,stride,edge-count offset,first target offset,edge stride,emit flag.
    # Direct block descriptors; regions 1/2 are CSR offsets/destinations.
    p=Plan()
    n,stride,countoff,targetoff,edge_stride,emit,i,base,at,num,j,target,out,z,two,tmp=range(16)
    p.set(z,0);p.set(two,2);p.set(i,0);p.set(base,0);p.set(out,0)
    p.mark("block");p.eq(i,n,"finish");p.eq(emit,z,"read");p.write(i,out,1)
    p.mark("read");p.add(at,base,countoff);p.op(19,num,at,imm=0);p.lt(two,num,"bad")
    p.set(j,0);p.add(at,base,targetoff)
    p.mark("edge");p.eq(j,num,"next");p.op(19,target,at,imm=0)
    p.lt(target,n,"valid");p.jmp("bad")
    p.mark("valid");p.eq(emit,z,"count");p.write(out,target,2)
    p.mark("count");p.inc(out,out);p.add(at,at,edge_stride);p.inc(j,j);p.jmp("edge")
    p.mark("next");p.add(base,base,stride);p.inc(i,i);p.jmp("block")
    p.mark("finish");p.eq(emit,z,"done");p.write(n,out,1)
    p.mark("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def borrowed_frame_plan(arena=False):
    # n,stride,op-count offset,arity offset,allocations,heap,signature.
    # signature bytes: module functions, entry arity, second tag, result.
    # initial[7] is base-field offset; V4 writes bases in place.
    # Region 1 returns storage base, frame length, total operations.
    p=Plan()
    n,stride,opoff,arityoff,alloc,heap,sig,baseoff,base,at,ops,arity,slots,total,z,tmp=range(16)
    p.set(z,0);p.set(base,0);p.set(slots,0);p.set(total,0)
    if arena:p.set(base,16);p.read(base,base,1)
    p.mark("block");p.eq(n,z,"heap");p.add(at,base,opoff);p.op(19,ops,at,imm=0)
    p.add(at,base,arityoff);p.op(19,arity,at,imm=0)
    p.set(tmp,2);p.lt(arity,tmp,"bad");p.set(tmp,3);p.lt(tmp,arity,"bad")
    p.add(at,base,baseoff);p.op(22,a=at,b=slots,imm=0)
    p.add(total,total,ops);p.add(slots,slots,ops);p.add(slots,slots,arity)
    p.set(tmp,510);p.lt(tmp,slots,"bad");p.inc(n,n,-1);p.add(base,base,stride);p.jmp("block")
    p.mark("heap");p.write(z,slots,1);p.add(slots,slots,alloc);p.eq(heap,z,"frame")
    p.ne(alloc,heap,"bad");p.set(tmp,0x01010201);p.ne(sig,tmp,"bad");p.inc(slots,slots,3)
    p.mark("frame");p.set(tmp,510);p.lt(tmp,slots,"bad");p.shr(slots,slots,1)
    p.set(tmp,16);p.rule(slots,slots,tmp,111);p.inc(slots,slots,8)
    p.set(tmp,1);p.write(tmp,slots,1);p.set(tmp,2);p.write(tmp,total,1);p.set(tmp,1);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def borrowed_module_csr():
    # Three u32 fields per function: blocks, operations, calls.
    # Publish CSR row offsets and total calls+1 after schema bounds checks.
    p=Plan()
    n,i,at,blocks,ops,calls,nb,no,nc,tmp,z,one,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(at,0);p.set(blocks,0);p.set(ops,0);p.set(calls,0)
    p.mark("path");p.eq(i,n,"done");p.write(i,calls,1)
    p.read(nb,at,0);p.inc(at,at);p.read(no,at,0);p.inc(at,at);p.read(nc,at,0);p.inc(at,at)
    p.eq(nb,z,"bad");p.lt(no,nc,"bad");p.add(blocks,blocks,nb);p.add(ops,ops,no);p.add(calls,calls,nc)
    p.set(tmp,4096);p.lt(tmp,blocks,"bad");p.set(tmp,10000);p.lt(tmp,ops,"bad");p.inc(i,i);p.jmp("path")
    p.mark("done");p.write(n,calls,1);p.inc(calls,calls);p.halt(calls)
    p.mark("bad");p.halt(z)
    return p


def descriptor_field_copy():
    # start,len; bounded input bytes, writable output bytes len+1.
    p=Plan()
    start,n,limit,end,i,at,left,width,value,z,one,eight,tmp,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8);p.set(i,0)
    p.count(limit,0);p.add(end,start,n);p.lt(limit,end,"bad");p.eq(n,z,"bad")
    p.count(tmp,1);p.inc(end,n);p.ne(tmp,end,"bad")
    p.mark("copy");p.eq(i,n,"finish");p.sub(left,n,i);p.mov(width,left)
    p.lt(eight,left,"wide");p.jmp("read")
    p.mark("wide");p.mov(width,eight)
    p.mark("read");p.add(at,start,i);p.prefix(value,at,width,0)
    p.op(23,a=i,b=value,c=width,imm=1);p.add(i,i,width);p.jmp("copy")
    p.mark("finish");p.write(n,z,1);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def source_delimiter_plan():
    # n rows, normalized byte count, restore flag. Region0 writable
    # text excluding terminator; region1 row triples. Restore all NULs.
    p=Plan()
    n,length,mode,i,at,start,size,byte,z,one,lf,off,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(lf,10);p.set(i,0);p.set(off,0)
    p.ne(mode,z,"restore")
    p.mark("row");p.eq(i,n,"done");p.read(start,off,1);p.inc(off,off);p.read(size,off,1);p.inc(off,off,2)
    p.lt(start,length,"end");p.jmp("bad")
    p.mark("end");p.add(at,start,size);p.lt(at,length,"check");p.jmp("bad")
    p.mark("check");p.read(byte,at,0);p.ne(byte,lf,"bad");p.write(at,z,0)
    p.inc(i,i);p.jmp("row")
    p.mark("restore");p.eq(i,length,"done");p.read(byte,i,0);p.ne(byte,z,"next");p.write(i,lf,0)
    p.mark("next");p.inc(i,i);p.jmp("restore")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def source_operation_plan():
    # profile, opcode byte offset. Row bytes, writable m4_op, six field
    # offsets (x,y,z,callee,heap,value). Header is already recognized.
    # Return 1 for completion or array literal offset+1 for list reader.
    p=Plan()
    mode,pos,n,policy,seen,callee,kind,a,b,at,dest,lim,tmp,z,one,eight=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8);p.count(n,0)
    p.prefix(a,pos,eight,1);p.inc(at,pos,8);p.prefix(b,at,eight,1)
    p.op(9,policy,a,b,mode,125);p.set(seen,0);p.set(callee,0);p.set(pos,0)
    p.set(mode,2);p.set(tmp,2);p.eq(policy,tmp,"three");p.set(tmp,4);p.eq(policy,tmp,"three")
    p.set(tmp,7);p.ne(policy,tmp,"scan")
    p.mark("three");p.set(mode,3)
    p.mark("scan");p.sub(tmp,n,pos);p.set(at,10);p.lt(tmp,at,"finish")
    p.prefix(a,pos,eight,0);p.inc(at,pos,8);p.prefix(b,at,eight,0)
    p.rule(kind,a,b,126)
    p.set(tmp,5);p.eq(policy,tmp,"literal_only");p.set(tmp,6);p.eq(policy,tmp,"literal_only")
    p.eq(kind,one,"source");p.set(tmp,2);p.eq(kind,tmp,"callee")
    p.set(tmp,4);p.eq(kind,tmp,"heap");p.jmp("next")
    p.mark("literal_only");p.set(tmp,3);p.ne(kind,tmp,"next");p.inc(at,pos,10)
    p.set(tmp,6);p.eq(policy,tmp,"array");p.set(a,0);p.set(b,0)
    p.mark("digit");p.eq(at,n,"number_end");p.read(tmp,at,0)
    p.set(dest,48);p.lt(tmp,dest,"number_end");p.set(dest,57);p.lt(dest,tmp,"number_end")
    p.set(dest,20);p.eq(b,dest,"bad");p.rule(dest,tmp,a,97);p.eq(dest,z,"bad")
    p.rule(a,a,tmp,98);p.inc(b,b);p.inc(at,at);p.jmp("digit")
    p.mark("number_end");p.eq(b,z,"bad");p.set(tmp,5);p.read(dest,tmp,2)
    p.op(23,a=dest,b=a,c=eight,imm=1);p.halt(one)
    p.mark("array");p.inc(at,at);p.halt(at)
    p.mark("source");p.eq(seen,mode,"next");p.read(dest,seen,2);p.inc(seen,seen)
    p.set(lim,79);p.jmp("copy")
    p.mark("callee");p.ne(callee,z,"next");p.set(tmp,3);p.eq(policy,tmp,"callee_copy")
    p.set(tmp,4);p.ne(policy,tmp,"next")
    p.mark("callee_copy");p.set(callee,1);p.set(tmp,3);p.read(dest,tmp,2);p.set(lim,63)
    p.mark("copy");p.inc(at,pos,10);p.set(a,0)
    p.mark("char");p.eq(at,n,"bad");p.read(tmp,at,0);p.set(b,34);p.eq(tmp,b,"quote")
    p.eq(a,lim,"bad");p.eq(tmp,z,"bad");p.write(dest,tmp,1)
    p.inc(dest,dest);p.inc(at,at);p.inc(a,a);p.jmp("char")
    p.mark("quote");p.eq(a,z,"bad");p.write(dest,z,1);p.mov(pos,at);p.jmp("next")
    p.mark("heap");p.set(tmp,7);p.ne(policy,tmp,"next");p.set(tmp,4);p.read(dest,tmp,2)
    p.op(22,a=dest,b=one,imm=1)
    p.mark("next");p.inc(pos,pos);p.jmp("scan")
    p.mark("finish");p.set(tmp,5);p.eq(policy,tmp,"bad");p.set(tmp,6);p.eq(policy,tmp,"bad")
    p.eq(seen,z,"bad");p.set(tmp,3);p.eq(policy,tmp,"call_required");p.set(tmp,4);p.ne(policy,tmp,"done")
    p.mark("call_required");p.eq(callee,z,"bad")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def source_edge_plan():
    # args offset, target offset, arity offset. All output bytes directly
    # in the edge descriptor. Source follows the branch's JSON fragment.
    p=Plan()
    args,target,arity,n,pos,argc,at,a,b,tmp,dest,lim,z,one,eight,stage=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8);p.count(n,0);p.set(pos,0);p.set(argc,0);p.set(stage,0)
    p.mark("scan");p.eq(pos,n,"bad");p.read(tmp,pos,0);p.set(a,93);p.eq(tmp,a,"target")
    p.sub(tmp,n,pos);p.set(a,10);p.lt(tmp,a,"next")
    p.prefix(a,pos,eight,0);p.inc(at,pos,8);p.prefix(b,at,eight,0);p.rule(tmp,a,b,126)
    p.ne(tmp,one,"next");p.set(tmp,3);p.eq(argc,tmp,"bad")
    p.set(tmp,80);p.rule(dest,argc,tmp,111);p.add(dest,dest,args);p.inc(argc,argc)
    p.inc(at,pos,10);p.set(lim,79);p.jmp("copy")
    p.mark("target");p.inc(pos,pos)
    p.mark("colon");p.eq(pos,n,"bad");p.read(tmp,pos,0);p.set(a,58);p.eq(tmp,a,"open");p.inc(pos,pos);p.jmp("colon")
    p.mark("open");p.inc(pos,pos);p.eq(pos,n,"bad");p.read(tmp,pos,0);p.set(a,34);p.ne(tmp,a,"bad")
    p.inc(at,pos);p.mov(dest,target);p.set(lim,63);p.set(stage,1)
    p.mark("copy");p.set(a,0)
    p.mark("char");p.eq(at,n,"bad");p.read(tmp,at,0);p.set(b,34);p.eq(tmp,b,"close")
    p.eq(a,lim,"bad");p.eq(tmp,z,"bad");p.write(dest,tmp,1);p.inc(dest,dest);p.inc(at,at);p.inc(a,a);p.jmp("char")
    p.mark("close");p.eq(a,z,"bad");p.write(dest,z,1);p.ne(stage,z,"done");p.mov(pos,at)
    p.mark("next");p.inc(pos,pos);p.jmp("scan")
    p.mark("done");p.op(22,a=arity,b=argc,imm=1);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def source_header_plan():
    # mode 0: let id:type = opcode; mode 1: fn name = ... "result":"tag".
    # region 1 writable descriptor; initial offsets name and secondary field.
    p=Plan()
    mode,name,field,n,pos,dest,k,byte,tmp,stop,limit,phase,z,one,eight,a=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8);p.count(n,0);p.set(phase,0)
    p.mov(dest,name);p.set(limit,63);p.set(pos,4);p.set(stop,58)
    p.eq(mode,z,"start");p.set(pos,3);p.set(stop,32)
    p.mark("start");p.set(k,0)
    p.mark("copy");p.eq(pos,n,"bad");p.read(byte,pos,0);p.eq(byte,stop,"close")
    p.eq(k,limit,"bad");p.eq(byte,z,"bad");p.write(dest,byte,1);p.inc(dest,dest);p.inc(k,k);p.inc(pos,pos);p.jmp("copy")
    p.mark("close");p.eq(k,z,"bad");p.write(dest,z,1);p.ne(phase,z,"done")
    p.ne(mode,z,"result");p.inc(pos,pos)
    p.mark("type");p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(tmp,32);p.eq(byte,tmp,"equal");p.inc(pos,pos);p.jmp("type")
    p.mark("equal");p.inc(pos,pos);p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(tmp,61);p.ne(byte,tmp,"bad")
    p.inc(pos,pos);p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(tmp,32);p.ne(byte,tmp,"bad")
    p.inc(pos,pos);p.mov(dest,field);p.set(limit,23);p.set(stop,32);p.set(phase,1);p.jmp("start")
    p.mark("result");p.sub(tmp,n,pos);p.set(a,10);p.lt(tmp,a,"bad")
    p.set(a,4);p.prefix(byte,pos,a,0);p.set(tmp,int.from_bytes(b'"res',"little"));p.ne(byte,tmp,"next")
    p.inc(tmp,pos,4);p.prefix(byte,tmp,a,0);p.set(tmp,int.from_bytes(b'ult"',"little"));p.ne(byte,tmp,"next")
    p.inc(tmp,pos,8);p.set(a,2);p.prefix(byte,tmp,a,0);p.set(a,int.from_bytes(b':"',"little"));p.ne(byte,a,"next")
    p.inc(pos,pos,10);p.sub(tmp,n,pos);p.set(a,5);p.lt(tmp,a,"bad")
    p.prefix(byte,pos,a,0);p.rule(byte,byte,z,131);p.op(22,a=field,b=byte,imm=1);p.jmp("done")
    p.mark("next");p.inc(pos,pos);p.jmp("result")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def source_parameters_plan():
    # initial block-name, parameter-array, tags-array, arity, third offsets.
    # Write names/types directly to arbitrary bounded descriptor offsets.
    p=Plan()
    name,params,tags,arity,third,n,pos,argc,dest,k,byte,tmp,stop,z,one,eight=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8);p.count(n,0)
    p.set(pos,6);p.mov(dest,name);p.set(argc,0);p.set(stop,32);p.set(k,0)
    p.mark("copy");p.eq(pos,n,"bad");p.read(byte,pos,0);p.eq(byte,stop,"close")
    p.set(tmp,63);p.eq(k,tmp,"bad");p.eq(byte,z,"bad");p.write(dest,byte,1);p.inc(dest,dest);p.inc(k,k);p.inc(pos,pos);p.jmp("copy")
    p.mark("close");p.eq(k,z,"bad");p.write(dest,z,1)
    p.set(tmp,34);p.ne(stop,tmp,"scan");p.inc(pos,pos);p.sub(tmp,n,pos);p.set(byte,14);p.lt(tmp,byte,"bad")
    p.set(tmp,4);p.prefix(byte,pos,tmp,0);p.set(tmp,int.from_bytes(b',"ty',"little"));p.ne(byte,tmp,"bad")
    p.inc(tmp,pos,4);p.set(byte,4);p.prefix(byte,tmp,byte,0);p.set(tmp,int.from_bytes(b'pe":',"little"));p.ne(byte,tmp,"bad")
    p.inc(pos,pos,8);p.read(byte,pos,0);p.set(tmp,34);p.ne(byte,tmp,"bad");p.inc(pos,pos)
    p.set(tmp,5);p.prefix(byte,pos,tmp,0);p.rule(byte,byte,z,131)
    p.set(tmp,4);p.rule(dest,argc,tmp,111);p.add(dest,dest,tags);p.op(22,a=dest,b=byte,imm=1)
    p.inc(argc,argc)
    p.mark("scan");p.sub(tmp,n,pos);p.lt(tmp,eight,"done")
    p.set(tmp,4);p.prefix(byte,pos,tmp,0);p.set(tmp,int.from_bytes(b'"nam',"little"));p.ne(byte,tmp,"next")
    p.inc(tmp,pos,4);p.set(byte,4);p.prefix(byte,tmp,byte,0);p.set(tmp,int.from_bytes(b'e":"',"little"));p.ne(byte,tmp,"next")
    p.set(tmp,3);p.eq(argc,tmp,"bad");p.set(tmp,64);p.rule(dest,argc,tmp,111);p.add(dest,dest,params)
    p.inc(pos,pos,8);p.set(stop,34);p.set(k,0);p.jmp("copy")
    p.mark("next");p.inc(pos,pos);p.jmp("scan")
    p.mark("done");p.op(22,a=arity,b=argc,imm=1);p.set(tmp,3);p.eq(argc,tmp,"third");p.op(22,a=third,b=z,imm=1);p.halt(one)
    p.mark("third");p.op(22,a=third,b=one,imm=1);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def source_route_plan():
    # Scan the original (not yet normalized) source once. Exact same
    # byte patterns as the prior route and function-count queries.
    p=Plan()
    n,pos,functions,blocks,flags,byte,left,tmp,a,b,c,z,one,eight,*_=range(16)
    p.count(n,0);p.set(pos,0);p.set(functions,0);p.set(blocks,0);p.set(flags,0)
    p.set(z,0);p.set(one,1);p.set(eight,8)
    patterns=[(b'\nfn ', "function"),(b'\nblock ', "block"),(b'["ref","ref"]',"pair"),
              (b'["ref","ref","u64"]',"pair"),(b'["ref","u64"]',"scalar"),
              (b' = const.value ',"effect"),(b' = mem.alloc ',"effect"),(b' = mem.free ',"effect")]
    p.mark("scan");p.eq(pos,n,"finish");p.read(byte,pos,0);p.sub(left,n,pos)
    for i,(pattern,target) in enumerate(patterns):
        miss=f"match{i+1}" if i+1<len(patterns) else "next"
        p.mark(f"match{i}");p.set(tmp,pattern[0]);p.ne(byte,tmp,miss)
        p.set(tmp,len(pattern));p.lt(left,tmp,miss)
        for j in range(0,len(pattern),4):
            chunk=pattern[j:j+4];p.set(tmp,len(chunk));p.inc(a,pos,j)
            p.prefix(b,a,tmp,0);p.set(c,int.from_bytes(chunk,"little"));p.ne(b,c,miss)
        p.jmp(target)
    p.mark("function");p.inc(functions,functions);p.jmp("next")
    p.mark("block");p.inc(blocks,blocks);p.jmp("next")
    p.mark("pair");p.set(tmp,4);p.rule(flags,flags,tmp,132);p.jmp("next")
    p.mark("scalar");p.set(tmp,1);p.rule(flags,flags,tmp,132);p.jmp("next")
    p.mark("effect");p.set(tmp,2);p.rule(flags,flags,tmp,132)
    p.mark("next");p.inc(pos,pos);p.jmp("scan")
    p.mark("finish");p.add(functions,functions,functions);p.lt(one,blocks,"borrowed")
    p.set(tmp,2);p.lt(tmp,functions,"borrowed");p.lt(tmp,flags,"borrowed");p.halt(functions)
    p.mark("borrowed");p.inc(functions,functions);p.halt(functions)
    return p


def borrowed_source_schedule():
    # Region 0: mutable normalized row triples. Rewrite kind in place
    # to event | path<<8 | block<<16 | operation<<24. Offsets/lengths
    # never change. Reject incomplete scopes and overflow before effects.
    p=Plan()
    n,capacity,i,at,kind,f,b,op,state,out,tmp,k,z,one,two,off=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(i,0);p.set(at,2)
    p.set(f,0);p.set(b,0);p.set(op,0);p.set(state,0)
    # CIR modes: hierarchy rows (0), arena owner (1), descriptors (2).
    # Module mode also publishes function count, block count and type flags.
    p.lt(one,off,"cir");p.jmp("source")
    p.mark("cir");p.eq(n,z,"bad");p.set(tmp,96);p.rule(tmp,n,tmp,111)
    p.count(k,0);p.ne(tmp,k,"bad");p.set(at,0);p.set(f,0);p.set(b,0)
    p.eq(off,two,"module_rows");p.set(tmp,3);p.ne(off,tmp,"bad")
    p.set(tmp,255);p.lt(tmp,n,"bad");p.set(tmp,117944);p.rule(tmp,n,tmp,111)
    p.count(k,2);p.ne(tmp,k,"bad")
    p.mark("block_row");p.inc(tmp,at,76);p.op(19,k,tmp,imm=0)
    p.lt(k,two,"bad");p.set(tmp,3);p.lt(tmp,k,"bad")
    p.inc(tmp,f,117924);p.op(22,a=tmp,b=k,imm=2)
    p.sub(k,k,two);p.inc(tmp,f,112984);p.op(22,a=tmp,b=k,imm=2)
    p.inc(tmp,f,117120);p.set(op,64);p.op(24,a=at,b=tmp,c=op,imm=32)
    p.inc(at,at,96);p.inc(f,f,117944);p.inc(i,i);p.ne(i,n,"block_row");p.halt(one)
    p.mark("module_rows");p.set(tmp,64);p.lt(tmp,n,"bad")
    p.count(tmp,1);p.ne(tmp,z,"bad");p.set(tmp,184);p.rule(tmp,n,tmp,111)
    p.count(k,2);p.ne(tmp,k,"bad")
    p.mark("function_row");p.inc(tmp,at,68);p.op(19,k,tmp,imm=0)
    p.eq(k,z,"bad");p.set(tmp,255);p.lt(tmp,k,"bad")
    p.inc(tmp,f,128);p.op(22,a=tmp,b=k,imm=2)
    p.inc(tmp,f,176);p.op(22,a=tmp,b=b,imm=2)
    p.add(b,b,k);p.set(tmp,1137);p.lt(tmp,b,"budget")
    p.inc(tmp,f,64);p.set(op,64);p.op(24,a=at,b=tmp,c=op,imm=32)
    p.inc(at,at,96);p.inc(f,f,184);p.inc(i,i);p.ne(i,n,"function_row")
    p.set(tmp,117944);p.rule(tmp,b,tmp,111);p.op(16,a=tmp,imm=1)
    p.shr(tmp,capacity,1);p.mask(tmp,tmp,1);p.write(z,tmp,5)
    p.shr(tmp,capacity,2);p.mask(tmp,tmp,1);p.write(one,tmp,5)
    p.write(z,n,3);p.write(z,b,4);p.halt(one)
    p.mark("source")
    # off=0 schedules only. Otherwise off is one plus the arena cursor.
    p.eq(off,z,"row");p.ne(off,one,"bad");p.set(tmp,64);p.lt(tmp,capacity,"bad")
    p.count(tmp,1);p.ne(tmp,z,"bad")
    p.mark("row");p.eq(i,n,"finish");p.read(kind,at,0);p.set(out,0)
    # module, unit, bool have no path or block.
    p.eq(kind,one,"plain");p.set(tmp,3);p.eq(kind,tmp,"plain");p.set(tmp,6);p.eq(kind,tmp,"plain")
    p.set(tmp,7);p.eq(kind,tmp,"function");p.set(tmp,15);p.eq(kind,tmp,"endfunc")
    p.set(tmp,8);p.eq(kind,tmp,"block");p.set(tmp,9);p.eq(kind,tmp,"block")
    p.ne(state,two,"write")
    p.set(tmp,14);p.eq(kind,tmp,"endblock")
    p.set(tmp,10);p.eq(kind,tmp,"operation")
    # The high byte of a terminator selects the decoder in plan 204.
    for event,decoder in ((11,2),(12,3),(13,1)):
        p.set(tmp,event);p.set(out,decoder<<24);p.eq(kind,tmp,"term")
    p.set(out,0)
    p.jmp("write")
    # Register 15 opts into header materialization. The writable grants
    # contain only the name and two flags, never the arena owner.
    p.mark("plain");p.eq(off,z,"schedule")
    p.eq(kind,one,"module");p.set(tmp,3);p.eq(kind,tmp,"unit")
    p.write(one,one,3);p.jmp("write")
    p.mark("unit");p.write(z,one,3);p.jmp("write")
    p.mark("module");p.inc(tmp,at,-1);p.read(k,tmp,0)
    p.set(tmp,8);p.lt(k,tmp,"bad");p.set(tmp,70);p.lt(tmp,k,"bad")
    p.inc(k,k,-7);p.inc(tmp,at,-2);p.read(tmp,tmp,0);p.inc(tmp,tmp,7)
    p.op(24,a=tmp,b=z,c=k,imm=0x24);p.write(k,z,2);p.jmp("write")
    p.mark("schedule");p.mov(out,kind);p.jmp("write")
    p.mark("function");p.ne(state,z,"bad");p.eq(f,capacity,"bad");p.set(tmp,256);p.rule(out,f,tmp,111)
    p.add(out,out,kind);p.inc(f,f);p.set(state,1);p.set(b,0);p.jmp("write")
    p.mark("endfunc");p.ne(state,one,"bad");p.eq(b,z,"bad");p.set(state,0)
    p.eq(off,z,"write")
    # Each completed function owns a consecutive interval in region 1.
    p.inc(k,f,-1);p.set(tmp,184);p.rule(k,k,tmp,111)
    p.inc(k,k,128);p.op(22,a=k,b=b,imm=5)
    p.inc(k,k,48);p.inc(tmp,off,-1);p.op(22,a=k,b=tmp,imm=5)
    p.add(off,off,b);p.set(tmp,1138);p.lt(tmp,off,"budget");p.jmp("write")
    p.mark("block");p.ne(state,one,"bad");p.set(tmp,255);p.eq(b,tmp,"bad")
    p.set(state,2);p.set(op,0);p.set(tmp,65536);p.rule(out,b,tmp,111);p.inc(b,b);p.jmp("path")
    p.mark("operation");p.set(tmp,256);p.eq(op,tmp,"bad")
    p.set(tmp,16777216);p.rule(out,op,tmp,111);p.inc(op,op)
    p.mark("term");p.inc(k,b,-1);p.set(tmp,65536);p.rule(k,k,tmp,111);p.add(out,out,k)
    p.mark("path");p.inc(k,f,-1);p.set(tmp,256);p.rule(k,k,tmp,111);p.add(out,out,k);p.add(out,out,kind);p.jmp("write")
    p.mark("endblock");p.set(state,1)
    p.mark("write");p.write(at,out,0);p.inc(at,at,3);p.inc(i,i);p.jmp("row")
    p.mark("finish");p.ne(state,z,"bad");p.ne(f,capacity,"bad")
    p.eq(off,z,"done");p.eq(f,z,"done")
    p.inc(off,off,-1);p.set(tmp,117944);p.rule(k,off,tmp,111)
    p.op(16,a=k,imm=1)
    # Replay only the packed event words. Each LET carries a zero-based
    # ordinal, including 255 for the last legal operation.
    p.set(i,0);p.set(at,2);p.set(b,0);p.set(op,0)
    p.mark("replay");p.eq(i,n,"publish");p.read(out,at,0);p.mask(kind,out,255)
    p.set(tmp,8);p.eq(kind,tmp,"open");p.set(tmp,9);p.eq(kind,tmp,"open")
    p.set(tmp,10);p.ne(kind,tmp,"next");p.eq(b,z,"bad")
    p.shr(op,out,24);p.inc(op,op);p.op(22,a=k,b=op,imm=1);p.jmp("next")
    p.mark("open");p.set(tmp,117944);p.rule(k,b,tmp,111);p.inc(k,k,112976);p.inc(b,b)
    p.mark("next");p.inc(at,at,3);p.inc(i,i);p.jmp("replay")
    p.mark("publish");p.ne(b,off,"bad");p.write(z,f,6);p.write(z,off,7)
    p.mark("done");p.halt(one)
    p.mark("budget");p.set(tmp,-1);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def canonical_order_plan():
    # Stable bottom-up merge on byte spans, never on host pointer values.
    # 0 key bytes, 1 triples (offset | length<<32, payload, result),
    # 2 temporary V3 owner with two runs of n indices. The result carries
    # the sorted payload and a high word of 0 duplicate/empty, 1 first,
    # 2 later. Ties keep input order even across an odd final run.
    p=Plan()
    n,width,base,left,right,mid,end,dest,i,j,a,b,x,y,t,z=range(16)
    p.set(z,0);p.set(t,1048576);p.lt(t,n,"bad");p.times3(t,n,x);p.count(x,1);p.ne(t,x,"bad")
    p.eq(n,z,"ok");p.count(end,0);p.add(t,n,n);p.op(16,a=t,imm=2)
    p.set(i,0);p.mark("init");p.times3(a,i,t);p.read(b,a,1)
    p.mask(x,b,0xffffffff);p.shr(y,b,32);p.add(x,x,y);p.lt(end,x,"bad")
    p.inc(a,a);p.read(x,a,1);p.shr(x,x,32);p.ne(x,z,"bad")
    p.write(i,i,2);p.inc(i,i);p.lt(i,n,"init")
    p.set(width,1)
    p.mark("pass");p.lt(width,n,"begin");p.jmp("ordered")
    p.mark("begin");p.set(base,0)
    p.mark("run");p.mov(left,base);p.mov(dest,base);p.add(mid,base,width)
    p.lt(mid,n,"split");p.mov(mid,n)
    p.mark("split");p.mov(right,mid);p.add(end,mid,width);p.lt(end,n,"merge");p.mov(end,n)
    p.mark("merge");p.eq(dest,end,"merged");p.eq(left,mid,"right");p.eq(right,end,"left")
    p.read(i,left,2);p.read(j,right,2)
    for ordinal,offset,limit in ((i,a,x),(j,b,y)):
        p.times3(t,ordinal,offset);p.read(t,t,1);p.mask(offset,t,0xffffffff)
        p.shr(limit,t,32);p.add(limit,offset,limit)
    p.mark("compare");p.eq(a,x,"left");p.eq(b,y,"right")
    p.read(i,a,0);p.read(j,b,0);p.lt(i,j,"left");p.lt(j,i,"right")
    p.inc(a,a);p.inc(b,b);p.jmp("compare")
    p.mark("left");p.read(i,left,2);p.inc(left,left);p.jmp("put")
    p.mark("right");p.read(i,right,2);p.inc(right,right)
    p.mark("put");p.add(t,n,dest);p.write(t,i,2);p.inc(dest,dest);p.jmp("merge")
    p.mark("merged");p.mov(base,end);p.lt(base,n,"run");p.set(i,0)
    p.mark("copy");p.add(t,n,i);p.read(x,t,2);p.write(i,x,2)
    p.inc(i,i);p.lt(i,n,"copy");p.add(width,width,width);p.jmp("pass")
    # Classify adjacent keys once. No comparison callback or duplicated
    # key collection in the host, and no read beyond an empty span.
    p.mark("ordered");p.set(i,0);p.set(mid,0);p.set(end,0)
    p.mark("result");p.read(j,i,2);p.times3(base,j,t);p.read(t,base,1)
    p.mask(left,t,0xffffffff);p.shr(right,t,32);p.set(width,0);p.eq(right,z,"write")
    p.eq(end,z,"first");p.ne(right,end,"later");p.set(a,0)
    p.mark("equal");p.add(x,mid,a);p.add(y,left,a);p.read(x,x,0);p.read(y,y,0)
    p.ne(x,y,"later");p.inc(a,a);p.lt(a,right,"equal");p.jmp("write")
    p.mark("first");p.set(width,1);p.jmp("remember")
    p.mark("later");p.set(width,2)
    p.mark("remember");p.mov(mid,left);p.mov(end,right)
    p.mark("write");p.inc(base,base);p.read(t,base,1);p.rule(t,t,width,24)
    p.times3(dest,i,x);p.inc(dest,dest,2);p.write(dest,t,1);p.inc(i,i);p.lt(i,n,"result")
    p.mark("ok");p.set(t,1);p.halt(t)
    p.mark("bad");p.halt(z)
    return p


def interface_types_plan():
    # Freestanding types are sealed consecutively in region 0. Region 2
    # holds count+1 boundaries. Sort at most ten indices in scratch 3
    # without retaining a pointer into the arena. Region 1 is the API.
    p=Plan()
    length,count,used,i,j,a,b,x,y,t,u,total,cap,extent,z,one=range(16)
    p.set(z,0);p.set(one,1);p.count(count,2);p.set(t,2);p.lt(count,t,"bad")
    p.inc(count,count,-1);p.set(t,10);p.lt(t,count,"bad");p.count(t,3);p.lt(t,count,"bad")
    p.count(extent,0);p.set(t,67108864);p.lt(t,extent,"bad")
    p.count(cap,1);p.inc(t,t);p.lt(t,cap,"bad");p.lt(length,cap,"prefix");p.jmp("bad")
    p.mark("prefix");p.read(t,length,1);p.ne(t,z,"bad");p.read(t,z,2);p.ne(t,z,"bad")
    p.read(t,count,2);p.ne(t,extent,"bad");p.set(i,0);p.set(used,0);p.set(total,0)
    # End-relative digest of a sealed type immediately precedes '"}'.
    p.mark("item");p.read(a,i,2);p.inc(t,i);p.read(b,t,2);p.lt(extent,b,"bad")
    p.inc(t,a,68);p.lt(b,t,"bad");p.inc(t,b,-1);p.read(t,t,0);p.set(u,125);p.ne(t,u,"bad")
    for delta in (-2,-67):
        p.inc(t,b,delta);p.read(t,t,0);p.set(u,34);p.ne(t,u,"bad")
    p.set(j,0)
    p.mark("find");p.eq(j,used,"unique");p.read(t,j,3);p.inc(t,t);p.read(y,t,2)
    p.inc(y,y,-66);p.inc(x,b,-66);p.inc(t,b,-2)
    p.mark("compare");p.read(u,x,0);p.read(extent,y,0);p.lt(u,extent,"unique")
    p.lt(extent,u,"later");p.inc(x,x);p.inc(y,y);p.lt(x,t,"compare");p.jmp("next")
    p.mark("later");p.inc(j,j);p.jmp("find")
    p.mark("unique");p.sub(t,b,a);p.add(total,total,t);p.mov(x,used)
    p.mark("shift");p.eq(x,j,"store");p.inc(y,x,-1);p.read(t,y,3);p.write(x,t,3)
    p.mov(x,y);p.jmp("shift")
    p.mark("store");p.write(j,i,3);p.inc(used,used)
    p.mark("next");p.count(extent,0);p.inc(i,i);p.lt(i,count,"item")
    # Measure the exact result, including commas, before resizing once.
    p.add(total,total,used);p.inc(total,total,-1);p.add(extent,length,total)
    p.set(t,67108864);p.lt(t,extent,"bad");p.lt(extent,cap,"emit")
    p.rule(cap,length,total,23);p.lt(cap,extent,"bad");p.lt(t,cap,"bad")
    p.inc(cap,cap);p.op(16,a=cap,imm=1)
    p.mark("emit");p.set(i,0)
    p.mark("copy");p.read(j,i,3);p.read(a,j,2);p.inc(j,j);p.read(b,j,2)
    p.eq(i,z,"bytes");p.set(t,44);p.write(length,t,1);p.inc(length,length)
    p.mark("bytes");p.sub(t,b,a);p.op(24,a=a,b=length,c=t,imm=0x10);p.add(length,length,t)
    p.inc(i,i);p.lt(i,used,"copy");p.ne(length,extent,"bad")
    p.write(length,z,1);p.inc(length,length);p.halt(length)
    p.mark("bad");p.halt(z)
    return p


def output_edit_plan():
    # len,pos,more,mode (0 reserve, 1 insert, 2..6 seal, 7 discard, 8 fragment), grow permission.
    # Sealing reads a 64-byte digest. Measure the complete member before
    # growth or shifting, then write the field from AILIG's key bank.
    # region0 input span (empty on reserve), region1 destination
    # (fixed writable or adopted owner). Same policy for both modes.
    p=Plan()
    length,pos,more,mode,owned,cap,state,next_,tmp,tail,dest,z,one,sixteen,limit,n=range(16)
    p.set(z,0);p.set(one,1);p.set(sixteen,65536);p.set(limit,67108864)
    p.set(tmp,7);p.eq(mode,tmp,"discard")
    p.count(cap,1);p.lt(limit,length,"bad");p.lt(limit,more,"bad")
    p.inc(tmp,limit);p.lt(tmp,cap,"bad")
    # A fragment has no input span. Position carries its bank index.
    p.set(tmp,8);p.eq(mode,tmp,"fragment_size");p.lt(length,pos,"bad")
    p.eq(mode,z,"policy");p.count(n,0);p.ne(n,more,"bad");p.eq(mode,one,"policy")
    p.set(tmp,6);p.lt(tmp,mode,"bad");p.set(tmp,64);p.ne(more,tmp,"bad")
    p.inc(state,mode,-2);p.set(n,0);p.set(more,65)
    p.mark("key");p.rule(tail,state,n,391);p.eq(tail,z,"measured")
    p.mark("key_byte");p.mask(tmp,tail,255);p.eq(tmp,z,"measured");p.inc(more,more)
    p.shr(tail,tail,8);p.ne(tail,z,"key_byte");p.inc(n,n);p.set(tmp,4);p.lt(n,tmp,"key")
    p.mark("measured");p.set(tmp,65);p.eq(more,tmp,"bad");p.set(tmp,96);p.lt(tmp,more,"bad");p.jmp("policy")
    p.mark("fragment_size");p.ne(more,z,"bad");p.count(tmp,0);p.ne(tmp,z,"bad")
    p.set(tmp,14);p.lt(tmp,pos,"bad");p.set(n,0)
    p.mark("measure_word");p.rule(tail,pos,n,447)
    p.mark("measure_byte");p.mask(tmp,tail,255);p.eq(tmp,z,"sized");p.inc(more,more)
    p.shr(tail,tail,8);p.ne(tail,z,"measure_byte");p.inc(n,n);p.set(tmp,16);p.lt(n,tmp,"measure_word")
    p.mark("sized");p.eq(more,z,"bad")
    p.mark("policy");p.rule(state,cap,sixteen,111);p.rule(state,state,sixteen,111);p.add(state,state,length)
    p.rule(state,state,more,215);p.set(tmp,-1);p.eq(state,tmp,"bad");p.mask(next_,state,0xffffffff)
    p.shr(state,state,32);p.eq(state,z,"edit");p.eq(owned,z,"bad")
    p.rule(cap,length,more,23);p.lt(cap,next_,"bad");p.lt(limit,cap,"bad")
    p.inc(cap,cap);p.op(16,a=cap,imm=1)
    p.mark("edit");p.eq(mode,z,"done");p.set(tmp,8);p.ne(mode,tmp,"insert")
    p.set(n,0)
    p.mark("fragment_word");p.rule(tail,pos,n,447)
    p.mark("fragment_byte");p.mask(tmp,tail,255);p.eq(tmp,z,"bad");p.write(length,tmp,1)
    p.inc(length,length);p.eq(length,next_,"terminate");p.shr(tail,tail,8)
    p.ne(tail,z,"fragment_byte");p.inc(n,n);p.jmp("fragment_word")
    p.mark("insert");p.sub(tail,length,pos);p.add(dest,pos,more)
    p.op(24,a=pos,b=dest,c=tail,imm=0x11)
    p.eq(mode,one,"copy")
    p.inc(state,mode,-2);p.set(n,0)
    p.mark("field");p.rule(tail,state,n,391);p.eq(tail,z,"digest")
    p.mark("field_byte");p.mask(tmp,tail,255);p.eq(tmp,z,"digest")
    p.write(pos,tmp,1);p.inc(pos,pos);p.shr(tail,tail,8);p.ne(tail,z,"field_byte")
    p.inc(n,n);p.set(tmp,4);p.lt(n,tmp,"field")
    p.mark("digest");p.set(more,64);p.inc(tmp,dest,-1);p.set(tail,34);p.write(tmp,tail,1)
    p.mark("copy");p.op(24,a=z,b=pos,c=more,imm=0x10)
    p.mark("terminate");p.write(next_,z,1)
    p.mark("done");p.inc(next_,next_);p.halt(next_)
    # Disposal is independent of the last committed length. A failed
    # append can leave an adopted owner with only a partial payload.
    p.mark("discard");p.ne(owned,one,"bad");p.ne(more,z,"bad");p.ne(pos,z,"bad")
    p.count(n,0);p.ne(n,z,"bad");p.op(16,a=z,imm=1);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def json_text_plan():
    # Original source, packed native node words, writable string arena.
    # Copy source once; verify metadata and terminate strings in place,
    # without converting offsets into pointers or exposing partial index.
    p=Plan()
    n,pos,i,at,begin,text,width,span,ordinal,end,tmp,byte,z,one,quote,size=range(16)
    # initial[2] is owned-arena flag; i is reset after resizing.
    p.set(z,0);p.set(one,1);p.set(quote,34);p.set(at,0)
    p.count(size,0);p.eq(i,z,"extent");p.op(16,a=size,imm=2)
    p.mark("extent");p.set(i,0);p.count(tmp,2);p.ne(size,tmp,"bad");p.lt(size,pos,"bad")
    p.op(24,a=z,b=z,c=size,imm=0x20)
    p.mark("node");p.eq(i,n,"done")
    p.read(begin,at,1);p.inc(at,at);p.read(text,at,1);p.inc(at,at)
    p.read(width,at,1);p.inc(at,at);p.read(span,at,1);p.inc(at,at,2)
    p.read(ordinal,at,1);p.inc(at,at)
    p.lt(begin,pos,"width");p.jmp("bad")
    p.mark("width");p.eq(width,z,"bad");p.sub(tmp,pos,begin);p.lt(tmp,width,"bad")
    p.eq(span,z,"bad");p.sub(tmp,n,i);p.lt(tmp,span,"bad")
    p.inc(tmp,i);p.ne(tmp,ordinal,"bad");p.eq(text,z,"next")
    p.inc(tmp,begin);p.ne(tmp,text,"bad");p.set(tmp,2);p.lt(width,tmp,"bad")
    p.read(byte,begin,0);p.ne(byte,quote,"bad")
    p.add(end,begin,width);p.inc(end,end,-1);p.read(byte,end,0);p.ne(byte,quote,"bad")
    p.write(end,z,2)
    p.mark("next");p.inc(i,i);p.jmp("node")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def memory_source_schedule():
    # In-place row requests, no C operation counter or parser state.
    # Return count+1 only after exactly one entry and one return.
    p=Plan()
    n,i,at,event,state,ops,out,tmp,z,one,two,limit,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(i,0);p.set(at,2);p.set(state,0);p.set(ops,0);p.set(limit,256)
    p.mark("row");p.eq(i,n,"done");p.read(event,at,0);p.set(out,0)
    p.eq(state,two,"write")
    p.eq(state,one,"body")
    p.set(tmp,8);p.eq(event,tmp,"entry")
    p.lt(event,one,"write");p.set(tmp,6);p.lt(event,tmp,"plain");p.jmp("write")
    p.mark("entry");p.set(state,1);p.jmp("plain")
    p.mark("body");p.set(tmp,10);p.eq(event,tmp,"op");p.set(tmp,13);p.eq(event,tmp,"ret");p.jmp("bad")
    p.mark("op");p.eq(ops,limit,"bad");p.rule(out,ops,limit,111);p.add(out,out,event);p.inc(ops,ops);p.jmp("write")
    p.mark("ret");p.set(state,2)
    p.mark("plain");p.mov(out,event)
    p.mark("write");p.write(at,out,0);p.inc(at,at,3);p.inc(i,i);p.jmp("row")
    p.mark("done");p.ne(state,two,"bad");p.inc(ops,ops);p.halt(ops)
    p.mark("bad");p.halt(z)
    return p


def memory_entry_plan():
    # Region 0: canonical entry row; region 1: private memory descriptor.
    p=Plan()
    params,parameter,width,third,n,pos,idx,dest,k,byte,tmp,z,one,tag,scalar,unused=range(16)
    p.count(n,0);p.set(z,0);p.set(one,1);p.set(pos,0);p.set(idx,0)
    def lit(s):
        for j in range(0,len(s),4):
            chunk=s[j:j+4];p.set(tmp,len(chunk));p.prefix(byte,pos,tmp,0)
            p.set(tmp,int.from_bytes(chunk,"little"));p.ne(byte,tmp,"bad");p.inc(pos,pos,len(chunk))
    lit(b"block entry = [")
    p.mark("param");lit(b'{"name":"')
    p.set(tmp,64);p.rule(dest,idx,tmp,111);p.add(dest,dest,params);p.set(k,0)
    p.mark("name");p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(tmp,34);p.eq(byte,tmp,"name_end")
    p.set(tmp,63);p.eq(k,tmp,"bad");p.eq(byte,z,"bad");p.write(dest,byte,1)
    p.inc(pos,pos);p.inc(dest,dest);p.inc(k,k);p.jmp("name")
    p.mark("name_end");p.eq(k,z,"bad");p.write(dest,z,1);lit(b'","type":"')
    # Exact scalar and reference spelling including closing quote.
    p.set(tmp,4);p.prefix(byte,pos,tmp,0)
    for i,(word,target) in enumerate(((b'ref"',"ref"),(b'buf"',"buf"),(b'span',"span"),(b'u64"',"u64"),(b'u32"',"u32"))):
        p.set(tmp,int.from_bytes(word,"little"));p.eq(byte,tmp,target)
    p.set(tmp,3);p.prefix(byte,pos,tmp,0);p.set(tmp,int.from_bytes(b'u8"',"little"));p.eq(byte,tmp,"u8");p.jmp("bad")
    p.mark("ref");p.set(tag,2);p.set(scalar,0);p.inc(pos,pos,4);p.jmp("typed")
    p.mark("buf");p.set(tag,5);p.set(scalar,0);p.inc(pos,pos,4);p.jmp("typed")
    p.mark("span");p.set(tag,5);p.set(scalar,0);p.inc(pos,pos,4);lit(b'"');p.jmp("typed")
    p.mark("u64");p.set(tag,1);p.set(scalar,8);p.inc(pos,pos,4);p.jmp("typed")
    p.mark("u32");p.set(tag,0);p.set(scalar,4);p.inc(pos,pos,4);p.jmp("typed")
    p.mark("u8");p.set(tag,0);p.set(scalar,1);p.inc(pos,pos,3)
    p.mark("typed");lit(b"}");p.eq(idx,z,"first");p.eq(idx,one,"second")
    p.set(tmp,8);p.ne(scalar,tmp,"bad");p.op(22,a=third,b=one,imm=1);p.jmp("finish")
    p.mark("first");p.eq(tag,z,"bad");p.op(22,a=parameter,b=tag,imm=1);lit(b",");p.inc(idx,idx);p.jmp("param")
    p.mark("second");p.eq(scalar,z,"bad");p.op(22,a=width,b=scalar,imm=1);p.op(22,a=third,b=z,imm=1)
    p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(tmp,44);p.ne(byte,tmp,"finish")
    p.inc(pos,pos);p.inc(idx,idx);p.jmp("param")
    p.mark("finish");lit(b"]");p.ne(pos,n,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def record_signature_plan():
    # Region 0: signature row; region 1: zeroed projection descriptor.
    # ABI offsets are supplied by the adapter, never addresses.
    p=Plan()
    param,base,out,co,oc,stride,n,pos,idx,dest,k,byte,tmp,phase,z,one=range(16)
    p.count(n,0);p.set(z,0);p.set(one,1);p.set(pos,0);p.set(phase,0)
    def literal(s):
        for j in range(0,len(s),4):
            chunk=s[j:j+4];p.set(tmp,len(chunk));p.prefix(byte,pos,tmp,0)
            p.set(tmp,int.from_bytes(chunk,"little"));p.ne(byte,tmp,"bad");p.inc(pos,pos,len(chunk))
    def copy(label,stop,maxlen):
        p.set(k,0);p.mark(label);p.eq(pos,n,"bad");p.read(byte,pos,0)
        p.set(tmp,stop);p.eq(byte,tmp,label+"_end")
        p.set(tmp,maxlen);p.eq(k,tmp,"bad");p.eq(byte,z,"bad")
        p.write(dest,byte,1);p.inc(dest,dest);p.inc(pos,pos);p.inc(k,k);p.jmp(label)
        p.mark(label+"_end");p.eq(k,z,"bad");p.write(dest,z,1);p.inc(pos,pos)
    literal(b"export fn main(");p.mov(dest,param);copy("param",58,31);literal(b"record<")
    p.mark("layout");p.set(idx,0)
    p.mark("field");p.set(tmp,8);p.eq(idx,tmp,"bad")
    p.rule(dest,idx,stride,111);p.add(dest,dest,base);copy("name",58,31)
    p.rule(dest,idx,stride,111);p.add(dest,dest,base);p.inc(dest,dest,32);p.set(k,0)
    p.mark("type");p.eq(pos,n,"bad");p.read(byte,pos,0)
    p.set(tmp,44);p.eq(byte,tmp,"finish");p.set(tmp,62);p.eq(byte,tmp,"finish")
    p.set(tmp,7);p.eq(k,tmp,"bad");p.eq(byte,z,"bad")
    p.write(dest,byte,1);p.inc(dest,dest);p.inc(pos,pos);p.inc(k,k);p.jmp("type")
    p.mark("finish");p.eq(k,z,"bad");p.write(dest,z,1);p.inc(pos,pos);p.inc(idx,idx)
    p.set(tmp,44);p.eq(byte,tmp,"field")
    p.op(22,a=co,b=idx,imm=1);p.eq(phase,one,"end")
    literal(b") -> record<");p.mov(base,out);p.mov(co,oc);p.set(phase,1);p.jmp("layout")
    p.mark("end");p.ne(pos,n,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def record_values_plan():
    # Region 0: normalized source; 1: row triples; 2: projection.
    # Explicit ABI layout is checked by the native adapter.
    p=Plan()
    count,incount,outcount,row,pos,end,dest,k,byte,tmp,idx,base,stop,z,one,limit=range(16)
    p.set(z,0);p.set(one,1);p.set(tmp,800);p.op(19,d=incount,a=tmp,imm=2)
    p.set(tmp,1484);p.op(19,d=outcount,a=tmp,imm=2)
    p.eq(incount,z,"bad");p.eq(outcount,z,"bad");p.set(tmp,8);p.lt(tmp,incount,"bad");p.lt(tmp,outcount,"bad")
    def load_row():
        label="row_ok"+str(len(p.code));p.lt(row,count,label);p.jmp("bad");p.mark(label)
        p.times3(tmp,row,byte);p.read(pos,tmp,1);p.inc(tmp,tmp);p.read(end,tmp,1);p.add(end,end,pos)
    def literal(s):
        for j in range(0,len(s),4):
            chunk=s[j:j+4];p.sub(tmp,end,pos);p.set(byte,len(chunk));p.lt(tmp,byte,"bad")
            p.prefix(tmp,pos,byte,0);p.set(byte,int.from_bytes(chunk,"little"));p.ne(tmp,byte,"bad");p.inc(pos,pos,len(chunk))
    def copy(label,terminator,maxlen,at_end=False):
        p.set(k,0);p.set(limit,maxlen);p.mark(label)
        p.eq(pos,end,label+"_end" if at_end else "bad");p.read(byte,pos,0)
        if terminator is not None:
            p.set(tmp,terminator);p.eq(byte,tmp,label+"_end")
        p.eq(k,limit,"bad");p.eq(byte,z,"bad");p.write(dest,byte,2)
        p.inc(dest,dest);p.inc(k,k);p.inc(pos,pos);p.jmp(label)
        p.mark(label+"_end");p.eq(k,z,"bad");p.write(dest,z,2)
    p.set(row,1);load_row();literal(b"module ");p.set(dest,0);copy("module",None,63,True)
    p.set(row,5);p.set(idx,0);p.set(base,168)
    p.mark("value_row");load_row();literal(b"    let ");p.mov(dest,base);copy("value",58,31)
    p.inc(idx,idx);p.inc(row,row);p.inc(base,base,84);p.lt(idx,incount,"value_row")
    load_row();literal(b"    let ");p.set(dest,96);copy("result",58,31)
    # Find the bounded record.make marker, then copy exactly out.count values.
    p.mark("find");p.sub(tmp,end,pos);p.set(byte,15);p.lt(tmp,byte,"bad")
    for j in range(0,15,4):
        chunk=b" = record.make "[j:j+4]
        p.inc(tmp,pos,j);p.set(byte,len(chunk));p.prefix(tmp,tmp,byte,0)
        p.set(byte,int.from_bytes(chunk,"little"));p.ne(tmp,byte,"next")
    p.inc(pos,pos,15);p.set(idx,0);p.set(base,852);p.jmp("argument")
    p.mark("next");p.inc(pos,pos);p.jmp("find")
    p.mark("argument");p.mov(dest,base);copy("arg",32,31,True)
    p.inc(idx,idx);p.eq(idx,outcount,"final");p.eq(pos,end,"bad");p.inc(pos,pos);p.inc(base,base,84);p.jmp("argument")
    p.mark("final");p.ne(pos,end,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_item_plan():
    # Packed immutable native node triples (three u64 words per node).
    # Return relative index+1, never a pointer. Validate all visited spans.
    p=Plan()
    wanted,span,count,i,at,step,tmp,total,z,one,three,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(three,3);p.count(total,0)
    p.read(span,one,0);p.shr(span,span,32);p.set(tmp,2);p.read(count,tmp,0);p.mask(count,count,0xffffffff)
    p.eq(span,z,"bad");p.times3(tmp,span,at);p.ne(tmp,total,"bad")
    p.lt(wanted,count,"start");p.jmp("bad")
    p.mark("start");p.set(i,1)
    p.mark("node");p.lt(i,span,"read");p.jmp("bad")
    p.mark("read");p.times3(at,i,tmp);p.inc(at,at);p.read(step,at,0);p.shr(step,step,32)
    p.eq(step,z,"bad");p.sub(tmp,span,i);p.lt(tmp,step,"bad")
    p.eq(wanted,z,"done");p.inc(wanted,wanted,-1);p.add(i,i,step);p.jmp("node")
    p.mark("done");p.inc(i,i);p.halt(i)
    p.mark("bad");p.halt(z)
    return p


def memory_buffer_plan():
    # Bounded source type row, direct byte flag and length in descriptor.
    p=Plan()
    bytesoff,lenoff,n,pos,byteflag,length,seen,k,byte,tmp,other,z,one,ten,limit,spare=range(16)
    p.count(n,0);p.set(pos,0);p.set(z,0);p.set(one,1);p.set(ten,10);p.set(limit,2147483647)
    p.set(byteflag,0);p.set(length,0);p.set(seen,0)
    p.mark("scan");p.eq(pos,n,"finish");p.read(byte,pos,0);p.set(tmp,34);p.ne(byte,tmp,"next")
    def pattern(s,miss):
        p.sub(tmp,n,pos);p.set(other,len(s));p.lt(tmp,other,miss)
        for j in range(0,len(s),4):
            chunk=s[j:j+4];p.inc(tmp,pos,j);p.set(other,len(chunk));p.prefix(byte,tmp,other,0)
            p.set(other,int.from_bytes(chunk,"little"));p.ne(byte,other,miss)
    pattern(b'"name":"u8"',"length");p.set(byteflag,1);p.jmp("next")
    p.mark("length");pattern(b'"length":',"next");p.ne(seen,z,"bad");p.inc(pos,pos,9);p.set(k,0)
    p.mark("digit");p.eq(pos,n,"digit_end");p.read(byte,pos,0);p.set(tmp,48);p.lt(byte,tmp,"digit_end")
    p.set(tmp,57);p.lt(tmp,byte,"digit_end");p.set(tmp,48);p.sub(byte,byte,tmp)
    p.rule(length,length,ten,111);p.add(length,length,byte);p.lt(limit,length,"bad")
    p.inc(k,k);p.set(tmp,20);p.lt(tmp,k,"bad");p.inc(pos,pos);p.jmp("digit")
    p.mark("digit_end");p.eq(k,z,"bad");p.eq(length,z,"bad");p.set(seen,1);p.jmp("scan")
    p.mark("next");p.inc(pos,pos);p.jmp("scan")
    p.mark("finish");p.ne(seen,one,"bad");p.op(22,a=bytesoff,b=byteflag,imm=1);p.op(22,a=lenoff,b=length,imm=1);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def record_descriptor_plan():
    # Direct record layout on the private projection ABI, no metadata
    # staging arrays. Input layout must be computed before output.
    p=Plan()
    base,n,i,at,state,width,source,j,a,b,k,byte,tmp,z,one,limit=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,8);p.set(tmp,128);p.eq(base,tmp,"base_ok")
    p.set(tmp,812);p.ne(base,tmp,"bad")
    p.mark("base_ok");p.inc(tmp,base,672);p.op(19,d=n,a=tmp,imm=0)
    p.eq(n,z,"bad");p.lt(limit,n,"bad");p.set(i,0);p.mov(at,base);p.set(state,0)
    def name(label,offset):
        p.inc(a,at,offset);p.set(j,0);p.mark(label)
        p.set(tmp,32);p.eq(j,tmp,"bad");p.read(byte,a,0);p.eq(byte,z,label+"_end")
        p.set(tmp,46);p.eq(byte,tmp,"bad");p.set(tmp,45);p.eq(byte,tmp,"bad")
        p.rule(tmp,byte,j,144);p.ne(tmp,one,"bad");p.inc(j,j);p.inc(a,a);p.jmp(label)
        p.mark(label+"_end");p.eq(j,z,"bad")
    p.mark("field");p.eq(i,n,"finish");name("name",0);name("value",40)
    p.eq(i,z,"width");p.inc(a,at,-84);p.pair(tmp,a,at,151,0,0);p.mask(tmp,tmp,255);p.ne(tmp,one,"bad")
    p.mark("width");p.inc(a,at,32);p.prefix(tmp,a,limit,0);p.rule(width,tmp,z,115)
    p.eq(width,z,"bad");p.lt(limit,width,"bad");p.inc(a,at,72);p.op(22,a=a,b=width,imm=0);p.mov(source,width)
    p.inc(b,at,40);p.set(tmp,812);p.eq(base,tmp,"output")
    # Input values cannot match result or any preceding input value.
    p.set(a,96);p.pair(tmp,a,b,199,0,0);p.mask(tmp,tmp,255);p.eq(tmp,one,"bad")
    p.set(j,0);p.set(a,168)
    p.mark("duplicates");p.eq(j,i,"layout");p.pair(tmp,a,b,199,0,0);p.mask(tmp,tmp,255);p.eq(tmp,one,"bad")
    p.inc(a,a,84);p.inc(j,j);p.jmp("duplicates")
    # Output value must resolve to an input value. Record source index/width.
    p.mark("output");p.set(tmp,800);p.op(19,d=k,a=tmp,imm=0);p.eq(k,z,"bad");p.lt(limit,k,"bad")
    p.set(j,0);p.set(a,168)
    p.mark("lookup");p.eq(j,k,"bad");p.pair(tmp,a,b,199,0,0);p.mask(tmp,tmp,255);p.eq(tmp,one,"found")
    p.inc(j,j);p.inc(a,a,84);p.jmp("lookup")
    p.mark("found");p.inc(tmp,a,32);p.op(19,d=source,a=tmp,imm=0);p.eq(source,z,"bad");p.lt(limit,source,"bad")
    p.inc(tmp,at,80);p.op(22,a=tmp,b=j,imm=0)
    p.mark("layout");p.set(tmp,256);p.rule(tmp,source,tmp,111);p.add(tmp,tmp,width);p.rule(tmp,tmp,state,113)
    p.set(k,-1);p.eq(tmp,k,"bad");p.mask(k,tmp,255);p.inc(a,at,76);p.op(22,a=a,b=k,imm=0)
    p.shr(state,tmp,8);p.inc(i,i);p.inc(at,at,84);p.jmp("field")
    p.mark("finish");p.shr(a,state,8);p.mask(b,state,255);p.rule(b,a,b,114)
    p.eq(b,z,"bad");p.set(tmp,64);p.lt(tmp,b,"bad");p.inc(tmp,base,676);p.op(22,a=tmp,b=b,imm=0)
    p.inc(tmp,tmp,4);p.op(22,a=tmp,b=a,imm=0);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def identifier_plan():
    # Exact byte grant, mode 0 general identifier, mode 1 local name.
    p=Plan()
    mode,n,i,byte,tmp,z,one,*_=range(16)
    p.set(z,0);p.set(one,1);p.count(n,0);p.eq(n,z,"bad");p.lt(one,mode,"bad");p.set(i,0)
    p.mark("byte");p.eq(i,n,"done");p.read(byte,i,0);p.rule(tmp,byte,i,145);p.ne(tmp,one,"bad")
    p.eq(mode,z,"next");p.set(tmp,46);p.eq(byte,tmp,"bad");p.set(tmp,45);p.eq(byte,tmp,"bad")
    p.mark("next");p.inc(i,i);p.jmp("byte")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def format_schedule_plan():
    # Region 0: exact format bytes; 1: request triples [format, start, len].
    # A zero format means literal. All other requests are decoded by rule 367.
    p=Plan()
    n,pos,start,out,byte,tmp,key,ninth,fmt,k,kind,z,one,eight,cap,unused=range(16)
    p.count(n,0);p.count(cap,1);p.set(z,0);p.set(one,1);p.set(eight,8)
    p.set(pos,0);p.set(start,0);p.set(out,0)
    def literal(label):
        p.eq(start,pos,label);p.sub(tmp,pos,start)
        p.write(out,z,1);p.inc(out,out);p.write(out,start,1);p.inc(out,out);p.write(out,tmp,1);p.inc(out,out)
        p.mark(label)
    p.mark("scan");p.eq(pos,n,"finish");p.read(byte,pos,0);p.set(tmp,37);p.ne(byte,tmp,"next")
    literal("format");p.inc(pos,pos);p.eq(pos,n,"bad")
    p.prefix(key,pos,eight,0);p.set(ninth,0);p.inc(tmp,pos,8);p.lt(tmp,n,"ninth");p.jmp("decode")
    p.mark("ninth");p.read(ninth,tmp,0)
    p.mark("decode");p.rule(fmt,key,ninth,367);p.eq(fmt,z,"bad");p.mask(k,fmt,255);p.eq(k,z,"bad")
    p.sub(tmp,n,pos);p.lt(tmp,k,"bad");p.shr(kind,fmt,8);p.mask(kind,kind,255)
    p.eq(kind,z,"bad");p.set(tmp,5);p.lt(tmp,kind,"bad")
    p.write(out,fmt,1);p.inc(out,out);p.write(out,z,1);p.inc(out,out);p.write(out,z,1);p.inc(out,out)
    p.add(pos,pos,k);p.mov(start,pos);p.jmp("scan")
    p.mark("next");p.inc(pos,pos);p.jmp("scan")
    p.mark("finish");literal("done");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def text_bank_plan():
    # Input bank action, template id. Region 0 writable char buffer.
    # Word bank selection is an effect binding to module actions 471/511/727.
    p=Plan()
    bank,id_,cap,pos,index,word,j,byte,tmp,z,one,eight,*_=range(16)
    p.count(cap,0);p.set(z,0);p.set(one,1);p.set(eight,8)
    p.eq(cap,z,"bad");p.inc(cap,cap,-1);p.set(pos,0);p.set(index,0)
    p.mark("group");p.eq(pos,cap,"end");p.op(9,word,bank,id_,index,147);p.set(j,0)
    p.mark("byte");p.mask(byte,word,255);p.eq(byte,z,"end");p.eq(pos,cap,"bad")
    p.write(pos,byte,0);p.inc(pos,pos);p.shr(word,word,8);p.inc(j,j);p.lt(j,eight,"byte")
    p.inc(index,index);p.jmp("group")
    p.mark("end");p.eq(pos,z,"bad");p.write(pos,z,0);p.inc(pos,pos);p.halt(pos)
    p.mark("bad");p.halt(z)
    return p


def number_text_plan():
    # Input unsigned value, base, minimum width; region 0 writable bytes.
    # Module rules select groups; AILIG schedules reverse group emission.
    p=Plan()
    n,base,width,mode,g0,g1,g2,idx,pos,word,byte,tmp,z,one,cap,unused=range(16)
    p.set(z,0);p.set(one,1);p.count(cap,0);p.set(pos,0)
    p.set(tmp,8);p.lt(tmp,width,"bad");p.set(tmp,10);p.eq(base,tmp,"base_ok")
    p.set(tmp,16);p.ne(base,tmp,"bad")
    p.mark("base_ok");p.set(tmp,256);p.rule(mode,width,tmp,111);p.add(mode,mode,base)
    p.rule(g0,n,mode,335);p.rule(n,n,base,343);p.eq(n,z,"low")
    p.rule(g1,n,base,335);p.rule(n,n,base,343);p.eq(n,z,"middle")
    p.rule(g2,n,base,335);p.rule(n,n,base,343);p.ne(n,z,"bad");p.set(idx,2);p.mov(word,g2);p.jmp("emit")
    p.mark("middle");p.set(idx,1);p.mov(word,g1);p.jmp("emit")
    p.mark("low");p.set(idx,0);p.mov(word,g0)
    p.mark("emit");p.mask(byte,word,255);p.eq(byte,z,"group_end");p.lt(pos,cap,"write");p.jmp("bad")
    p.mark("write");p.write(pos,byte,0);p.inc(pos,pos);p.shr(word,word,8);p.jmp("emit")
    p.mark("group_end");p.eq(idx,z,"done");p.eq(idx,one,"low")
    p.jmp("middle")
    p.mark("done");p.eq(pos,z,"bad");p.inc(pos,pos);p.halt(pos)
    p.mark("bad");p.halt(z)
    return p


def format_append_plan():
    # Exact bytes and fixed destination grant. Keep snprintf logical
    # length even beyond capacity; only the admitted prefix is written.
    p=Plan()
    length,cap,n,state,next_,copy,tmp,z,one,scale,*_=range(16)
    p.count(cap,1);p.count(n,0);p.set(z,0);p.set(one,1)
    p.set(tmp,0xffffffff);p.lt(tmp,cap,"bad");p.lt(tmp,length,"bad")
    p.rule(state,length,cap,24);p.rule(next_,state,n,527)
    p.set(tmp,-1);p.eq(next_,tmp,"bad");p.shr(copy,next_,32);p.mask(next_,next_,0xffffffff)
    p.eq(copy,z,"done");p.op(24,a=z,b=length,c=copy,imm=0x10)
    p.mark("done");p.inc(next_,next_);p.halt(next_)
    p.mark("bad");p.halt(z)
    return p


def format_bind_plan():
    # Region 0: exact argument lengths; 1: packed [offset,length] spans.
    p=Plan()
    count,i,total,n,cap,limit,remain,j,z,tmp,*_=range(16)
    p.count(count,0);p.count(cap,1);p.add(tmp,count,count)
    p.set(z,0);p.ne(cap,tmp,"bad");p.set(limit,134217728)
    p.set(i,0);p.set(j,0);p.set(total,0)
    p.mark("loop");p.eq(i,count,"done");p.read(n,i,0)
    p.sub(remain,limit,total);p.lt(remain,n,"bad")
    p.write(j,total,1);p.inc(j,j);p.write(j,n,1);p.inc(j,j)
    p.add(total,total,n);p.inc(i,i);p.jmp("loop")
    p.mark("done");p.inc(total,total);p.halt(total)
    p.mark("bad");p.halt(z)
    return p


def format_join_plan():
    # Grants: schedule, format, packed argument bytes, [offset,length]
    # spans, fixed output, dummy owner. Return logical length+1.
    p=Plan()
    end,i,j,length,cap,request,kind,at,n,bound,copy,tmp,z,one,limit,remain=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,2147483647)
    p.count(end,0);p.count(cap,4);p.set(i,0);p.set(j,0);p.set(length,0)
    p.mark("loop");p.eq(i,end,"finish");p.sub(tmp,end,i);p.set(kind,3);p.lt(tmp,kind,"bad")
    p.read(request,i,0);p.inc(i,i);p.eq(request,z,"literal")
    p.shr(kind,request,8);p.mask(kind,kind,255);p.eq(kind,z,"bad")
    p.set(tmp,5);p.lt(tmp,kind,"bad");p.inc(i,i,2);p.eq(kind,one,"percent")
    p.count(bound,3);p.sub(tmp,bound,j);p.set(kind,2);p.lt(tmp,kind,"bad")
    p.read(at,j,3);p.inc(j,j);p.read(n,j,3);p.inc(j,j)
    p.count(bound,2);p.jmp("span")
    p.mark("literal");p.read(at,i,0);p.inc(i,i);p.read(n,i,0);p.inc(i,i)
    p.count(bound,1);p.set(kind,0)
    p.mark("span");p.lt(bound,at,"bad");p.sub(tmp,bound,at);p.lt(tmp,n,"bad")
    p.jmp("clip")
    p.mark("percent");p.set(n,1)
    p.mark("clip");p.sub(remain,limit,length);p.lt(remain,n,"bad")
    p.eq(cap,z,"advance");p.inc(remain,cap,-1);p.lt(length,remain,"available");p.jmp("advance")
    p.mark("available");p.sub(remain,remain,length);p.mov(copy,n)
    p.lt(remain,copy,"truncate");p.jmp("copy")
    p.mark("truncate");p.mov(copy,remain)
    p.mark("copy");p.eq(copy,z,"advance");p.eq(kind,z,"copy_literal");p.eq(kind,one,"copy_percent")
    p.op(24,a=at,b=length,c=copy,imm=0x42);p.jmp("advance")
    p.mark("copy_literal");p.op(24,a=at,b=length,c=copy,imm=0x41);p.jmp("advance")
    p.mark("copy_percent");p.set(tmp,37);p.write(length,tmp,4)
    p.mark("advance");p.add(length,length,n);p.jmp("loop")
    p.mark("finish");p.count(tmp,3);p.ne(j,tmp,"bad");p.eq(cap,z,"done")
    p.inc(remain,cap,-1);p.lt(length,remain,"terminate_short");p.write(remain,z,4);p.jmp("done")
    p.mark("terminate_short");p.write(length,z,4)
    p.mark("done");p.inc(length,length);p.halt(length)
    p.mark("bad");p.halt(z)
    return p


def format_owned_append_plan():
    # Same four input grants as format_join_plan; region 4 is either
    # a fixed writable buffer or a V5 adopted byte owner. First validate
    # the complete schedule and calculate final length, then grow once
    # if allowed and replay the verified schedule into the destination.
    p=Plan()
    start,grow,end,i,j,length,mode,kind,at,n,bound,tmp,total,z,one,limit=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,67108864)
    p.lt(limit,start,"bad");p.lt(one,grow,"bad")
    p.count(bound,4);p.inc(tmp,limit);p.lt(tmp,bound,"bad")
    p.count(end,0);p.set(mode,0)
    p.mark("restart");p.set(i,0);p.set(j,0);p.mov(length,start)
    p.mark("loop");p.eq(i,end,"finish");p.sub(tmp,end,i);p.set(kind,3);p.lt(tmp,kind,"bad")
    p.read(tmp,i,0);p.inc(i,i);p.eq(tmp,z,"literal")
    p.shr(kind,tmp,8);p.mask(kind,kind,255);p.eq(kind,z,"bad")
    p.set(tmp,5);p.lt(tmp,kind,"bad");p.inc(i,i,2);p.eq(kind,one,"percent")
    p.count(bound,3);p.sub(tmp,bound,j);p.set(kind,2);p.lt(tmp,kind,"bad")
    p.read(at,j,3);p.inc(j,j);p.read(n,j,3);p.inc(j,j)
    p.count(bound,2);p.jmp("span")
    p.mark("literal");p.read(at,i,0);p.inc(i,i);p.read(n,i,0);p.inc(i,i)
    p.count(bound,1);p.set(kind,0)
    p.mark("span");p.lt(bound,at,"bad");p.sub(tmp,bound,at);p.lt(tmp,n,"bad")
    p.jmp("length")
    p.mark("percent");p.set(n,1)
    p.mark("length");p.sub(tmp,limit,length);p.lt(tmp,n,"bad")
    p.eq(mode,z,"advance");p.eq(n,z,"advance")
    p.eq(kind,z,"copy_literal");p.eq(kind,one,"copy_percent")
    p.op(24,a=at,b=length,c=n,imm=0x42);p.jmp("advance")
    p.mark("copy_literal");p.op(24,a=at,b=length,c=n,imm=0x41);p.jmp("advance")
    p.mark("copy_percent");p.set(tmp,37);p.write(length,tmp,4)
    p.mark("advance");p.add(length,length,n);p.jmp("loop")
    p.mark("finish");p.count(tmp,3);p.ne(j,tmp,"bad");p.ne(mode,z,"commit")
    p.mov(total,length);p.sub(n,length,start);p.count(bound,4)
    p.rule(tmp,start,bound,24);p.rule(tmp,tmp,n,215);p.set(at,-1);p.eq(tmp,at,"bad")
    p.mask(at,tmp,0xffffffff);p.ne(at,total,"bad")
    p.shr(tmp,tmp,32);p.eq(tmp,z,"replay");p.eq(grow,z,"bad")
    p.rule(bound,start,n,23);p.lt(bound,total,"bad");p.lt(limit,bound,"bad")
    p.inc(bound,bound);p.op(16,a=bound,imm=4)
    p.mark("replay");p.set(mode,1);p.jmp("restart")
    p.mark("commit");p.ne(length,total,"bad");p.write(length,z,4)
    p.inc(length,length);p.halt(length)
    p.mark("bad");p.halt(z)
    return p


def format_typed_requests_plan():
    # Region 0: template schedule; region 1: descriptor tags only.
    # Region 2: [request, value index, precision index (or -1)].
    # No pointer enters the machine. Require exact consumption, including
    # the two descriptors of %.*s, before the adapter applies effects.
    p=Plan()
    end,argc,i,arg,out,request,kind,tag,precision,tmp,z,one,two,three,five,none=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(three,3);p.set(five,5);p.set(none,-1)
    p.count(end,0);p.count(argc,1);p.set(i,0);p.set(arg,0);p.set(out,0)
    p.mark("loop");p.eq(i,end,"done");p.sub(tmp,end,i);p.lt(tmp,three,"bad")
    p.read(request,i,0);p.inc(i,i,3);p.eq(request,z,"loop")
    p.shr(kind,request,8);p.mask(kind,kind,255);p.eq(kind,z,"bad");p.lt(five,kind,"bad")
    p.eq(kind,one,"loop");p.mov(precision,none)
    p.eq(kind,three,"prec");p.jmp("value")
    p.mark("prec");p.eq(arg,argc,"bad");p.read(tag,arg,1);p.ne(tag,two,"bad")
    p.mov(precision,arg);p.inc(arg,arg)
    p.mark("value");p.eq(arg,argc,"bad");p.read(tag,arg,1)
    p.lt(three,kind,"number");p.ne(tag,one,"bad");p.jmp("emit")
    p.mark("number");p.ne(tag,two,"bad")
    p.mark("emit");p.write(out,request,2);p.inc(out,out);p.write(out,arg,2);p.inc(out,out)
    p.write(out,precision,2);p.inc(out,out);p.inc(arg,arg);p.jmp("loop")
    p.mark("done");p.ne(arg,argc,"bad");p.inc(out,out);p.halt(out)
    p.mark("bad");p.halt(z)
    return p


def record_cir_fields_plan():
    # Exact canonical record field-object shape: nine packed nodes.
    # Region 0 nodes, 1 text arena, 2 writable layout, 3 empty owner.
    p=Plan()
    span,count,i,node,at,meta,txt,n,dest,tmp,cap,z,one,two,expected,spare=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.read(span,one,0);p.shr(span,span,32)
    p.read(count,two,0);p.mask(count,count,0xffffffff);p.eq(count,z,"bad")
    p.set(tmp,8);p.lt(tmp,count,"bad");p.set(tmp,9);p.rule(expected,count,tmp,111);p.inc(expected,expected);p.ne(span,expected,"bad")
    p.times3(tmp,span,at);p.count(expected,0);p.ne(tmp,expected,"bad")
    p.set(i,0);p.set(node,1);p.set(dest,0)
    def shape(delta,expected_span,expected_count):
        p.inc(tmp,node,delta);p.times3(at,tmp,meta);p.inc(at,at)
        p.read(meta,at,0);p.shr(tmp,meta,32);p.set(meta,expected_span);p.ne(tmp,meta,"bad")
        p.inc(at,at);p.read(meta,at,0);p.mask(tmp,meta,0xffffffff);p.set(meta,expected_count);p.ne(tmp,meta,"bad")
    def field(delta,offset,maxlen):
        p.inc(tmp,node,delta);p.times3(at,tmp,meta);p.read(txt,at,0);p.shr(txt,txt,32);p.eq(txt,z,"bad")
        p.inc(at,at);p.read(meta,at,0);p.shr(tmp,meta,32);p.ne(tmp,one,"bad");p.mask(n,meta,0xffffffff)
        p.lt(n,two,"bad");p.sub(n,n,two);p.eq(n,z,"bad");p.set(tmp,maxlen);p.lt(tmp,n,"bad")
        p.inc(tmp,dest,offset);p.op(24,a=txt,b=tmp,c=n,imm=0x21);p.add(tmp,tmp,n);p.write(tmp,z,2)
    p.mark("field");p.eq(i,count,"end");shape(0,9,2);shape(4,5,2);field(2,0,31);field(8,32,7)
    p.inc(i,i);p.inc(node,node,9);p.inc(dest,dest,84);p.jmp("field")
    p.mark("end");p.set(tmp,672);p.op(22,a=tmp,b=count,imm=2);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def record_cir_values_plan():
    # Exact operation array shape for record.get* + record.make.
    # All accesses are bounded; final canonical re-encoding verifies keys,
    # hashes, names and discriminants, not merely these projected fields.
    p=Plan()
    span,incount,outcount,i,node,at,meta,txt,n,dest,tmp,k,z,one,two,expected=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2)
    p.set(tmp,800);p.op(19,d=incount,a=tmp,imm=2);p.set(tmp,1484);p.op(19,d=outcount,a=tmp,imm=2)
    p.eq(incount,z,"bad");p.eq(outcount,z,"bad");p.set(tmp,8);p.lt(tmp,incount,"bad");p.lt(tmp,outcount,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.read(meta,two,0);p.mask(meta,meta,0xffffffff);p.inc(tmp,incount);p.ne(meta,tmp,"bad")
    p.set(tmp,25);p.rule(expected,incount,tmp,111);p.set(tmp,7);p.rule(tmp,outcount,tmp,111);p.add(expected,expected,tmp);p.inc(expected,expected,17);p.ne(span,expected,"bad")
    p.times3(tmp,span,at);p.count(expected,0);p.ne(tmp,expected,"bad")
    p.set(i,0);p.set(node,1);p.set(dest,168)
    def read_text(delta):
        p.inc(tmp,node,delta);p.times3(at,tmp,meta);p.read(txt,at,0);p.shr(txt,txt,32);p.eq(txt,z,"bad")
        p.inc(at,at);p.read(meta,at,0);p.shr(tmp,meta,32);p.ne(tmp,one,"bad");p.mask(n,meta,0xffffffff)
        p.lt(n,two,"bad");p.sub(n,n,two);p.eq(n,z,"bad")
    def copy():
        p.set(tmp,31);p.lt(tmp,n,"bad");p.op(24,a=txt,b=dest,c=n,imm=0x21);p.add(tmp,dest,n);p.write(tmp,z,2)
    p.mark("get");p.eq(i,incount,"make")
    p.times3(at,node,tmp);p.inc(at,at);p.read(meta,at,0);p.shr(meta,meta,32);p.set(tmp,25);p.ne(meta,tmp,"bad")
    read_text(4);copy();p.inc(i,i);p.inc(node,node,25);p.inc(dest,dest,84);p.jmp("get")
    p.mark("make");p.times3(at,node,tmp);p.inc(at,at);p.read(meta,at,0);p.shr(meta,meta,32)
    p.set(tmp,7);p.rule(expected,outcount,tmp,111);p.inc(expected,expected,16);p.ne(meta,expected,"bad")
    p.set(dest,96);read_text(4);copy()
    p.inc(node,node,6);p.times3(at,node,tmp);p.inc(at,at);p.read(meta,at,0);p.shr(meta,meta,32)
    p.set(tmp,7);p.rule(expected,outcount,tmp,111);p.inc(expected,expected);p.ne(meta,expected,"bad")
    p.inc(at,at);p.read(meta,at,0);p.mask(meta,meta,0xffffffff);p.ne(meta,outcount,"bad")
    p.inc(node,node);p.set(i,0);p.set(dest,852)
    p.mark("arg");p.eq(i,outcount,"done");p.times3(at,node,tmp);p.inc(at,at);p.read(meta,at,0);p.shr(meta,meta,32);p.set(tmp,7);p.ne(meta,tmp,"bad")
    read_text(4);p.set(tmp,6);p.lt(tmp,n,"suffix");p.jmp("bad")
    p.mark("suffix");p.sub(n,n,tmp);p.add(at,txt,n);p.set(tmp,4);p.prefix(meta,at,tmp,1);p.set(tmp,int.from_bytes(b":val","little"));p.ne(meta,tmp,"bad")
    p.inc(at,at,4);p.set(tmp,2);p.prefix(meta,at,tmp,1);p.set(tmp,int.from_bytes(b"ue","little"));p.ne(meta,tmp,"bad")
    copy();p.inc(i,i);p.inc(node,node,7);p.inc(dest,dest,84);p.jmp("arg")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_array_projection_plan():
    # Packed array of flat canonical objects, one string field per row.
    # Initial: item node span, relative field node, destination stride,
    # maximum rows. Regions: nodes, strings, writable row bytes.
    p=Plan()
    stride,field,width,maxrows,span,count,i,node,at,tmp,txt,n,dest,z,one,two=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2)
    p.lt(field,one,"bad");p.lt(field,stride,"header");p.jmp("bad")
    p.mark("header");p.eq(width,z,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.read(count,two,0);p.mask(count,count,0xffffffff)
    p.lt(maxrows,count,"bad");p.rule(tmp,count,stride,111);p.inc(tmp,tmp);p.ne(tmp,span,"bad")
    p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.rule(tmp,count,width,111);p.count(at,2);p.lt(at,tmp,"bad")
    p.set(i,0);p.set(node,1);p.set(dest,0)
    p.mark("row");p.eq(i,count,"done")
    p.times3(at,node,tmp);p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32);p.ne(tmp,stride,"bad")
    p.add(at,node,field);p.times3(at,at,tmp);p.read(txt,at,0);p.shr(txt,txt,32);p.eq(txt,z,"bad")
    p.inc(at,at);p.read(tmp,at,0);p.shr(n,tmp,32);p.ne(n,one,"bad");p.mask(n,tmp,0xffffffff)
    p.lt(n,two,"bad");p.sub(n,n,two);p.eq(n,z,"bad");p.lt(n,width,"copy");p.jmp("bad")
    p.mark("copy");p.op(24,a=txt,b=dest,c=n,imm=0x21);p.add(tmp,dest,n);p.write(tmp,z,2)
    p.inc(i,i);p.add(node,node,stride);p.add(dest,dest,width);p.jmp("row")
    p.mark("done");p.inc(count,count);p.halt(count)
    p.mark("bad");p.halt(z)
    return p


def cir_numeric_materialize_plan():
    # Initial type and mode (0 exact scalar, 1 array of scalar nodes).
    # Region0 raw source, region1 packed node array (empty on scalar),
    # region2 exact u64 output. Numeric rules 47/49 bound as effects.
    p=Plan()
    type_,mode,count,i,pos,end,number,byte,tmp,at,span,z,one,limit,rawend,scratch=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,3)
    p.eq(type_,z,"bad");p.lt(limit,type_,"bad");p.lt(one,mode,"bad")
    p.count(rawend,0);p.count(count,2);p.set(i,0)
    p.eq(mode,z,"single")
    p.read(span,one,1);p.shr(span,span,32);p.inc(tmp,count);p.ne(span,tmp,"bad")
    p.set(tmp,2);p.read(tmp,tmp,1);p.mask(tmp,tmp,0xffffffff);p.ne(tmp,count,"bad")
    p.times3(tmp,span,at);p.count(at,1);p.ne(tmp,at,"bad");p.jmp("item")
    p.mark("single");p.ne(count,one,"bad");p.set(pos,0);p.mov(end,rawend);p.jmp("parse")
    p.mark("item");p.eq(i,count,"done");p.inc(at,i);p.times3(at,at,tmp)
    p.read(pos,at,1);p.mask(pos,pos,0xffffffff);p.inc(at,at);p.read(tmp,at,1)
    p.shr(scratch,tmp,32);p.ne(scratch,one,"bad");p.mask(end,tmp,0xffffffff)
    p.add(end,pos,end);p.lt(rawend,end,"bad")
    p.mark("parse");p.lt(pos,end,"start");p.jmp("bad")
    p.mark("start");p.set(number,0)
    p.mark("digit");p.eq(pos,end,"store");p.read(byte,pos,0)
    p.op(9,tmp,type_,byte,number,159);p.eq(tmp,z,"bad")
    p.eq(type_,one,"boolean");p.rule(number,number,byte,98);p.inc(pos,pos);p.jmp("digit")
    p.mark("boolean");p.set(tmp,116);p.eq(byte,tmp,"true");p.jmp("store")
    p.mark("true");p.set(number,1)
    p.mark("store");p.write(i,number,2);p.inc(i,i);p.eq(mode,z,"done");p.jmp("item")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_port_hash_plan():
    # Four read-only byte grants: requested hash and optional registered
    # hashes for tags 1..3. Exact 64-byte comparison, no C cursor.
    p=Plan()
    n,at,a,b,tmp,z,eight,limit,tag,*_=range(16)
    p.set(z,0);p.set(eight,8);p.set(limit,64)
    p.count(n,0);p.ne(n,limit,"bad")
    for r in range(1,4):
        next_="next"+str(r)
        p.count(n,r);p.ne(n,limit,next_);p.set(at,0)
        p.mark("loop"+str(r));p.prefix(a,at,eight,0);p.prefix(b,at,eight,r)
        p.ne(a,b,next_);p.inc(at,at,8);p.lt(at,limit,"loop"+str(r))
        p.set(tag,r);p.halt(tag);p.mark(next_)
    p.mark("bad");p.halt(z)
    return p


def cir_schema_projection_plan():
    # Regions: immutable packed subtree, text arena, exact schema string
    # (including NUL), exact output vector of u64 relative node indices.
    # Only successful completion publishes the vector to the consumer.
    p=Plan()
    span,count,k,pos,actual,event,step,tmp,offset,child,next_,i,z,one,two,three=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.set(three,3)
    p.count(span,0);p.count(count,3)
    p.eq(count,z,"bad");p.set(tmp,8);p.lt(tmp,count,"bad")
    p.read(tmp,one,0);p.shr(child,tmp,32)
    p.times3(tmp,child,offset);p.ne(tmp,span,"bad");p.mov(span,child)
    p.read(tmp,two,0);p.mask(tmp,tmp,0xffffffff);p.ne(tmp,count,"bad")
    p.set(k,1);p.set(pos,0);p.set(i,0)
    p.mark("field");p.sub(tmp,span,k);p.lt(tmp,two,"bad")
    p.times3(offset,k,tmp);p.read(actual,offset,0);p.shr(actual,actual,32)
    p.eq(actual,z,"bad");p.read(tmp,actual,1);p.eq(tmp,z,"bad")
    p.read(tmp,pos,2);p.eq(tmp,z,"bad")
    p.pair(event,actual,pos,191,1,2);p.shr(step,event,8);p.mask(event,event,255)
    p.inc(child,k);p.inc(tmp,offset,4);p.read(next_,tmp,0);p.shr(next_,next_,32)
    p.eq(next_,z,"bad");p.sub(tmp,span,child);p.lt(tmp,next_,"bad")
    p.add(k,child,next_);p.write(i,child,3);p.inc(i,i)
    p.eq(i,count,"last");p.ne(event,three,"bad");p.add(pos,pos,step);p.inc(pos,pos)
    p.jmp("field")
    p.mark("last");p.ne(event,one,"bad");p.ne(k,span,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_mnemonic_plan(verify=False):
    # Read-only mnemonic bytes; exact four-word output (three packed
    # components + type signature with optional final two suffix bytes).
    # Initial registers: three scalar tags. Module rule 855 is the
    # canonical name transition; no host byte packing or cursor.
    p=Plan()
    a,b,out,n,pos,start,state,part,length,byte,event,tmp,x,z,one,limit=range(16)
    source,dest=(6,5) if verify else (0,1)
    p.set(z,0);p.set(one,1);p.set(limit,3)
    if verify:
        p.read(a,z,dest);p.read(b,one,dest);p.set(tmp,2);p.read(out,tmp,dest)
    for tag in (a,b,out): p.lt(limit,tag,"bad")
    p.set(tmp,100);p.rule(a,a,tmp,111);p.set(tmp,10);p.rule(b,b,tmp,111)
    p.add(out,out,a);p.add(out,out,b)
    p.count(n,source)
    if verify: p.set(tmp,192);p.lt(n,tmp,"bad");p.sub(n,n,tmp)
    p.set(tmp,28);p.lt(tmp,n,"bad");p.eq(n,z,"bad")
    p.count(tmp,dest);p.set(x,4);p.ne(tmp,x,"bad")
    p.write(z,z,dest);p.write(one,z,dest);p.set(tmp,2);p.write(tmp,z,dest)
    p.write(limit,out,dest);p.set(pos,192 if verify else 0);p.set(start,192 if verify else 0);p.set(state,0)
    if verify: p.inc(n,n,192)
    p.mark("byte");p.eq(pos,n,"finish");p.read(byte,pos,source)
    p.rule(event,state,byte,855);p.mask(tmp,event,255)
    p.eq(tmp,one,"advance");p.set(x,2);p.eq(tmp,x,"advance")
    p.ne(tmp,limit,"bad")
    p.mask(part,state,255);p.shr(length,state,8)
    p.prefix(x,start,length,source);p.write(part,x,dest);p.inc(start,pos)
    p.mark("advance");p.shr(state,event,8);p.inc(pos,pos);p.jmp("byte")
    p.mark("finish");p.mask(part,state,255);p.shr(length,state,8)
    p.eq(part,z,"bad");p.eq(length,z,"bad");p.set(tmp,8)
    p.lt(tmp,length,"extended");p.prefix(x,start,length,source);p.write(part,x,dest);p.jmp("check") if verify else p.halt(one)
    p.mark("extended");p.prefix(x,start,tmp,source);p.write(part,x,dest)
    p.inc(start,start,8);p.inc(length,length,-8);p.prefix(x,start,length,source)
    p.set(tmp,65536);p.rule(x,x,tmp,111);p.add(out,out,x);p.write(limit,out,dest)
    if verify:
        p.mark("check");p.read(a,z,dest);p.read(b,one,dest);p.set(tmp,2);p.read(n,tmp,dest);p.read(out,limit,dest)
        for family,action in ((b"bool",900),(b"u32",901),(b"u64",902)):
            p.set(tmp,int.from_bytes(family,"little"));p.eq(a,tmp,"family"+str(action))
        p.jmp("bad")
        for action in (900,901,902):
            p.mark("family"+str(action));p.op(9,x,n,b,out,action);p.halt(x)
    else: p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_name_class_plan():
    # Mode 0: operation family (call/const/scalar); 1: terminator;
    # 2: primitive (two byte grants); 3: bounded label; 4: reference
    # prefix/suffix mode. All packing and length gates are AILIG-owned.
    p=Plan()
    mode,n,m,a,b,c,tmp,z,one,six,eight,nine,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(six,6);p.set(eight,8);p.set(nine,9)
    p.count(n,0);p.eq(mode,z,"operation");p.eq(mode,one,"term")
    p.set(tmp,2);p.eq(mode,tmp,"primitive");p.set(tmp,3);p.eq(mode,tmp,"label")
    p.set(tmp,4);p.eq(mode,tmp,"reference");p.jmp("bad")
    p.mark("operation");p.set(a,0);p.set(b,0);p.set(c,0)
    p.lt(n,six,"classop");p.prefix(c,z,six,0);p.ne(n,nine,"classop")
    p.prefix(a,z,eight,0);p.read(b,eight,0)
    p.mark("classop");p.op(9,tmp,a,b,c,46);p.halt(tmp)
    p.mark("term");p.lt(eight,n,"bad");p.eq(n,z,"bad")
    p.prefix(a,z,n,0);p.rule(tmp,a,z,48);p.halt(tmp)
    p.mark("primitive");p.ne(n,nine,"bad");p.count(m,1);p.lt(eight,m,"bad")
    p.eq(m,z,"bad");p.prefix(a,z,eight,0);p.read(b,eight,0);p.prefix(c,z,m,1)
    p.op(9,tmp,a,b,c,38);p.halt(tmp)
    p.mark("label");p.lt(eight,n,"bad");p.eq(n,z,"bad");p.prefix(a,z,n,0);p.halt(a)
    p.mark("reference");p.lt(n,six,"bad");p.sub(tmp,n,six)
    p.prefix(a,tmp,six,0);p.prefix(b,z,six,0);p.op(9,tmp,a,b,n,45);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def cir_signature_types_plan(owned=False):
    # Exact primitive parameter arrays: immutable packed nodes and raw
    # canonical JSON, optional writable parameter table (14 u64 words
    # per record, including zeroed name/length). Initial mode, registered
    # scalar mask (bool/u32/u64). No allocation or per-parameter C loop.
    p=Plan()
    mode,mask,count,i,node,at,pos,bytes_,end,tag,tmp,x,y,z,one,width=range(16)
    p.set(z,0);p.set(one,1);p.lt(one,mode,"bad");p.set(tmp,7);p.lt(tmp,mask,"bad")
    p.read(tmp,one,0);p.shr(end,tmp,32);p.set(tmp,2);p.read(count,tmp,0);p.mask(count,count,0xffffffff)
    p.set(tmp,5);p.rule(tmp,count,tmp,111);p.inc(tmp,tmp);p.ne(tmp,end,"bad")
    p.times3(tmp,end,x);p.count(x,0);p.ne(tmp,x,"bad")
    p.count(x,2);p.eq(mode,z,"validate")
    if owned:
        p.set(tmp,1048576);p.lt(tmp,count,"bad");p.set(tmp,112);p.rule(tmp,count,tmp,111)
        p.lt(x,tmp,"grow");p.jmp("init")
        p.mark("grow");p.op(16,a=tmp,imm=2)
    else:
        p.set(tmp,14);p.rule(tmp,count,tmp,111);p.ne(tmp,x,"bad")
    p.jmp("init")
    p.mark("validate");p.ne(x,z,"bad")
    p.mark("init");p.set(i,0);p.set(node,1)
    p.mark("item");p.eq(i,count,"done");p.times3(at,node,tmp)
    p.read(pos,at,0);p.mask(pos,pos,0xffffffff)
    p.inc(at,at);p.read(tmp,at,0);p.shr(x,tmp,32);p.set(y,5);p.ne(x,y,"bad")
    p.mask(bytes_,tmp,0xffffffff);p.set(x,33);p.lt(bytes_,x,"bad")
    p.set(x,34);p.lt(x,bytes_,"bad")
    p.add(end,pos,bytes_);p.count(x,1);p.lt(x,end,"bad")
    prefix=b'{"kind":"primitive","name":"'
    for start in range(0,len(prefix),4):
        chunk=prefix[start:start+4]
        p.set(width,len(chunk));p.prefix(x,pos,width,1)
        p.set(y,int.from_bytes(chunk,"little"));p.ne(x,y,"bad");p.inc(pos,pos,len(chunk))
    p.inc(width,bytes_,-30);p.prefix(tag,pos,width,1);p.add(pos,pos,width)
    p.set(width,2);p.prefix(x,pos,width,1);p.set(y,int.from_bytes(b'"}',"little"));p.ne(x,y,"bad")
    p.set(x,int.from_bytes(b"prim","little"));p.set(y,int.from_bytes(b"itiv","little"));p.rule(x,x,y,24);p.set(y,ord("e"))
    p.op(9,tag,x,y,tag,38);p.eq(tag,z,"bad");p.set(tmp,3);p.lt(tmp,tag,"bad")
    p.mov(x,one);p.eq(tag,one,"registered");p.set(x,2);p.eq(tag,x,"registered");p.set(x,4)
    p.mark("registered");p.rule(tmp,mask,x,31);p.eq(tmp,z,"bad");p.eq(mode,z,"next")
    if owned:
        p.set(tmp,112);p.rule(at,i,tmp,111);p.set(width,8);p.op(23,a=at,b=tag,c=width,imm=2);p.inc(at,at,8)
        p.inc(end,at,104)
        p.mark("clear");p.eq(at,end,"next");p.op(23,a=at,b=z,c=width,imm=2);p.inc(at,at,8);p.jmp("clear")
    else:
        p.set(tmp,14);p.rule(at,i,tmp,111);p.write(at,tag,2);p.inc(at,at)
        p.inc(end,at,13)
        p.mark("clear");p.eq(at,end,"next");p.write(at,z,2);p.inc(at,at);p.jmp("clear")
    p.mark("next");p.inc(i,i);p.inc(node,node,5);p.jmp("item")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_named_ports_plan(owned=False):
    # Exact canonical named port arrays. Regions 0/1: packed nodes/raw
    # JSON, 2..4: optional registered scalar hashes, 5: exact writable
    # parameter bytes. Names are validated and sorted before publication.
    p=Plan()
    count,i,node,pos,length,prev,prevlen,at,end,tag,tmp,x,y,z,one,k=range(16)
    p.set(z,0);p.set(one,1);p.read(tmp,one,0);p.shr(end,tmp,32)
    p.set(tmp,2);p.read(count,tmp,0);p.mask(count,count,0xffffffff)
    p.set(tmp,5);p.rule(tmp,count,tmp,111);p.inc(tmp,tmp);p.ne(tmp,end,"bad")
    p.times3(tmp,end,x);p.count(x,0);p.ne(tmp,x,"bad")
    if owned:
        p.set(tmp,1048576);p.lt(tmp,count,"bad")
    p.set(tmp,112);p.rule(tmp,count,tmp,111);p.count(x,5)
    if owned:
        p.lt(x,tmp,"grow");p.jmp("ready");p.mark("grow");p.op(16,a=tmp,imm=5);p.mark("ready")
    else: p.ne(tmp,x,"bad")
    p.set(i,0);p.set(prev,0);p.set(prevlen,0)
    p.mark("item");p.eq(i,count,"done");p.set(tmp,5);p.rule(node,i,tmp,111);p.inc(node,node)
    p.times3(at,node,tmp);p.read(pos,at,0);p.mask(pos,pos,0xffffffff)
    p.inc(at,at);p.read(tmp,at,0);p.shr(x,tmp,32);p.set(y,5);p.ne(x,y,"bad")
    p.mask(length,tmp,0xffffffff);p.set(x,93);p.lt(length,x,"bad")
    p.set(x,188);p.lt(x,length,"bad");p.add(end,pos,length);p.count(x,1);p.lt(x,end,"bad")
    p.inc(length,length,-92)
    def literal(register,text):
        for off in range(0,len(text),4):
            chunk=text[off:off+4]
            p.set(tmp,len(chunk));p.prefix(x,register,tmp,1)
            p.set(y,int.from_bytes(chunk,"little"));p.ne(x,y,"bad");p.inc(register,register,len(chunk))
    literal(pos,b'{"name":"')
    p.set(k,0)
    p.mark("identifier");p.eq(k,length,"order_start")
    p.add(at,pos,k);p.read(x,at,1);p.rule(tmp,x,k,145);p.ne(tmp,one,"bad")
    p.inc(k,k);p.jmp("identifier")
    p.mark("order_start");p.set(k,0)
    p.mark("order");p.eq(k,prevlen,"prefix_order");p.eq(k,length,"bad")
    p.add(at,prev,k);p.read(x,at,1);p.add(at,pos,k);p.read(y,at,1)
    p.lt(x,y,"ordered");p.ne(x,y,"bad");p.inc(k,k);p.jmp("order")
    p.mark("prefix_order");p.ne(k,length,"ordered");p.jmp("bad")
    p.mark("ordered");p.add(at,pos,length);literal(at,b'","type_sha256":"')
    # Exact trailing quote and brace; full hash extent is inside object.
    p.inc(tmp,at,64);p.set(x,2);p.prefix(x,tmp,x,1);p.set(y,32034);p.ne(x,y,"bad")
    for r in range(2,5):
        nxt="hash_next"+str(r)
        p.count(tmp,r);p.set(x,64);p.ne(tmp,x,nxt);p.set(k,0)
        p.mark("hash_loop"+str(r));p.add(tmp,at,k);p.set(y,8);p.prefix(x,tmp,y,1)
        p.prefix(y,k,y,r);p.ne(x,y,nxt);p.inc(k,k,8);p.set(tmp,64);p.lt(k,tmp,"hash_loop"+str(r))
        p.set(tag,r-1);p.jmp("found");p.mark(nxt)
    p.jmp("bad")
    p.mark("found");p.set(tmp,112);p.rule(at,i,tmp,111)
    p.mov(k,at);p.inc(end,at,112);p.set(tmp,8)
    p.mark("clear");p.eq(k,end,"publish");p.op(23,a=k,b=z,c=tmp,imm=5);p.inc(k,k,8);p.jmp("clear")
    p.mark("publish");p.op(23,a=at,b=tag,c=tmp,imm=5);p.inc(at,at,8)
    p.op(22,a=at,b=length,imm=5);p.inc(at,at,4)
    p.op(24,a=pos,b=at,c=length,imm=0x51)
    p.mov(prev,pos);p.mov(prevlen,length);p.inc(i,i);p.jmp("item")
    p.mark("done");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def fresh_scope_owners(p,count,cap,tmp,x,z,dense,buckets):
    # Both output grants must be empty. Grow to a power of two using
    # the language's size rule. Exactly two retained byte owners.
    p.set(tmp,1048576);p.lt(tmp,count,"bad");p.eq(count,z,"bad")
    for r in (dense,buckets):
        p.count(tmp,r);p.ne(tmp,z,"bad")
    p.set(cap,0)
    p.mark("scope_growth");p.lt(cap,count,"scope_step");p.jmp("scope_reserve")
    p.mark("scope_step");p.rule(tmp,cap,count,271);p.lt(cap,tmp,"scope_larger");p.jmp("bad")
    p.mark("scope_larger");p.set(x,1048576);p.lt(x,tmp,"bad");p.mov(cap,tmp);p.jmp("scope_growth")
    p.mark("scope_reserve");p.set(tmp,112);p.rule(tmp,cap,tmp,111);p.op(16,a=tmp,imm=dense)
    p.set(tmp,8);p.rule(tmp,cap,tmp,111);p.op(16,a=tmp,imm=buckets)


def cir_identity_plan():
    # All relative node IDs come from the already validated shape.
    # Return hash omission prefix/suffix, or compare the computed digest
    # in phase 1. Schema, readonly, hash field and offsets are checked here.
    p=Plan()
    hash_,ro,tag,mode,span,root,extent,at,tmp,x,y,text,key,z,one,two=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.lt(one,mode,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.times3(at,span,tmp);p.count(x,0);p.ne(x,at,"bad")
    p.read(root,z,0);p.mask(root,root,0xffffffff);p.read(extent,one,0);p.mask(extent,extent,0xffffffff)
    p.count(tmp,1);p.lt(tmp,root,"bad");p.sub(tmp,tmp,root);p.lt(tmp,extent,"bad")
    for index in (hash_,ro,tag):
        p.eq(index,z,"bad");p.lt(index,span,"in_range"+str(index));p.jmp("bad");p.mark("in_range"+str(index))
    p.lt(two,hash_,"hash");p.jmp("bad")
    p.mark("hash");p.times3(at,hash_,tmp);p.read(text,at,0);p.mask(x,text,0xffffffff);p.shr(text,text,32)
    p.eq(text,z,"bad");p.lt(x,root,"bad");p.sub(x,x,root)
    p.inc(at,at);p.read(tmp,at,0);p.mask(tmp,tmp,0xffffffff);p.set(y,66);p.ne(tmp,y,"bad")
    p.eq(mode,z,"preflight")
    p.set(y,65);p.count(tmp,4);p.ne(tmp,y,"bad");p.op(25,d=tmp,a=text,b=z,c=y,imm=0x42);p.halt(tmp)
    p.mark("preflight")
    p.times3(at,ro,tmp);p.read(y,at,0);p.mask(y,y,0xffffffff);p.lt(y,root,"bad")
    p.sub(tmp,y,root);p.lt(tmp,extent,"read_ro");p.jmp("bad")
    p.mark("read_ro");p.read(y,y,1);p.set(tmp,116);p.ne(y,tmp,"bad")
    p.times3(at,tag,tmp);p.read(y,at,0);p.shr(y,y,32);p.eq(y,z,"bad")
    p.pair(tmp,y,z,199,2,3);p.mask(tmp,tmp,255);p.ne(tmp,one,"bad")
    p.inc(key,hash_,-1);p.times3(at,key,tmp);p.read(key,at,0);p.mask(key,key,0xffffffff)
    p.lt(key,root,"bad");p.sub(key,key,root)
    p.rule(key,key,extent,24);p.set(tmp,66);p.rule(x,tmp,x,24);p.rule(y,key,x,823);p.halt(y)
    p.mark("bad");p.eq(mode,z,"invalid");p.halt(z)
    p.mark("invalid");p.set(tmp,-1);p.halt(tmp)
    return p


def verified_text_probe(p,used,n,pos,cap,mask,h,i,bucket,slot,base,tmp,sr,br,qr):
    # Exact immutable lookup through a byte query at pos. Region IDs are
    # fixed by the plan, and slot is one-based until found.
    p.set(tmp,112);p.rule(h,used,tmp,111);p.count(tmp,sr);p.ne(tmp,h,"bad")
    p.count(cap,br);p.set(tmp,0);p.eq(tmp,cap,"bad");p.inc(mask,cap,-1)
    p.rule(h,cap,mask,31);p.ne(h,tmp,"bad");p.shr(h,cap,1);p.lt(h,used,"bad")
    p.set(i,0);p.rule(h,tmp,tmp,32)
    p.mark("hash");p.eq(i,n,"seek");p.add(tmp,pos,i);p.read(tmp,tmp,qr);p.rule(h,h,tmp,30);p.inc(i,i);p.jmp("hash")
    p.mark("seek");p.rule(bucket,h,mask,31);p.set(i,0)
    p.mark("probe");p.read(slot,bucket,br);p.set(tmp,0);p.eq(slot,tmp,"bad");p.lt(used,slot,"bad")
    p.inc(base,slot,-1);p.rule(base,base,tmp,37);p.inc(tmp,base,8);p.read(h,tmp,sr);p.ne(h,n,"collision")
    p.inc(tmp,base,9);p.op(25,d=h,a=pos,b=tmp,c=n,imm=qr|(sr<<4))
    p.set(tmp,1);p.eq(h,tmp,"found")
    p.mark("collision");p.inc(i,i);p.eq(i,cap,"bad");p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
    p.mark("found");p.set(tmp,8);p.prefix(h,base,tmp,sr)


def cir_body_binding_plan():
    # Region0 body subtree, 1 raw source, 2 text arena, 3/4 function
    # slots/buckets, 5 exact validated interface bytes. No C memcmp/lookup.
    p=Plan()
    copy,fn,blocks,expected,used,span,n,pos,cap,mask,h,i,bucket,slot,base,tmp=range(16)
    p.set(tmp,1);p.read(span,tmp,0);p.shr(span,span,32);p.times3(base,span,tmp);p.count(tmp,0);p.ne(base,tmp,"bad")
    p.lt(expected,used,"indices");p.jmp("bad");p.mark("indices")
    for index in (copy,fn,blocks):
        p.set(tmp,0);p.eq(index,tmp,"bad");p.lt(index,span,"index"+str(index));p.jmp("bad");p.mark("index"+str(index))
    p.times3(base,copy,tmp);p.read(pos,base,0);p.mask(pos,pos,0xffffffff)
    p.inc(base,base);p.read(n,base,0);p.mask(n,n,0xffffffff);p.count(tmp,5);p.ne(n,tmp,"bad")
    p.set(tmp,0);p.op(25,d=h,a=pos,b=tmp,c=n,imm=0x51);p.set(tmp,1);p.ne(h,tmp,"bad")
    p.times3(base,blocks,tmp);p.read(pos,base,0);p.mask(pos,pos,0xffffffff);p.read(h,pos,1)
    p.set(tmp,91);p.ne(h,tmp,"bad")
    p.times3(base,fn,tmp);p.read(pos,base,0);p.shr(pos,pos,32);p.set(tmp,0);p.eq(pos,tmp,"bad")
    p.inc(base,base);p.read(n,base,0);p.mask(n,n,0xffffffff);p.set(tmp,3);p.lt(n,tmp,"bad")
    p.inc(n,n,-2);p.set(tmp,96);p.lt(tmp,n,"bad")
    verified_text_probe(p,used,n,pos,cap,mask,h,i,bucket,slot,base,tmp,3,4,2)
    p.ne(h,expected,"bad");p.set(tmp,1);p.halt(tmp)
    p.mark("bad");p.set(tmp,0);p.halt(tmp)
    return p


def cir_signature_mark_plan():
    # Query the exact 64-byte descriptor hash; atomically mark the checked
    # root-relative descriptor ID and advance the distinct-reference count.
    # Region0 query, 1 writable dense slots, 2 buckets, 3 count word.
    p=Plan()
    used,span,n,pos,cap,mask,h,i,bucket,slot,base,tmp,next_,count,z,one=range(16)
    p.set(z,0);p.set(one,1);p.set(n,64);p.count(tmp,0);p.ne(n,tmp,"bad");p.set(pos,0)
    p.count(tmp,3);p.ne(tmp,one,"bad")
    verified_text_probe(p,used,n,pos,cap,mask,h,i,bucket,slot,base,tmp,1,2,0)
    p.rule(next_,h,span,815);p.set(tmp,-1);p.eq(next_,tmp,"bad")
    p.read(count,z,3);p.lt(used,count,"bad");p.eq(next_,h,"return_id");p.lt(count,used,"publish");p.jmp("bad")
    p.mark("publish");p.inc(count,count);p.set(tmp,8);p.op(23,a=base,b=next_,c=tmp,imm=1);p.write(z,count,3)
    p.mark("return_id");p.mask(next_,next_,0xffffffff);p.inc(next_,next_);p.halt(next_)
    p.mark("bad");p.halt(z)
    return p


def sha_digest_plan():
    # Two read-only input spans; 100 private u64 words (K/W/H); 65 output bytes.
    # All block, schedule, round and digest traversal is controlled by AILIG.
    p=Plan()
    first,size,total,pos,i,j,w,t,u,ab,cd,ef,gz,aux,z,one=range(16)
    p.set(z,0);p.set(one,1)
    p.count(first,0);p.count(size,1);p.add(size,first,size)
    p.rule(total,size,z,439);p.set(t,-1);p.eq(total,t,"bad")
    p.count(t,2);p.set(u,100);p.ne(t,u,"bad")
    p.count(t,3);p.set(u,65);p.ne(t,u,"bad")
    p.set(i,0);p.set(u,32);p.set(t,36)
    p.mark("init");p.rule(w,i,z,455);p.lt(i,u,"constant")
    p.inc(j,i,64);p.jmp("initwrite")
    p.mark("constant");p.mov(j,i)
    p.mark("initwrite");p.write(j,w,2);p.inc(i,i);p.ne(i,t,"init")
    p.set(pos,0)
    p.mark("block");p.eq(pos,total,"digest");p.set(i,32);p.mov(j,pos)
    p.mark("word");p.set(w,0);p.inc(u,j,4);p.set(aux,256)
    p.mark("byte");p.lt(j,first,"left");p.lt(j,size,"right")
    p.rule(t,size,j,463);p.jmp("accumulate")
    p.mark("left");p.read(t,j,0);p.jmp("accumulate")
    p.mark("right");p.sub(t,j,first);p.read(t,t,1)
    p.mark("accumulate");p.rule(w,w,aux,111);p.add(w,w,t);p.inc(j,j);p.ne(j,u,"byte")
    p.write(i,w,2);p.inc(i,i);p.set(t,48);p.ne(i,t,"word")
    # i is physical W index (32..95), so all dependency offsets are exact.
    p.mark("schedule");p.inc(t,i,-15);p.read(t,t,2);p.inc(u,i,-2);p.read(u,u,2)
    p.op(9,d=w,a=t,b=u,c=z,imm=900)
    p.inc(t,i,-16);p.read(t,t,2);p.inc(u,i,-7);p.read(u,u,2)
    p.op(9,d=t,a=t,b=u,c=z,imm=900);p.rule(w,w,t,399);p.write(i,w,2)
    p.inc(i,i);p.set(t,96);p.ne(i,t,"schedule")
    for k,r in enumerate((ab,cd,ef,gz)):
        p.set(t,96+k);p.read(r,t,2)
    p.set(i,0)
    p.mark("round")
    p.shr(t,i,1);p.read(t,t,2);p.mask(u,i,1);p.eq(u,z,"key")
    p.shr(t,t,32)
    p.mark("key");p.mask(t,t,0xffffffff);p.inc(j,i,32);p.read(w,j,2)
    p.add(w,w,t);p.rule(t,ef,gz,407);p.add(w,w,t);p.mask(w,w,0xffffffff)
    p.rule(u,ab,cd,415);p.add(u,u,w);p.mask(u,u,0xffffffff)
    p.shr(t,cd,32);p.add(t,t,w);p.mask(t,t,0xffffffff)
    p.op(9,d=aux,a=u,b=t,c=z,imm=900)
    p.op(9,d=gz,a=ef,b=gz,c=one,imm=900)
    p.op(9,d=ef,a=aux,b=ef,c=one,imm=900)
    p.op(9,d=cd,a=ab,b=cd,c=one,imm=900)
    p.op(9,d=ab,a=aux,b=ab,c=z,imm=900)
    p.inc(i,i);p.set(t,64);p.ne(i,t,"round")
    for k,r in enumerate((ab,cd,ef,gz)):
        p.set(t,96+k);p.read(u,t,2);p.rule(u,u,r,431);p.write(t,u,2)
    p.inc(pos,pos,64);p.jmp("block")
    p.mark("digest");p.set(i,96);p.set(j,0);p.set(aux,8);p.set(u,2064)
    p.mark("hex");p.read(w,i,2);p.mask(t,w,0xffffffff);p.rule(t,t,u,335)
    p.op(23,a=j,b=t,c=aux,imm=3);p.inc(j,j,8)
    p.shr(t,w,32);p.rule(t,t,u,335);p.op(23,a=j,b=t,c=aux,imm=3);p.inc(j,j,8)
    p.inc(i,i);p.set(t,100);p.ne(i,t,"hex")
    p.write(j,z,3);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def output_publication_plan():
    # Region0 = descriptor length/capacity (not the pointer).
    # mode 0 preflight; 1 final commit after all checks. Region 1 is read-only payload.
    # flags: data present, standalone, buffer present, borrowed, same
    # pointer, heap transfer. Actual pointers never become plan scalars.
    p=Plan()
    mode,flags,status,n,capacity,old,cap,limit,t,z,one,two,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2)
    p.read(old,z,0);p.read(cap,one,0)
    p.eq(mode,z,"ready");p.ne(mode,one,"bad")
    p.eq(status,z,"ready");p.set(t,3);p.halt(t)
    p.mark("ready");p.ne(old,z,"bad");p.set(limit,67108865);p.lt(limit,cap,"bad")
    p.mask(t,flags,1);p.eq(cap,z,"empty")
    p.ne(t,one,"bad");p.jmp("preflight")
    p.mark("empty");p.ne(t,z,"bad");p.mask(t,flags,2);p.ne(t,z,"bad")
    p.mark("preflight");p.eq(mode,z,"success")
    p.lt(limit,capacity,"bad");p.lt(n,capacity,"data");p.jmp("bad")
    p.mark("data");p.mask(t,flags,4);p.eq(t,z,"bad")
    p.mask(t,flags,8);p.eq(t,z,"heap");p.eq(cap,z,"bad");p.ne(cap,capacity,"bad")
    p.mask(t,flags,16);p.eq(t,z,"bad");p.jmp("publish")
    p.mark("heap");p.ne(cap,z,"bad");p.mask(t,flags,32);p.eq(t,z,"bad")
    p.mark("publish");p.eq(n,z,"bad")
    p.read(t,n,1);p.ne(t,z,"bad");p.write(z,n,0)
    p.mark("success");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def document_bytes_plan(normalize_only=False):
    # Mode 0: exact canonical equality; mode 1: prefix recognition.
    # Mode 2: checked newline/NUL completion of a normalized source grant.
    p=Plan()
    mode,n,cap,w,t,z,one,two,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2);p.count(cap,0)
    # Mode 3 owns region 0. Check source before allocation so embedded
    # NULs have the same failure priority as in the portable reader.
    size,i,cr,lf,rows=8,9,10,11,12
    p.set(t,3);p.ne(mode,t,"fixed");p.ne(cap,z,"bad")
    p.count(size,1);p.set(t,1048576);p.lt(t,size,"bad");p.eq(size,z,"bad")
    p.set(i,0);p.mark("check");p.read(w,i,1);p.eq(w,z,"bad")
    p.inc(i,i);p.ne(i,size,"check")
    p.inc(cap,size,2);p.op(16,a=cap,imm=0)
    p.set(i,0);p.set(n,0);p.set(cr,13);p.set(lf,10);p.set(rows,0)
    p.mark("copy");p.read(w,i,1);p.inc(i,i)
    p.ne(w,cr,"emit");p.eq(i,size,"emit");p.read(t,i,1);p.eq(t,lf,"copy")
    p.mark("emit");p.write(n,w,0);p.inc(n,n)
    p.ne(w,lf,"advance");p.inc(rows,rows)
    p.mark("advance");p.ne(i,size,"copy");p.eq(w,lf,"complete")
    p.write(n,lf,0);p.inc(n,n);p.inc(rows,rows)
    p.mark("complete");p.write(n,z,0);p.rule(t,n,rows,24);p.halt(t)
    if normalize_only:
        p.mark("fixed");p.mark("bad");p.halt(z)
        return p
    p.mark("fixed");p.eq(mode,two,"tail");p.count(n,1);p.eq(mode,z,"exact")
    p.ne(mode,one,"bad");p.lt(cap,n,"bad");p.jmp("compare")
    p.mark("exact");p.ne(cap,n,"bad")
    p.mark("compare");p.op(25,d=w,a=z,b=z,c=n,imm=0x10);p.halt(w)
    p.mark("tail");p.lt(n,cap,"room");p.jmp("bad")
    p.mark("room");p.set(w,10);p.eq(n,z,"newline")
    p.inc(t,n,-1);p.read(t,t,0);p.eq(t,w,"terminate")
    p.mark("newline");p.inc(t,n);p.lt(t,cap,"append");p.jmp("bad")
    p.mark("append");p.write(n,w,0);p.mov(n,t)
    p.mark("terminate");p.write(n,z,0);p.halt(n)
    p.mark("bad");p.halt(z)
    return p


def cir_parameter_scope_plan(owned=False,bound=False):
    # Validated named parameter records -> private dense symbol slots.
    # mode=0 semantic type; mode=1 AMD64 stack offset, advanced via rules.
    # The legacy fixed-output plan uses separate rehash; the retained
    # plan allocates and publishes both arrays collectively.
    p=Plan()
    count,mode,base,i,pos,length,value,at,end,tmp,x,k,z,one,eight,limit=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8)
    if not bound: p.set(limit,96)
    p.lt(one,mode,"bad")
    if bound:
        # Initial i=record ID, pos=parameter extent, length=record extent.
        # Region3 signature words, region0 full parameter bytes. Preserve
        # source offset in limit; pos remains the private destination cursor.
        p.set(tmp,1048576);p.lt(tmp,count,"bad");p.lt(tmp,pos,"bad");p.lt(tmp,length,"bad")
        p.lt(i,length,"record");p.jmp("bad")
        p.mark("record");p.add(x,length,length);p.count(tmp,3);p.ne(x,tmp,"bad")
        p.add(at,i,i);p.inc(at,at);p.read(x,at,3);p.shr(tmp,x,32);p.ne(tmp,count,"bad")
        p.mask(limit,x,0xffffffff);p.lt(pos,limit,"bad");p.sub(tmp,pos,limit);p.lt(tmp,count,"bad")
        p.set(tmp,112);p.rule(x,pos,tmp,111);p.count(end,0);p.ne(x,end,"bad")
        p.rule(limit,limit,tmp,111)
        p.count(tmp,1);p.ne(tmp,z,"bad");p.count(tmp,2);p.ne(tmp,z,"bad")
        p.ne(count,z,"allocate");p.set(tmp,-1);p.halt(tmp)
        p.mark("allocate")
    else:
        p.set(tmp,112);p.rule(end,count,tmp,111)
        p.count(x,0);p.ne(x,end,"bad")
    if owned: fresh_scope_owners(p,count,i,tmp,x,z,1,2)
    else: p.count(x,1);p.ne(x,end,"bad")
    p.set(i,0);p.set(pos,0)
    p.mark("item");p.eq(i,count,"done")
    if bound:
        p.add(at,pos,limit);p.prefix(value,at,eight,0);p.inc(at,at,8);p.op(19,length,at,imm=0)
        p.set(x,96);p.lt(x,length,"bad");p.eq(length,z,"bad")
    else:
        p.inc(at,pos,8);p.op(19,length,at,imm=0)
        p.eq(length,z,"bad");p.lt(limit,length,"bad");p.prefix(value,pos,eight,0)
    p.eq(value,z,"bad");p.set(x,3);p.lt(x,value,"bad");p.eq(mode,z,"write")
    p.rule(value,base,i,743);p.set(x,-1);p.eq(value,x,"bad")
    p.mark("write");p.mov(k,pos);p.inc(end,pos,112)
    p.mark("clear");p.eq(k,end,"store");p.op(23,a=k,b=z,c=eight,imm=1);p.inc(k,k,8);p.jmp("clear")
    p.mark("store");p.op(23,a=pos,b=value,c=eight,imm=1)
    p.inc(at,pos,8);p.write(at,length,1);p.inc(at,at);p.inc(x,pos,12)
    if bound: p.add(x,x,limit)
    p.op(24,a=x,b=at,c=length,imm=0x10)
    if owned:
        # Hash the materialized name and publish the 1-based index.
        p.set(k,0);p.rule(value,z,z,32)
        p.mark("hash");p.eq(k,length,"seek");p.add(x,at,k);p.read(tmp,x,1);p.rule(value,value,tmp,30);p.inc(k,k);p.jmp("hash")
        p.mark("seek");p.count(end,2);p.shr(end,end,2);p.inc(end,end,-1);p.rule(k,value,end,31)
        p.mark("probe");p.add(x,k,k);p.add(x,x,x);p.op(19,tmp,x,imm=2);p.eq(tmp,z,"publish_bucket")
        p.inc(k,k);p.rule(k,k,end,31);p.jmp("probe")
        p.mark("publish_bucket");p.inc(tmp,i);p.op(22,a=x,b=tmp,imm=2)
    p.inc(pos,pos,112);p.inc(i,i);p.jmp("item")
    p.mark("done")
    if owned: p.count(tmp,2);p.shr(tmp,tmp,3);p.halt(tmp)
    else: p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_reference_lookup_plan():
    # Region 0 query; 1/2 local slots/buckets; 3/4 parameter slots/buckets.
    # Classify source syntax, then perform exact scope lookup with local
    # precedence. No host cursor, slice selection, or lookup fallback.
    p=Plan()
    n,mode,start,length,cap,mask,h,j,bucket,slot,base,at,tmp,z,one,probe=range(16)
    p.set(z,0);p.set(one,1);p.count(n,0);p.set(tmp,7);p.lt(n,tmp,"bad")
    p.set(tmp,102);p.lt(tmp,n,"bad");p.inc(length,n,-6)
    p.set(tmp,6);p.prefix(h,length,tmp,0);p.prefix(at,z,tmp,0);p.op(9,mode,h,at,n,45)
    p.mask(tmp,mode,1);p.eq(tmp,z,"param");p.set(start,0);p.jmp("local_init")
    p.mark("param");p.mask(tmp,mode,2);p.eq(tmp,z,"bad");p.set(start,6);p.jmp("param_init")
    for label,sr,br,missing in (("local",1,2,"param"),("param",3,4,"bad")):
        p.mark(label+"_init");p.count(cap,br);p.eq(cap,z,missing);p.inc(mask,cap,-1)
        p.rule(tmp,cap,mask,31);p.ne(tmp,z,"bad")
        p.set(j,0);p.rule(h,z,z,32)
        p.mark(label+"_hash");p.eq(j,length,label+"_probe_start")
        p.add(at,start,j);p.read(tmp,at,0);p.rule(h,h,tmp,30);p.inc(j,j);p.jmp(label+"_hash")
        p.mark(label+"_probe_start");p.rule(bucket,h,mask,31);p.set(probe,0)
        p.mark(label+"_probe");p.read(slot,bucket,br);p.eq(slot,z,missing)
        p.inc(base,slot,-1);p.rule(base,base,z,37);p.inc(at,base,112)
        p.count(tmp,sr);p.lt(tmp,at,"bad");p.inc(at,base,8);p.read(tmp,at,sr)
        p.ne(tmp,length,label+"_collision");p.set(j,0)
        p.mark(label+"_match");p.eq(j,length,label+"_found")
        p.inc(at,base,9);p.add(at,at,j);p.read(h,at,sr);p.add(at,start,j);p.read(tmp,at,0)
        p.ne(h,tmp,label+"_collision");p.inc(j,j);p.jmp(label+"_match")
        p.mark(label+"_collision");p.inc(probe,probe);p.eq(probe,cap,"bad")
        p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp(label+"_probe")
        p.mark(label+"_found");p.set(tmp,8);p.prefix(h,base,tmp,sr);p.halt(h)
    p.mark("bad");p.set(tmp,-1);p.halt(tmp)
    return p


def cir_arguments_plan(scalar=False,verify=False,bound=False):
    # One immutable array byte span; two indexed scopes; expected parameter
    # records and three hash lanes (modes 0/1), or typed u64 output
    # pairs and placement base (modes 2/3). Modes 1/3 are named calls.
    # No C traversal, name formatting, reference dispatch or placement.
    p=Plan()
    count,mode,i,pos,expected,start,length,cap,mask,h,j,bucket,slot,base,tmp,x=range(16)
    def literal(text):
        for off in range(0,len(text),4):
            chunk=text[off:off+4]
            p.set(tmp,len(chunk));p.prefix(x,pos,tmp,0)
            p.set(tmp,int.from_bytes(chunk,"little"));p.ne(x,tmp,"bad");p.inc(pos,pos,len(chunk))
    if scalar:
        # Count 1/2 named operands, or one bare terminator reference.
        p.set(tmp,1);p.lt(count,tmp,"bad");p.lt(tmp,mode,"bad")
        p.set(tmp,2);p.lt(tmp,count,"bad");p.count(tmp,5)
        if verify: p.set(x,4);p.ne(tmp,x,"bad")
        else: p.ne(tmp,count,"bad")
        p.set(tmp,192);p.count(x,6)
        if verify:
            p.lt(x,tmp,"bad");p.set(tmp,220);p.lt(tmp,x,"bad")
        else: p.ne(tmp,x,"bad")
        p.set(i,0);p.set(pos,0);p.set(tmp,0);p.eq(mode,tmp,"bare")
        literal(b"[");p.jmp("item")
        p.mark("bare");p.set(tmp,1);p.ne(count,tmp,"bad");p.jmp("object")
        p.mark("item");p.eq(i,count,"finish");p.set(tmp,0);p.eq(i,tmp,"object");literal(b",")
        p.mark("object");literal(b"{")
        p.set(tmp,0);p.eq(mode,tmp,"source")
        p.set(tmp,1);p.ne(count,tmp,"pair");literal(b'"name":"value",');p.jmp("source")
        p.mark("pair");p.set(tmp,0);p.ne(i,tmp,"right");literal(b'"name":"left",');p.jmp("source")
        p.mark("right");literal(b'"name":"right",')
    else:
        if bound:
            # Full parameter arena; hash catalog followed by checked target
            # [ID, first, count, result, vertices]. No host slicing.
            p.set(tmp,232);p.count(x,6);p.ne(x,tmp,"bad")
            p.set(tmp,1048576);p.lt(tmp,count,"bad")
            p.set(tmp,8);p.set(base,208);p.prefix(x,base,tmp,6);p.ne(x,count,"bad")
            p.set(base,224);p.prefix(cap,base,tmp,6);p.set(x,1048576);p.lt(x,cap,"bad")
            p.set(base,192);p.prefix(x,base,tmp,6);p.lt(x,cap,"bound_id");p.jmp("bad")
            p.mark("bound_id");p.set(base,216);p.prefix(x,base,tmp,6)
            p.set(tmp,3);p.lt(tmp,mode,"bad");p.lt(tmp,x,"bad")
            p.set(tmp,0);p.eq(mode,tmp,"bound_range");p.ne(mode,x,"bad");p.set(mode,1)
            p.mark("bound_range");p.set(base,200);p.set(tmp,8);p.prefix(x,base,tmp,6)
            p.set(tmp,1048576);p.lt(tmp,x,"bad");p.add(x,x,count)
            p.set(tmp,1048576);p.lt(tmp,x,"bad");p.set(tmp,112);p.rule(x,x,tmp,111)
            p.count(tmp,5);p.lt(tmp,x,"bad")
        else:
            p.set(tmp,3);p.lt(tmp,mode,"bad");p.set(tmp,2);p.lt(mode,tmp,"validation")
            p.add(x,count,count);p.count(tmp,5);p.ne(x,tmp,"bad");p.set(tmp,1);p.count(x,6);p.ne(x,tmp,"bad");p.jmp("init")
            p.mark("validation");p.set(tmp,112);p.rule(x,count,tmp,111);p.count(tmp,5);p.ne(x,tmp,"bad")
            p.set(tmp,192);p.count(x,6);p.ne(x,tmp,"bad");p.mark("init")
        p.set(i,0);p.set(pos,0);literal(b"[")
        p.mark("item");p.eq(i,count,"finish");p.set(tmp,0);p.eq(i,tmp,"object");literal(b",")
        p.mark("object");literal(b"{")
        p.mask(x,mode,1);p.set(tmp,0);p.eq(x,tmp,"source");literal(b'"name":"arg')
        # Decimal index, exactly max(4, decimal width) digits.
        p.set(h,0);p.set(j,0);p.read(base,pos,0)
        p.mark("digit");p.read(x,pos,0);p.set(tmp,34);p.eq(x,tmp,"digits_done")
        p.set(tmp,48);p.lt(x,tmp,"bad");p.set(tmp,57);p.lt(tmp,x,"bad")
        p.set(tmp,7);p.eq(j,tmp,"bad");p.set(tmp,10);p.rule(h,h,tmp,111);p.inc(x,x,-48);p.add(h,h,x)
        p.inc(pos,pos);p.inc(j,j);p.jmp("digit")
        p.mark("digits_done");p.ne(h,i,"bad");p.set(tmp,4);p.lt(j,tmp,"bad");p.eq(j,tmp,"name_done")
        p.set(tmp,48);p.eq(base,tmp,"bad")
        p.mark("name_done");literal(b'",')
    p.mark("source");literal(b'"source":"')
    p.mov(start,pos);p.set(length,0)
    p.mark("source_byte");p.read(x,pos,0);p.set(tmp,34);p.eq(x,tmp,"source_done")
    p.set(tmp,102);p.eq(length,tmp,"bad");p.inc(pos,pos);p.inc(length,length);p.jmp("source_byte")
    p.mark("source_done");p.set(tmp,7);p.lt(length,tmp,"bad");p.inc(length,length,-6)
    literal(b'","type_sha256":"')
    if scalar:
        p.set(expected,1);p.set(base,0)
        p.mark("hash_lane");p.set(j,0)
        p.mark("hash");p.add(tmp,base,j);p.set(x,8);p.prefix(h,tmp,x,6)
        p.add(tmp,pos,j);p.prefix(slot,tmp,x,0);p.ne(h,slot,"hash_next")
        p.inc(j,j,8);p.set(tmp,64);p.lt(j,tmp,"hash");p.jmp("hash_found")
        p.mark("hash_next");p.inc(expected,expected);p.inc(base,base,64);p.set(tmp,4);p.eq(expected,tmp,"bad");p.jmp("hash_lane")
        p.mark("hash_found");p.inc(pos,pos,64);literal(b'"}')
    else:
        p.set(tmp,2);p.lt(mode,tmp,"hash_validate");p.inc(pos,pos,64);p.jmp("hash_done")
        p.mark("hash_validate")
        if bound:
            p.set(tmp,8);p.set(base,200);p.prefix(base,base,tmp,6);p.add(base,base,i)
            p.set(tmp,112);p.rule(base,base,tmp,111)
        else:
            p.set(tmp,112);p.rule(base,i,tmp,111)
        p.set(tmp,8);p.prefix(expected,base,tmp,5)
        p.set(tmp,1);p.lt(expected,tmp,"bad");p.set(tmp,3);p.lt(tmp,expected,"bad")
        p.inc(base,expected,-1);p.set(tmp,64);p.rule(base,base,tmp,111);p.set(j,0)
        p.mark("hash");p.add(tmp,base,j);p.set(x,8);p.prefix(h,tmp,x,6)
        p.add(tmp,pos,j);p.prefix(slot,tmp,x,0);p.ne(h,slot,"bad")
        p.inc(j,j,8);p.set(tmp,64);p.lt(j,tmp,"hash");p.inc(pos,pos,64);p.mark("hash_done");literal(b'"}')
    # Existing reference classification, then exact hash-index lookup.
    p.add(tmp,start,length);p.set(x,6);p.prefix(h,tmp,x,0);p.prefix(base,start,x,0)
    p.inc(tmp,length,6);p.op(9,slot,h,base,tmp,45)
    p.mask(tmp,slot,1);p.set(x,0);p.eq(tmp,x,"param");p.jmp("local_init")
    p.mark("param")
    p.set(x,6);p.prefix(h,start,x,0)
    p.set(tmp,int.from_bytes(b"para","little"));p.set(x,int.from_bytes(b"m:","little"));p.rule(tmp,tmp,x,24);p.ne(h,tmp,"bad")
    p.inc(start,start,6);p.jmp("param_init")
    for label,sr,br,missing in (("local",1,2,"param"),("param",3,4,"bad")):
        p.mark(label+"_init");p.count(cap,br);p.set(x,0);p.eq(cap,x,missing);p.inc(mask,cap,-1)
        p.rule(tmp,cap,mask,31);p.ne(tmp,x,"bad")
        p.set(j,0);p.rule(h,x,x,32)
        p.mark(label+"_hash");p.eq(j,length,label+"_probe_start")
        p.add(tmp,start,j);p.read(x,tmp,0);p.rule(h,h,x,30);p.inc(j,j);p.jmp(label+"_hash")
        p.mark(label+"_probe_start");p.rule(bucket,h,mask,31);p.set(slot,0)
        p.mark(label+"_probe");p.read(base,bucket,br);p.set(x,0);p.eq(base,x,missing)
        p.inc(base,base,-1);p.rule(base,base,x,37);p.inc(tmp,base,112);p.count(x,sr);p.lt(x,tmp,"bad")
        p.inc(tmp,base,8);p.read(x,tmp,sr);p.ne(x,length,label+"_collision");p.set(j,0)
        p.mark(label+"_match");p.eq(j,length,label+"_found")
        p.inc(tmp,base,9);p.add(tmp,tmp,j);p.read(h,tmp,sr);p.add(tmp,start,j);p.read(x,tmp,0)
        p.ne(h,x,label+"_collision");p.inc(j,j);p.jmp(label+"_match")
        p.mark(label+"_collision");p.inc(slot,slot);p.eq(slot,cap,"bad")
        p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp(label+"_probe")
        p.mark(label+"_found");p.set(tmp,8);p.prefix(h,base,tmp,sr);p.jmp("resolved")
    if scalar:
        p.mark("resolved");p.ne(h,expected,"bad");p.write(i,h,5);p.inc(i,i)
        p.set(tmp,0);p.eq(mode,tmp,"bare_finish");p.jmp("item")
        p.mark("finish");literal(b"]")
        p.mark("bare_finish");p.count(tmp,0);p.ne(pos,tmp,"bad")
        if verify:
            p.set(tmp,0);p.ne(mode,tmp,"mnemonic")
            p.read(h,tmp,5);p.set(tmp,2);p.read(x,tmp,5);p.rule(x,h,x,831);p.halt(x)
            p.mark("mnemonic");p.jmp("mnemonic_entry")
        else: p.set(x,1);p.halt(x)
    else:
        p.mark("resolved");p.set(tmp,2);p.lt(mode,tmp,"type_check")
        p.set(tmp,-1);p.eq(h,tmp,"bad");p.set(tmp,0);p.read(base,tmp,6)
        p.set(tmp,3);p.eq(mode,tmp,"call_place");p.rule(x,base,i,743);p.jmp("place")
        p.mark("call_place");p.rule(x,base,i,759)
        p.mark("place");p.set(tmp,-1);p.eq(x,tmp,"bad");p.add(tmp,i,i);p.write(tmp,h,5);p.inc(tmp,tmp);p.write(tmp,x,5);p.jmp("next")
        p.mark("type_check");p.ne(h,expected,"bad");p.mark("next");p.inc(i,i);p.jmp("item")
        p.mark("finish");literal(b"]");p.count(tmp,0);p.ne(pos,tmp,"bad")
        if bound:
            p.set(tmp,8);p.set(base,192);p.prefix(x,base,tmp,6);p.inc(x,x)
        else: p.set(x,1)
        p.halt(x)
    p.mark("bad");p.set(x,0);p.halt(x)
    return p


def cir_entry_signature_plan():
    # Exact type agreement between two already validated parameter slices.
    p=Plan()
    count,i,at,a,b,tmp,z,one,limit,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,3);p.set(tmp,14);p.rule(at,count,tmp,111)
    p.count(a,0);p.ne(at,a,"bad");p.count(b,1);p.ne(at,b,"bad")
    p.set(i,0);p.set(at,0)
    p.mark("item");p.eq(i,count,"done");p.read(a,at,0);p.read(b,at,1)
    p.eq(a,z,"bad");p.lt(limit,a,"bad");p.ne(a,b,"bad");p.inc(i,i);p.inc(at,at,14);p.jmp("item")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def cir_object_array_plan(owned=False):
    # Regions: packed array nodes, string arena, exact schema, output
    # rows (object, absolute field indexes), raw JSON. Optional ordered
    # string field and identifier validation. No per-object C projection.
    p=Plan()
    width,count,order,ident,span,i,item,end,k,pos,actual,event,step,tmp,row,field=range(16)
    p.set(tmp,1);p.lt(width,tmp,"bad");p.lt(tmp,ident,"bad");p.set(tmp,8);p.lt(tmp,width,"bad")
    p.lt(width,order,"bad");p.set(tmp,1);p.read(span,tmp,0);p.shr(span,span,32)
    p.times3(tmp,span,step);p.count(event,0);p.ne(tmp,event,"bad")
    p.set(tmp,2);p.read(event,tmp,0);p.mask(event,event,0xffffffff);p.ne(event,count,"bad")
    p.inc(tmp,width);p.rule(event,tmp,count,111);p.count(tmp,3)
    if owned:
        p.set(actual,0);p.ne(tmp,actual,"bad");p.set(tmp,1048576);p.lt(tmp,count,"bad")
        p.eq(event,actual,"reserve_done");p.set(tmp,8);p.rule(event,event,tmp,111);p.op(16,a=event,imm=3)
        p.mark("reserve_done")
    else: p.ne(event,tmp,"bad")
    def store(value):
        if owned:
            p.set(actual,8);p.op(23,a=row,b=value,c=actual,imm=3);p.inc(row,row,8)
        else: p.write(row,value,3);p.inc(row,row)
    p.set(i,0);p.set(item,1);p.set(row,0)
    p.mark("item");p.eq(i,count,"finish_rows");p.lt(item,span,"object");p.jmp("bad")
    p.mark("object");p.times3(tmp,item,step);p.read(actual,tmp,0);p.mask(actual,actual,0xffffffff)
    p.read(event,actual,4);p.set(actual,123);p.ne(event,actual,"bad")
    p.inc(tmp,tmp);p.read(end,tmp,0);p.shr(end,end,32);p.set(actual,0);p.eq(end,actual,"bad")
    p.add(end,item,end);p.lt(span,end,"bad")
    p.inc(tmp,tmp);p.read(event,tmp,0);p.mask(event,event,0xffffffff);p.ne(event,width,"bad")
    store(item);p.inc(k,item);p.set(pos,0);p.set(field,0)
    p.mark("field");p.sub(tmp,end,k);p.set(event,2);p.lt(tmp,event,"bad")
    p.times3(tmp,k,step);p.read(actual,tmp,0);p.shr(actual,actual,32)
    p.set(event,0);p.eq(actual,event,"bad");p.read(step,actual,1);p.eq(step,event,"bad")
    p.read(step,pos,2);p.eq(step,event,"bad")
    p.pair(event,actual,pos,191,1,2);p.shr(step,event,8);p.mask(event,event,255)
    p.inc(k,k);store(k)
    p.inc(tmp,tmp,4);p.read(actual,tmp,0);p.shr(actual,actual,32);p.set(tmp,0);p.eq(actual,tmp,"bad")
    p.add(k,k,actual);p.lt(end,k,"bad");p.inc(field,field);p.eq(field,width,"last")
    p.set(tmp,3);p.ne(event,tmp,"bad");p.add(pos,pos,step);p.inc(pos,pos);p.jmp("field")
    p.mark("last");p.set(tmp,1);p.ne(event,tmp,"bad");p.ne(k,end,"bad")
    p.mov(item,end);p.inc(i,i);p.jmp("item")
    p.mark("finish_rows");p.ne(item,span,"bad");p.set(tmp,0);p.eq(order,tmp,"done")
    p.set(i,0);p.set(row,0);p.set(k,0) # previous text offset
    p.mark("order");p.eq(i,count,"done");p.add(tmp,row,order)
    if owned: p.set(step,8);p.rule(tmp,tmp,step,111);p.prefix(actual,tmp,step,3)
    else: p.read(actual,tmp,3)
    p.times3(tmp,actual,step);p.read(actual,tmp,0);p.shr(actual,actual,32);p.set(tmp,0);p.eq(actual,tmp,"bad")
    p.read(event,actual,1);p.eq(event,tmp,"bad");p.eq(ident,tmp,"compare")
    p.set(field,0)
    p.mark("identifier");p.add(tmp,actual,field);p.read(event,tmp,1);p.set(tmp,0);p.eq(event,tmp,"compare")
    p.rule(step,event,field,145);p.set(tmp,1);p.ne(step,tmp,"bad");p.inc(field,field);p.jmp("identifier")
    p.mark("compare");p.set(tmp,0);p.eq(i,tmp,"next")
    p.pair(event,k,actual,151,1,1);p.mask(event,event,255);p.set(tmp,1);p.ne(event,tmp,"bad")
    p.mark("next");p.mov(k,actual);p.inc(i,i);p.add(row,row,width);p.inc(row,row);p.jmp("order")
    p.mark("done");p.set(tmp,1);p.halt(tmp)
    p.mark("bad");p.set(tmp,0);p.halt(tmp)
    return p


def cir_block_frame_plan():
    # Validated 5-word block rows -> dense name slots and cumulative
    # AMD64 frame bases, using existing checked offset and rehash rules.
    # Regions: nodes, rows, strings, writable byte slots, writable u32 bases.
    p=Plan()
    count,i,row,offset,at,tag,name,length,src,k,end,tmp,x,z,one,eight=range(16)
    p.set(z,0);p.set(one,1);p.set(eight,8)
    p.set(tmp,5);p.rule(x,count,tmp,111);p.count(tmp,1);p.ne(x,tmp,"bad")
    p.set(tmp,112);p.rule(x,count,tmp,111);p.count(tmp,3);p.ne(x,tmp,"bad")
    p.count(tmp,4);p.ne(tmp,count,"bad")
    p.set(i,0);p.set(row,0);p.set(offset,0);p.set(at,0)
    p.mark("item");p.eq(i,count,"done");p.write(i,offset,4)
    p.inc(tmp,row);p.read(name,tmp,1);p.times3(tmp,name,x);p.read(src,tmp,0);p.shr(src,src,32);p.eq(src,z,"bad")
    p.inc(tmp,tmp);p.read(length,tmp,0);p.mask(length,length,0xffffffff)
    p.set(tmp,3);p.lt(length,tmp,"bad");p.set(tmp,98);p.lt(tmp,length,"bad");p.inc(length,length,-2)
    p.mov(k,at);p.inc(end,at,112)
    p.mark("clear");p.eq(k,end,"store");p.op(23,a=k,b=z,c=eight,imm=3);p.inc(k,k,8);p.jmp("clear")
    p.mark("store");p.op(23,a=at,b=i,c=eight,imm=3);p.inc(tmp,at,8);p.write(tmp,length,3);p.inc(tmp,tmp)
    p.op(24,a=src,b=tmp,c=length,imm=0x32)
    for j in (3,2): # parameters, then operations
        p.inc(tmp,row,j);p.read(tag,tmp,1);p.times3(tmp,tag,x);p.inc(tmp,tmp,2);p.read(tag,tmp,0);p.mask(tag,tag,0xffffffff)
        p.rule(offset,offset,tag,743);p.set(tmp,-1);p.eq(offset,tmp,"bad")
    p.inc(at,at,112);p.inc(row,row,5);p.inc(i,i);p.jmp("item")
    p.mark("done");p.inc(offset,offset);p.halt(offset)
    p.mark("bad");p.halt(z)
    return p


def cir_exports_plan():
    # Function rows with validated ordered names, entrypoint array,
    # common string arena and raw JSON. Exact ordered selection of
    # exports and consumption of every entry, without a host cursor.
    p=Plan()
    count,ix,row,entry,end,at,name,txt,flag,selected,step,tmp,x,one,z,scan=range(16)
    p.set(z,0);p.set(one,1);p.set(tmp,4);p.rule(x,count,tmp,111);p.count(tmp,1);p.ne(x,tmp,"bad")
    p.read(end,one,2);p.shr(end,end,32);p.times3(tmp,end,x);p.count(x,2);p.ne(tmp,x,"bad")
    p.set(tmp,2);p.read(tmp,tmp,2);p.mask(tmp,tmp,0xffffffff);p.eq(tmp,z,"bad")
    p.set(ix,0);p.set(row,0);p.set(entry,1)
    p.mark("function");p.eq(ix,count,"finish")
    p.inc(tmp,row,1);p.read(at,tmp,1);p.times3(tmp,at,x);p.read(flag,tmp,0);p.mask(flag,flag,0xffffffff);p.read(flag,flag,4)
    p.inc(tmp,row,2);p.read(at,tmp,1);p.times3(tmp,at,x);p.read(name,tmp,0);p.shr(name,name,32);p.eq(name,z,"bad")
    p.set(selected,0);p.eq(entry,end,"decision")
    p.lt(end,entry,"bad");p.times3(at,entry,tmp);p.read(txt,at,2);p.shr(txt,txt,32);p.eq(txt,z,"decision")
    p.set(scan,0)
    p.mark("equal");p.add(tmp,name,scan);p.read(x,tmp,3);p.add(tmp,txt,scan);p.read(step,tmp,3)
    p.ne(x,step,"decision");p.eq(x,z,"selected");p.inc(scan,scan);p.jmp("equal")
    p.mark("selected");p.set(selected,1)
    p.mark("decision");p.op(9,step,flag,selected,one,43);p.eq(step,z,"bad");p.set(tmp,2);p.ne(step,tmp,"next")
    p.times3(at,entry,tmp);p.inc(at,at);p.read(tmp,at,2);p.shr(tmp,tmp,32);p.eq(tmp,z,"bad");p.add(entry,entry,tmp);p.lt(end,entry,"bad")
    p.mark("next");p.inc(ix,ix);p.inc(row,row,4);p.jmp("function")
    p.mark("finish");p.ne(entry,end,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_mixed_recipe_rows(owned=False):
    # Modes 0 operation array, 1 single terminator. Exact schemas in five
    # 129-byte lanes: op, call, return, jump, branch. Eight-word rows carry
    # object offset, arity and six field offsets (unused fields zero).
    p=Plan()
    mode,count,span,i,item,end,k,pos,actual,event,step,tmp,row,field,width,x=range(16)
    p.set(tmp,1);p.lt(tmp,mode,"bad");p.read(span,tmp,0);p.shr(span,span,32)
    p.times3(tmp,span,step);p.count(event,0);p.ne(tmp,event,"bad")
    p.set(tmp,8);p.rule(event,count,tmp,111);p.count(tmp,3)
    if owned:
        p.set(x,0);p.ne(tmp,x,"bad");p.count(tmp,5);p.ne(tmp,x,"bad")
        p.set(tmp,1048576);p.lt(tmp,count,"bad");p.eq(count,x,"reserve_done")
        p.set(tmp,64);p.rule(event,count,tmp,111);p.op(16,a=event,imm=3)
        p.set(tmp,24);p.rule(event,count,tmp,111);p.op(16,a=event,imm=5)
        p.mark("reserve_done")
    else: p.ne(event,tmp,"bad")
    def store(value):
        if owned:
            scratch=x if value!=x else actual
            p.set(scratch,8);p.op(23,a=row,b=value,c=scratch,imm=3);p.inc(row,row,8)
        else: p.write(row,value,3);p.inc(row,row)
    p.set(tmp,0);p.eq(mode,tmp,"array");p.set(tmp,1);p.ne(count,tmp,"bad");p.set(item,0);p.jmp("init")
    p.mark("array");p.set(tmp,2);p.read(event,tmp,0);p.mask(event,event,0xffffffff);p.ne(event,count,"bad");p.set(item,1)
    p.mark("init");p.set(row,0);p.set(i,0)
    p.mark("item");p.eq(i,count,"finish");p.lt(item,span,"object");p.jmp("bad")
    p.mark("object");p.times3(tmp,item,step);p.read(actual,tmp,0);p.mask(actual,actual,0xffffffff)
    p.read(event,actual,4);p.set(actual,123);p.ne(event,actual,"bad")
    p.inc(tmp,tmp);p.read(end,tmp,0);p.shr(end,end,32);p.set(actual,0);p.eq(end,actual,"bad")
    p.add(end,item,end);p.lt(span,end,"bad");p.inc(tmp,tmp);p.read(width,tmp,0);p.mask(width,width,0xffffffff)
    p.set(tmp,0);p.eq(mode,tmp,"op")
    for w,lane in ((2,2),(3,3),(6,4)):
        p.set(tmp,w);p.eq(width,tmp,"lane"+str(lane))
    p.jmp("bad")
    p.mark("op");p.set(tmp,5);p.eq(width,tmp,"lane0");p.set(tmp,6);p.eq(width,tmp,"lane1");p.jmp("bad")
    for lane in range(5):
        p.mark("lane"+str(lane));p.set(pos,129*lane);p.jmp("schema")
    p.mark("schema");store(item);store(width)
    p.inc(k,item);p.set(field,0)
    p.mark("field");p.sub(tmp,end,k);p.set(event,2);p.lt(tmp,event,"bad")
    p.times3(tmp,k,step);p.read(actual,tmp,0);p.shr(actual,actual,32)
    p.set(event,0);p.eq(actual,event,"bad");p.read(step,actual,1);p.eq(step,event,"bad")
    p.read(step,pos,2);p.eq(step,event,"bad")
    p.pair(event,actual,pos,191,1,2);p.shr(step,event,8);p.mask(event,event,255)
    p.inc(k,k);store(k)
    p.inc(tmp,tmp,4);p.read(actual,tmp,0);p.shr(actual,actual,32);p.set(tmp,0);p.eq(actual,tmp,"bad")
    p.add(k,k,actual);p.lt(end,k,"bad");p.inc(field,field);p.eq(field,width,"last")
    p.set(tmp,3);p.ne(event,tmp,"bad");p.add(pos,pos,step);p.inc(pos,pos);p.jmp("field")
    p.mark("last");p.set(tmp,1);p.ne(event,tmp,"bad");p.ne(k,end,"bad")
    p.set(tmp,6);p.set(x,0)
    p.mark("pad");p.eq(field,tmp,"next");store(x);p.inc(field,field);p.jmp("pad")
    p.mark("next");p.mov(item,end);p.inc(i,i);p.jmp("item")
    p.mark("finish");p.ne(item,span,"bad")
    if owned: p.jmp("preflight_entry")
    else: p.set(tmp,1);p.halt(tmp)
    p.mark("bad");p.set(tmp,0);p.halt(tmp)
    return p


def cir_recipe_preflight(owned=False):
    # Rows, packed nodes, strings, raw JSON, 3 registered hash lanes,
    # writable recipe triples (semantic, lowering, output type).
    p=Plan()
    mode,count,result,i,row,width,delta,at,pos,n,tag,recipe,tmp,x,y,k=range(16)
    rows,nodes,strings,raw,hashes=(3,0,1,4,6) if owned else (0,1,2,3,4)
    if owned: p.set(tmp,0);p.read(result,tmp,7)
    p.set(tmp,1);p.lt(tmp,mode,"bad");p.set(tmp,64 if owned else 8);p.rule(x,count,tmp,111);p.count(tmp,rows);p.ne(x,tmp,"bad")
    if owned: p.set(tmp,24);p.rule(x,count,tmp,111)
    else: p.times3(x,count,tmp)
    p.count(tmp,5);p.ne(x,tmp,"bad");p.set(i,0);p.set(row,0)
    def read_row(dst,offset):
        if owned: p.set(x,8);p.rule(at,offset,x,111);p.prefix(dst,at,x,rows)
        else: p.read(dst,offset,rows)
    def store_recipe(offset,value):
        if owned: p.set(x,8);p.rule(y,offset,x,111);p.op(23,a=y,b=value,c=x,imm=5)
        else: p.write(offset,value,5)
    def node_field(field):
        p.inc(at,row,field);p.add(at,at,delta);read_row(at,at);p.times3(at,at,tmp)
    def text_field(field):
        node_field(field);p.read(pos,at,nodes);p.shr(pos,pos,32);p.set(tmp,0);p.eq(pos,tmp,"bad")
        p.inc(at,at);p.read(n,at,nodes);p.mask(n,n,0xffffffff);p.set(tmp,2);p.lt(n,tmp,"bad");p.inc(n,n,-2)
    def array_field(field,extent=None):
        node_field(field);p.read(pos,at,nodes);p.mask(pos,pos,0xffffffff);p.read(tmp,pos,raw);p.set(x,91);p.ne(tmp,x,"bad")
        p.inc(at,at,2);p.read(n,at,nodes);p.mask(n,n,0xffffffff)
        if extent is not None: p.set(tmp,extent);p.ne(n,tmp,"bad")
    p.mark("item");p.eq(i,count,"done");p.inc(tmp,row);read_row(width,tmp);p.set(delta,0)
    p.set(tmp,0);p.ne(mode,tmp,"term")
    p.set(tmp,6);p.ne(width,tmp,"op_fields");p.set(delta,1)
    p.mark("op_fields")
    # Effects, id, inputs, op, outputs (offset +1 for calls).
    array_field(2,0)
    text_field(3);p.set(tmp,0);p.eq(n,tmp,"bad");p.set(k,0)
    p.mark("id");p.eq(k,n,"family");p.add(tmp,pos,k);p.read(x,tmp,strings);p.rule(y,x,k,145)
    p.set(tmp,1);p.ne(y,tmp,"bad");p.inc(k,k);p.jmp("id")
    p.mark("family");text_field(5)
    p.set(x,0);p.set(y,0);p.set(k,0);p.set(tmp,6);p.lt(n,tmp,"classop");p.prefix(k,pos,tmp,strings)
    p.set(tmp,9);p.ne(n,tmp,"classop");p.set(tmp,8);p.prefix(x,pos,tmp,strings);p.inc(tmp,pos,8);p.read(y,tmp,strings)
    p.mark("classop");p.op(9,tag,x,y,k,46)
    array_field(4);p.rule(recipe,tag,n,799);p.set(tmp,-1);p.eq(recipe,tmp,"bad")
    p.mask(x,recipe,255);p.set(tmp,5);p.eq(width,tmp,"normal");p.set(tmp,9);p.jmp("schema")
    p.mark("normal");p.set(tmp,10)
    p.mark("schema");p.ne(x,tmp,"bad");p.times3(k,i,tmp);p.shr(recipe,recipe,8);store_recipe(k,recipe)
    p.rule(recipe,tag,n,775);p.inc(k,k);store_recipe(k,recipe)
    # One canonical output value port. Packed node index is checked
    # before reading its bounded raw object and exact registered hash.
    array_field(6,1);p.inc(at,at);p.read(pos,at,nodes);p.mask(pos,pos,0xffffffff)
    p.inc(at,at);p.read(n,at,nodes);p.mask(n,n,0xffffffff);p.set(tmp,97);p.ne(n,tmp,"bad")
    prefix=b'{"name":"value","type_sha256":"'
    for off in range(0,len(prefix),4):
        chunk=prefix[off:off+4];p.set(tmp,len(chunk));p.prefix(x,pos,tmp,raw);p.set(tmp,int.from_bytes(chunk,"little"));p.ne(x,tmp,"bad");p.inc(pos,pos,len(chunk))
    p.set(tag,1);p.set(k,0)
    p.mark("hash_lane");p.set(n,0)
    p.mark("hash");p.add(at,pos,n);p.set(tmp,8);p.prefix(x,at,tmp,raw);p.add(at,k,n);p.prefix(y,at,tmp,hashes)
    p.ne(x,y,"hash_next");p.inc(n,n,8);p.set(tmp,64);p.lt(n,tmp,"hash");p.jmp("hash_found")
    p.mark("hash_next");p.inc(tag,tag);p.inc(k,k,64);p.set(tmp,4);p.eq(tag,tmp,"bad");p.jmp("hash_lane")
    p.mark("hash_found");p.inc(pos,pos,64);p.set(tmp,2);p.prefix(x,pos,tmp,raw);p.set(tmp,32034);p.ne(x,tmp,"bad")
    p.times3(k,i,tmp);p.inc(k,k,2);store_recipe(k,tag);p.jmp("next")
    # Terminator width selects exact kind field; validation recipe's schema
    # must agree. Branch targets are compared before effects execute.
    p.mark("term");p.set(tmp,2);p.eq(width,tmp,"return");p.set(tmp,3);p.eq(width,tmp,"jump")
    p.set(tmp,6);p.ne(width,tmp,"bad");p.set(delta,3);p.jmp("term_kind")
    p.mark("return");p.set(delta,0);p.jmp("term_kind")
    p.mark("jump");p.set(delta,1)
    p.mark("term_kind");text_field(2);p.set(tmp,0);p.eq(n,tmp,"bad");p.set(tmp,8);p.lt(tmp,n,"bad")
    p.prefix(x,pos,n,strings);p.set(tmp,0);p.rule(tag,x,tmp,48);p.rule(recipe,tag,result,807)
    p.set(tmp,-1);p.eq(recipe,tmp,"bad");p.mask(x,recipe,255)
    p.set(tmp,2);p.eq(width,tmp,"ret_schema");p.set(tmp,3);p.eq(width,tmp,"jump_schema");p.set(tmp,14);p.jmp("term_schema")
    p.mark("ret_schema");p.set(tmp,12);p.jmp("term_schema")
    p.mark("jump_schema");p.set(tmp,13)
    p.mark("term_schema");p.ne(x,tmp,"bad");p.times3(k,i,tmp);p.shr(recipe,recipe,8);store_recipe(k,recipe)
    p.set(tmp,0);p.rule(recipe,tag,tmp,751);p.inc(k,k);store_recipe(k,recipe);p.inc(k,k);store_recipe(k,tmp)
    p.set(tmp,6);p.ne(width,tmp,"next")
    # Branch true/false name comparison. Both must be actual strings,
    # and their exact text must differ; target existence is a later effect.
    p.set(delta,0);text_field(4);p.mov(y,pos);text_field(7)
    p.set(k,0)
    p.mark("different");p.add(tmp,y,k);p.read(x,tmp,strings);p.add(tmp,pos,k);p.read(at,tmp,strings)
    p.ne(x,at,"next");p.set(tmp,0);p.eq(x,tmp,"bad");p.inc(k,k);p.jmp("different")
    p.mark("next");p.inc(i,i);p.inc(row,row,8);p.jmp("item")
    p.mark("done");p.set(tmp,1);p.halt(tmp)
    p.mark("bad");p.set(tmp,0);p.halt(tmp)
    return p


def append_plan(p,other,entry,prefix):
    p.mark(entry)
    offset=len(p.code)
    for name,pc in other.labels.items():
        p.labels[prefix+name]=offset+pc
    for op,d,a,b,c,imm,note in other.code:
        if op in (10,11,12,13) and isinstance(imm,str): imm=prefix+imm
        p.code.append((op,d,a,b,c,imm,note))


def cir_scalar_effect_verified():
    p=cir_arguments_plan(scalar=True,verify=True)
    append_plan(p,cir_mnemonic_plan(True),"mnemonic_entry","mnemonic_")
    return p


def cir_recipe_owned():
    p=cir_mixed_recipe_rows(True)
    append_plan(p,cir_recipe_preflight(True),"preflight_entry","preflight_")
    return p


def cir_local_index_plan(owned=False):
    # Predeclare exact operation IDs in private slots with an UNBOUND
    # sentinel. A later continuation publishes types in program order.
    # Region 0 recipe rows, 1 nodes, 2 strings, 3 slots, 4 buckets.
    p=Plan()
    count,reserved,i,row,at,pos,n,base,h,bucket,mask,j,old,tmp,x,y=range(16)
    p.set(tmp,8);p.rule(x,count,tmp,111);p.count(tmp,0);p.ne(x,tmp,"bad")
    if owned:
        # Resolve the reserved parameter name using the checked index
        # in grants 5/6, eliminating the host's separate lookup.
        p.set(tmp,0);p.set(reserved,0);p.count(mask,6);p.eq(mask,tmp,"allocate")
        p.inc(x,mask,-1);p.rule(y,mask,x,31);p.ne(y,tmp,"bad");p.mov(mask,x)
        # build the 64-bit hash via the existing FNV rule (imm is u32).
        p.rule(h,tmp,tmp,32)
        for byte in b"value": p.set(x,byte);p.rule(h,h,x,30)
        p.rule(bucket,h,mask,31);p.set(j,0)
        p.mark("reserved_probe");p.read(old,bucket,6);p.eq(old,tmp,"allocate")
        p.inc(base,old,-1);p.rule(base,base,tmp,37);p.inc(at,base,112);p.count(x,5);p.lt(x,at,"bad")
        p.inc(at,base,8);p.read(x,at,5);p.set(y,5);p.ne(x,y,"reserved_collision")
        p.inc(at,at);p.set(y,4);p.prefix(x,at,y,5);p.set(y,int.from_bytes(b"valu","little"));p.ne(x,y,"reserved_collision")
        p.inc(at,at,4);p.read(x,at,5);p.set(y,101);p.ne(x,y,"reserved_collision")
        p.set(reserved,1);p.jmp("allocate")
        p.mark("reserved_collision");p.inc(j,j);p.lt(mask,j,"bad");p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("reserved_probe")
        p.mark("allocate");fresh_scope_owners(p,count,i,x,y,tmp,3,4)
        p.count(mask,4);p.shr(mask,mask,2)
    else:
        p.set(tmp,112);p.rule(x,count,tmp,111);p.count(tmp,3);p.ne(x,tmp,"bad")
        p.count(mask,4)
    p.set(tmp,0);p.eq(mask,tmp,"bad");p.inc(x,mask,-1)
    p.rule(y,mask,x,31);p.ne(y,tmp,"bad");p.shr(y,mask,1);p.lt(y,count,"bad");p.mov(mask,x)
    p.set(i,0);p.set(row,0);p.set(base,0)
    p.mark("item");p.eq(i,count,"done")
    p.inc(at,row);p.read(x,at,0);p.set(tmp,6);p.eq(x,tmp,"call");p.set(tmp,5);p.ne(x,tmp,"bad")
    p.inc(at,row,3);p.jmp("id")
    p.mark("call");p.inc(at,row,4)
    p.mark("id");p.read(at,at,0);p.times3(at,at,tmp);p.read(pos,at,1);p.shr(pos,pos,32)
    p.set(tmp,0);p.eq(pos,tmp,"bad");p.inc(at,at);p.read(n,at,1);p.mask(n,n,0xffffffff)
    p.set(tmp,3);p.lt(n,tmp,"bad");p.inc(n,n,-2);p.set(tmp,96);p.lt(tmp,n,"bad")
    p.set(tmp,0);p.eq(reserved,tmp,"hash_init");p.set(tmp,5);p.ne(n,tmp,"hash_init")
    p.prefix(x,pos,tmp,2);p.set(tmp,int.from_bytes(b"para","little"));p.set(y,109);p.rule(tmp,tmp,y,24);p.eq(x,tmp,"bad")
    p.mark("hash_init");p.set(j,0);p.set(tmp,0);p.rule(h,tmp,tmp,32)
    p.mark("hash");p.eq(j,n,"seek");p.add(at,pos,j);p.read(x,at,2);p.rule(h,h,x,30);p.inc(j,j);p.jmp("hash")
    p.mark("seek");p.rule(bucket,h,mask,31);p.set(y,0)
    p.mark("probe")
    if owned: p.add(at,bucket,bucket);p.add(at,at,at);p.op(19,old,at,imm=4)
    else: p.read(old,bucket,4)
    p.set(tmp,0);p.eq(old,tmp,"insert")
    p.lt(i,old,"bad");p.inc(old,old,-1);p.rule(old,old,tmp,37);p.inc(at,old,8);p.read(x,at,3);p.ne(x,n,"collision")
    p.set(j,0)
    p.mark("compare");p.eq(j,n,"bad");p.inc(at,old,9);p.add(at,at,j);p.read(x,at,3);p.add(at,pos,j);p.read(tmp,at,2)
    p.ne(x,tmp,"collision");p.inc(j,j);p.jmp("compare")
    p.mark("collision");p.inc(y,y);p.lt(mask,y,"bad");p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
    p.mark("insert");p.set(tmp,-1);p.set(x,8);p.op(23,a=base,b=tmp,c=x,imm=3)
    p.inc(at,base,8);p.write(at,n,3);p.inc(at,at);p.op(24,a=pos,b=at,c=n,imm=0x32)
    p.inc(i,i)
    if owned: p.add(at,bucket,bucket);p.add(at,at,at);p.op(22,a=at,b=i,imm=4)
    else: p.write(bucket,i,4)
    p.inc(row,row,8);p.inc(base,base,112);p.jmp("item")
    p.mark("done")
    if owned: p.count(tmp,4);p.shr(tmp,tmp,3);p.halt(tmp)
    else: p.set(tmp,1);p.halt(tmp)
    p.mark("bad");p.set(tmp,0);p.halt(tmp)
    return p


def cir_effect_continuation(paired=False):
    # Region 0 recipe triples, 1 dense slot words, 2 continuation.
    # State [cursor, remaining recipe, pending effect, reply]. Return
    # 1 complete, 64..68 effect request, zero rejection. All local type
    # publication belongs here and cannot precede a successful reply.
    p=Plan()
    count,mode,i,word,pending,reply,row,tag,step,at,tmp,x,z,one,*_=range(16)
    def get(reg,k): p.set(tmp,k);p.read(reg,tmp,2)
    def put(k,reg): p.set(tmp,k);p.write(tmp,reg,2)
    p.set(z,0);p.set(one,1);p.lt(one,mode,"bad")
    p.times3(x,count,tmp);p.count(tmp,0);p.ne(x,tmp,"bad")
    p.count(tmp,2);p.set(x,4);p.ne(tmp,x,"bad")
    p.ne(mode,z,"state");p.set(x,14);p.rule(x,count,x,111);p.count(tmp,1);p.ne(tmp,x,"bad")
    p.mark("state");get(i,0);get(word,1);get(pending,2);get(reply,3)
    p.lt(count,i,"bad");p.eq(pending,z,"fresh");p.ne(reply,one,"bad")
    p.set(x,64);p.lt(pending,x,"bad");p.set(x,68);p.lt(x,pending,"bad");p.mask(x,word,255);p.ne(pending,x,"bad")
    p.shr(word,word,8)
    if paired:
        # In terminator mode the two branch edges are one transaction.
        p.eq(mode,z,"reply_done");p.set(x,67);p.ne(pending,x,"reply_done")
        p.mask(x,word,255);p.set(tmp,68);p.ne(x,tmp,"bad");p.shr(word,word,8)
        p.mark("reply_done")
    put(1,word);put(2,z);put(3,z);p.jmp("execute")
    p.mark("fresh");p.ne(word,z,"bad");p.ne(reply,z,"bad")
    p.mark("next");p.eq(i,count,"complete");p.times3(row,i,tmp);p.read(word,row,0);p.eq(word,z,"bad")
    p.mark("execute");p.eq(i,count,"bad");p.eq(word,z,"term_done")
    p.mask(step,word,255);p.set(x,64);p.lt(step,x,"bad");p.set(x,68);p.lt(x,step,"bad")
    p.ne(mode,z,"request");p.ne(step,x,"request")
    # Final bind effect: must be last, and slot must still be UNBOUND.
    p.shr(x,word,8);p.ne(x,z,"bad");p.times3(row,i,tmp);p.inc(row,row,2);p.read(tag,row,0)
    p.lt(tag,one,"bad");p.set(x,3);p.lt(x,tag,"bad")
    p.set(x,14);p.rule(at,i,x,111);p.read(x,at,1);p.set(tmp,-1);p.ne(x,tmp,"bad");p.write(at,tag,1)
    p.jmp("advance")
    p.mark("term_done");p.eq(mode,z,"bad")
    p.mark("advance");p.inc(i,i);put(0,i);put(1,z);p.jmp("next")
    p.mark("request")
    if paired:
        p.eq(mode,z,"request_ready");p.set(x,68);p.eq(step,x,"bad")
        p.set(x,67);p.ne(step,x,"request_ready");p.shr(x,word,8);p.set(tmp,68);p.ne(x,tmp,"bad")
        p.mark("request_ready")
    put(0,i);put(1,word);put(2,step);p.halt(step)
    p.mark("complete");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_scalar_literal_plan():
    # Region0 raw input array, region1 mnemonic, region2 three hash lanes.
    # Input type. AILIG validates exact form, suffix, numeric range and type.
    p=Plan()
    tag,pos,n,at,x,y,tmp,j,base,number,byte,z,one,*_=range(16)
    def literal(text,region=0,cursor=pos):
        for off in range(0,len(text),4):
            chunk=text[off:off+4];p.set(tmp,len(chunk));p.prefix(x,cursor,tmp,region)
            p.set(tmp,int.from_bytes(chunk,"little"));p.ne(x,tmp,"bad");p.inc(cursor,cursor,len(chunk))
    p.set(z,0);p.set(one,1);p.lt(tag,one,"bad");p.set(tmp,3);p.lt(tmp,tag,"bad")
    p.count(tmp,2);p.set(x,192);p.ne(tmp,x,"bad")
    p.set(pos,0);literal(b"const.",1);p.eq(tag,one,"bool_name")
    p.set(tmp,2);p.eq(tag,tmp,"u32_name");literal(b"u64",1);p.jmp("mnemonic_end")
    p.mark("u32_name");literal(b"u32",1);p.jmp("mnemonic_end")
    p.mark("bool_name");literal(b"bool",1)
    p.mark("mnemonic_end");p.count(tmp,1);p.ne(pos,tmp,"bad")
    p.set(pos,0);literal(b'[{"literal":');p.eq(tag,one,"boolean")
    p.set(number,0);p.set(n,0)
    p.mark("digit");p.read(byte,pos,0);p.set(tmp,44);p.eq(byte,tmp,"numeric_end")
    p.op(9,tmp,tag,byte,number,159);p.eq(tmp,z,"bad");p.rule(number,number,byte,98)
    p.inc(pos,pos);p.inc(n,n);p.jmp("digit")
    p.mark("numeric_end");p.eq(n,z,"bad");p.jmp("port")
    p.mark("boolean");p.read(x,pos,0);p.set(tmp,116);p.eq(x,tmp,"true")
    literal(b"false");p.jmp("port")
    p.mark("true");literal(b"true")
    p.mark("port");literal(b',"name":"literal","type_sha256":"')
    p.inc(base,tag,-1);p.set(tmp,64);p.rule(base,base,tmp,111);p.set(j,0)
    p.mark("hash");p.add(at,base,j);p.set(tmp,8);p.prefix(x,at,tmp,2)
    p.add(at,pos,j);p.prefix(y,at,tmp,0);p.ne(x,y,"bad");p.inc(j,j,8);p.set(tmp,64);p.lt(j,tmp,"hash")
    p.inc(pos,pos,64);literal(b'"}]');p.count(tmp,0);p.ne(pos,tmp,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def cir_target_signature_plan(entry=False,source_arena=False):
    # Input record count, parameter count, argument count, result, mode.
    # Regions query bytes, dense symbol slots, bucket index, signature
    # words, output [record ID, parameter first/count, result].
    # Mode 0 verifies an edge/call contract, mode 1 resolves entry.
    p=Plan()
    used,params,argc,result,mode,n,cap,mask,h,i,bucket,slot,base,tmp,x,y=range(16)
    if not source_arena:
        p.set(tmp,1);p.lt(tmp,mode,"bad")
    p.count(n,0)
    p.set(tmp,0);p.eq(tmp,n,"bad");p.set(tmp,96);p.lt(tmp,n,"bad")
    p.set(tmp,1048576);p.lt(tmp,used,"bad");p.lt(tmp,params,"bad")
    p.add(x,used,used);p.count(tmp,3);p.ne(x,tmp,"bad")
    p.set(tmp,112);p.rule(x,used,tmp,111);p.count(tmp,1);p.ne(x,tmp,"bad")
    if not entry:
        p.set(tmp,4);p.count(x,4);p.ne(tmp,x,"bad")
    p.count(cap,2);p.set(tmp,0);p.eq(cap,tmp,"bad");p.inc(mask,cap,-1)
    p.rule(x,cap,mask,31);p.ne(x,tmp,"bad");p.shr(x,cap,1);p.lt(x,used,"bad")
    p.set(i,0);p.rule(h,tmp,tmp,32)
    p.mark("hash");p.eq(i,n,"seek");p.read(x,i,0);p.rule(h,h,x,30);p.inc(i,i);p.jmp("hash")
    p.mark("seek");p.rule(bucket,h,mask,31);p.set(y,0)
    p.mark("probe");p.read(slot,bucket,2);p.set(tmp,0);p.eq(slot,tmp,"bad");p.lt(used,slot,"bad")
    p.inc(slot,slot,-1);p.rule(base,slot,tmp,37);p.inc(tmp,base,8);p.read(x,tmp,1);p.ne(x,n,"collision")
    p.set(i,0)
    p.mark("match");p.eq(i,n,"found");p.inc(tmp,base,9);p.add(tmp,tmp,i);p.read(x,tmp,1);p.read(tmp,i,0)
    p.ne(x,tmp,"collision");p.inc(i,i);p.jmp("match")
    p.mark("collision");p.inc(y,y);p.eq(y,cap,"bad");p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
    p.mark("found");p.set(tmp,8);p.prefix(x,base,tmp,1);p.ne(x,slot,"bad")
    p.add(base,slot,slot);p.read(h,base,3);p.inc(base,base);p.read(x,base,3)
    p.mask(i,x,0xffffffff);p.shr(n,x,32);p.lt(params,i,"bad");p.sub(tmp,params,i);p.lt(tmp,n,"bad")
    if entry:
        # Region5 expected function parameter words; region6 complete target
        # parameter arena. Return ID+1 only after exact type agreement.
        p.set(tmp,3);p.lt(tmp,h,"bad")
        if source_arena:
            # argc=source record ID, result=source record count,
            # mode=source parameter count. Region4 source signatures.
            p.set(tmp,1048576);p.lt(tmp,result,"bad");p.lt(tmp,mode,"bad")
            p.lt(argc,result,"source_record");p.jmp("bad")
            p.mark("source_record");p.add(x,result,result);p.count(tmp,4);p.ne(x,tmp,"bad")
            p.add(base,argc,argc);p.inc(base,base);p.read(x,base,4)
            p.shr(argc,x,32);p.ne(argc,n,"bad");p.mask(base,x,0xffffffff)
            p.lt(mode,base,"bad");p.sub(tmp,mode,base);p.lt(tmp,argc,"bad")
            p.set(tmp,14);p.rule(x,mode,tmp,111);p.count(y,5);p.ne(x,y,"bad")
            p.rule(base,base,tmp,111)
        else:
            p.ne(argc,n,"bad");p.set(tmp,14);p.rule(x,argc,tmp,111);p.count(y,5);p.ne(x,y,"bad")
        p.rule(x,params,tmp,111);p.count(y,6);p.ne(x,y,"bad")
        p.rule(i,i,tmp,111)
        if not source_arena: p.set(base,0)
        p.set(y,0)
        p.mark("entry_type");p.eq(y,argc,"entry_done");p.read(x,base,5);p.read(h,i,6)
        p.set(tmp,1);p.lt(x,tmp,"bad");p.set(tmp,3);p.lt(tmp,x,"bad");p.ne(x,h,"bad")
        p.inc(y,y);p.inc(base,base,14);p.inc(i,i,14);p.jmp("entry_type")
        p.mark("entry_done");p.inc(slot,slot);p.halt(slot)
    else:
        p.set(tmp,3);p.lt(tmp,h,"bad");p.set(tmp,0);p.ne(mode,tmp,"publish");p.ne(argc,n,"bad")
        p.eq(result,tmp,"publish");p.ne(result,h,"bad")
        p.mark("publish");p.set(tmp,0);p.write(tmp,slot,4);p.inc(tmp,tmp);p.write(tmp,i,4)
        p.inc(tmp,tmp);p.write(tmp,n,4);p.inc(tmp,tmp);p.write(tmp,h,4);p.set(tmp,1);p.halt(tmp)
    p.mark("bad");p.set(tmp,0);p.halt(tmp)
    return p


def records_csr_append_plan(owned=False):
    # Region0 u32 target IDs, 1 fixed u32 offsets, 2 state [edge_count,row],
    # 3 adopted byte edge owner. Validate before resize or any write.
    # Mode 0 append to a vertex, mode 1 finish all remaining rows.
    p=Plan()
    vertices,from_,mode,n,count,row,need,cap,i,x,tmp,z,one,limit,at,newcap=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,1048576)
    p.lt(limit,vertices,"bad");p.lt(one,mode,"bad")
    p.count(n,0);p.count(tmp,1);p.inc(x,vertices)
    if owned:
        p.add(x,x,x);p.add(x,x,x);p.eq(tmp,z,"state");p.ne(tmp,x,"bad")
    else: p.ne(tmp,x,"bad")
    p.mark("state");p.count(tmp,2);p.set(x,2);p.ne(tmp,x,"bad")
    p.read(count,z,2);p.read(row,one,2);p.lt(limit,count,"bad");p.lt(vertices,row,"bad")
    p.lt(from_,row,"bad");p.eq(mode,z,"append")
    p.ne(from_,vertices,"bad");p.ne(n,z,"bad");p.jmp("extent")
    p.mark("append");p.lt(from_,vertices,"extent");p.jmp("bad")
    p.mark("extent");p.sub(tmp,limit,count);p.lt(tmp,n,"bad");p.add(need,count,n)
    p.count(cap,3);p.mask(tmp,cap,3);p.ne(tmp,z,"bad");p.shr(cap,cap,2)
    p.lt(limit,cap,"bad");p.lt(cap,count,"bad")
    if owned:
        p.count(tmp,1);p.eq(tmp,z,"fresh");p.op(19,tmp,z,imm=1);p.ne(tmp,z,"bad")
        p.add(at,row,row);p.add(at,at,at);p.op(19,tmp,at,imm=1);p.lt(count,tmp,"bad");p.jmp("targets")
        p.mark("fresh");p.ne(count,z,"bad");p.ne(row,z,"bad")
    else: p.read(tmp,z,1);p.ne(tmp,z,"bad");p.read(tmp,row,1);p.lt(count,tmp,"bad")
    p.mark("targets")
    # Every new target must be a valid vertex before growing or filling.
    p.set(i,0);p.mark("validate");p.eq(i,n,"growth");p.read(x,i,0)
    p.lt(x,vertices,"valid");p.jmp("bad")
    p.mark("valid");p.inc(i,i);p.jmp("validate")
    p.mark("growth");p.mov(newcap,cap)
    p.mark("grow");p.lt(newcap,need,"step");p.jmp("reserve")
    p.mark("step");p.rule(tmp,newcap,need,271);p.lt(newcap,tmp,"larger");p.jmp("bad")
    p.mark("larger");p.lt(limit,tmp,"bad");p.mov(newcap,tmp);p.jmp("grow")
    p.mark("reserve");p.eq(newcap,cap,"fill");p.add(tmp,newcap,newcap);p.add(tmp,tmp,tmp);p.op(16,a=tmp,imm=3)
    p.mark("fill")
    if owned:
        p.count(tmp,1);p.ne(tmp,z,"fill_row");p.inc(tmp,vertices);p.add(tmp,tmp,tmp);p.add(tmp,tmp,tmp);p.op(16,a=tmp,imm=1)
    p.mark("fill_row");p.eq(row,from_,"edges");p.inc(row,row)
    if owned:
        p.add(at,row,row);p.add(at,at,at);p.op(22,a=at,b=count,imm=1)
    else: p.write(row,count,1)
    p.jmp("fill_row")
    p.mark("edges");p.set(i,0);p.add(at,count,count);p.add(at,at,at)
    p.mark("copy");p.eq(i,n,"commit");p.read(x,i,0);p.op(22,a=at,b=x,imm=3)
    p.inc(i,i);p.inc(at,at,4);p.jmp("copy")
    p.mark("commit");p.write(z,need,2);p.write(one,from_,2);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def records_csr_offsets_plan():
    # Exact zero-filled offset owner: one u32 per vertex plus final end.
    p=Plan()
    n,z,one,limit,tmp,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,1048576);p.lt(limit,n,"bad")
    p.count(tmp,0);p.ne(tmp,z,"bad");p.inc(n,n);p.op(16,a=n,imm=0)
    p.op(18,a=one,imm=0)
    p.mark("bad");p.halt(z)
    return p


def cir_amd64_local_schedule():
    # Checked recipe triples, dense UNBOUND slots, and the remaining
    # validated function CSR edge slice. Repurpose semantic recipe word
    # for the resolved call target only in this private emission index.
    # Return consumed edge count + 1, zero invalid.
    p=Plan()
    count,base,vertices,i,row,at,word,target,used,edges,dest,tmp,x,z,one,limit=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,1048576);p.lt(limit,count,"bad");p.lt(limit,vertices,"bad")
    p.times3(x,count,tmp);p.count(tmp,0);p.ne(x,tmp,"bad")
    p.set(tmp,14);p.rule(x,count,tmp,111);p.count(tmp,1);p.ne(x,tmp,"bad")
    p.count(edges,2);p.set(i,0);p.set(row,0);p.set(at,0);p.set(used,0)
    p.mark("item");p.eq(i,count,"done");p.read(x,at,1);p.set(tmp,-1);p.ne(x,tmp,"bad")
    p.rule(dest,base,i,743);p.eq(dest,tmp,"bad")
    p.inc(tmp,row);p.read(word,tmp,0)
    p.set(tmp,1524032);p.eq(word,tmp,"call")
    p.set(tmp,1523989);p.eq(word,tmp,"not_call");p.set(tmp,390152726);p.ne(word,tmp,"bad")
    p.mark("not_call");p.set(target,-1);p.jmp("publish")
    p.mark("call");p.lt(used,edges,"resolve");p.jmp("bad")
    p.mark("resolve");p.read(target,used,2);p.lt(target,vertices,"selected");p.jmp("bad")
    p.mark("selected");p.inc(used,used)
    p.mark("publish");p.write(at,dest,1);p.write(row,target,0);p.inc(i,i);p.inc(row,row,3);p.inc(at,at,14);p.jmp("item")
    p.mark("done");p.inc(used,used);p.halt(used)
    p.mark("bad");p.halt(z)
    return p


def record_parameter_append_plan():
    # Input used/count/capacity. Region 0 checked parameter records,
    # region 1 adopted parameter owner. The returned logical end is not
    # published until the signature and name index also succeed.
    p=Plan()
    used,count,cap,mode,source,n,need,extent,i,at,length,tmp,z,limit,width,newcap=range(16)
    p.set(z,0);p.set(limit,1048576);p.set(width,112)
    p.lt(limit,cap,"bad");p.lt(cap,used,"bad");p.sub(tmp,limit,used);p.lt(tmp,count,"bad")
    p.rule(n,count,width,111);p.count(tmp,0);p.eq(mode,z,"external")
    p.set(length,1);p.ne(mode,length,"bad");p.ne(tmp,z,"bad");p.lt(used,source,"bad")
    p.sub(tmp,used,source);p.lt(tmp,count,"bad");p.rule(source,source,width,111);p.jmp("extent")
    p.mark("external");p.ne(tmp,n,"bad");p.ne(source,z,"bad")
    p.mark("extent");p.rule(extent,cap,width,111);p.count(tmp,1);p.ne(tmp,extent,"bad")
    p.add(need,used,count);p.set(i,0);p.inc(at,source,8)
    p.mark("validate");p.eq(i,count,"growth");p.eq(mode,z,"read_external")
    p.op(19,length,at,imm=1);p.jmp("check")
    p.mark("read_external");p.op(19,length,at,imm=0)
    p.mark("check");p.set(tmp,96);p.lt(tmp,length,"bad");p.inc(i,i);p.inc(at,at,112);p.jmp("validate")
    p.mark("growth");p.mov(newcap,cap)
    p.mark("grow");p.lt(newcap,need,"step");p.jmp("reserve")
    p.mark("step");p.rule(tmp,newcap,need,271);p.lt(newcap,tmp,"larger");p.jmp("bad")
    p.mark("larger");p.lt(limit,tmp,"bad");p.mov(newcap,tmp);p.jmp("grow")
    p.mark("reserve");p.eq(newcap,cap,"copy");p.rule(tmp,newcap,width,111);p.op(16,a=tmp,imm=1)
    p.mark("copy");p.eq(n,z,"done");p.rule(at,used,width,111);p.eq(mode,z,"copy_external")
    p.op(24,a=source,b=at,c=n,imm=0x11);p.jmp("done")
    p.mark("copy_external");p.op(24,a=z,b=at,c=n,imm=0x10)
    p.mark("done");p.inc(need,need);p.halt(need)
    p.mark("bad");p.halt(z)
    return p


def record_signature_append_plan():
    # Input IDs used/capacity, parameter first/count and result.
    # Region 0 adopted signature owner, unpublished row at IDs used.
    p=Plan()
    used,cap,first,count,result,need,extent,packed,at,tmp,z,one,limit,width,eight,newcap=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,1048576);p.set(width,16);p.set(eight,8)
    p.lt(limit,cap,"bad");p.lt(cap,used,"bad");p.eq(used,limit,"bad")
    p.lt(limit,first,"bad");p.sub(tmp,limit,first);p.lt(tmp,count,"bad")
    p.rule(packed,first,count,535);p.set(tmp,-1);p.eq(packed,tmp,"bad")
    p.rule(extent,cap,width,111);p.count(tmp,0);p.ne(tmp,extent,"bad")
    p.inc(need,used);p.mov(newcap,cap)
    p.mark("grow");p.lt(newcap,need,"step");p.jmp("reserve")
    p.mark("step");p.rule(tmp,newcap,need,271);p.lt(newcap,tmp,"larger");p.jmp("bad")
    p.mark("larger");p.lt(limit,tmp,"bad");p.mov(newcap,tmp);p.jmp("grow")
    p.mark("reserve");p.eq(newcap,cap,"store");p.rule(tmp,newcap,width,111);p.op(16,a=tmp,imm=0)
    p.mark("store");p.rule(at,used,width,111);p.op(23,a=at,b=result,c=eight,imm=0)
    p.inc(at,at,8);p.op(23,a=at,b=packed,c=eight,imm=0);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def record_declaration_append_plan(full=False):
    # Combine the two verified arena plans in one V6 execution.
    # Input registers match 182; region 2 is the signature owner,
    # region 3 immutable [record_count, signature_capacity, result].
    # Neither logical prefix changes until the caller publishes the ID.
    p=record_parameter_append_plan()
    p.code=p.code[:p.labels["done"]]
    del p.labels["bad"]
    # Remap live parameter metadata before signature stage.
    if full:
        p.mov(3,1);p.mov(2,0);p.set(11,8)
        p.set(0,0);p.prefix(0,0,11,3)
        p.set(1,8);p.prefix(1,1,11,3)
        p.set(4,16);p.prefix(4,4,11,3)
    else:
        p.set(11,3);p.count(6,3);p.ne(6,11,"bad")
        p.mov(3,1);p.mov(2,0);p.set(0,0);p.read(0,0,3)
        p.set(1,1);p.read(1,1,3);p.set(4,2);p.read(4,4,3)
    signature=record_signature_append_plan()
    offset=len(p.code)
    for label,pc in signature.labels.items():
        if label!="bad": p.labels["sig_"+label]=offset+pc
    for op,d,a,b,c,imm,note in signature.code[:signature.labels["bad"]]:
        if op==14:
            if full:
                p.add(0,2,3);p.set(11,40);p.set(12,8);p.op(23,a=11,b=0,c=12,imm=3)
            else:
                p.add(0,2,3);p.inc(0,0);p.halt(0)
        else:
            if op in (10,11,12,13) and imm!="bad": imm="sig_"+imm
            if op in (16,17,23): imm=2
            p.op(op,d,a,b,c,imm)
    if full:
        # The four retained owners are parameter/signature plus fresh
        # dense/bucket candidates. Old symbol tables stay visible until
        # successful HALT. Existing dense capacity permits a staged row
        # and a returned bucket index; no bucket is written here.
        used,cap,value,n,newcap,mask,i,base,length,j,h,bucket,tmp,x,z,one=range(16)
        p.set(z,0);p.set(one,1);p.set(tmp,8)
        p.prefix(used,z,tmp,3);p.mov(value,used)
        p.set(cap,24);p.prefix(cap,cap,tmp,3)
        p.set(n,32);p.prefix(n,n,tmp,3)
        p.set(tmp,1048576);p.lt(tmp,cap,"bad");p.lt(cap,used,"bad")
        p.eq(n,z,"bad");p.set(tmp,96);p.lt(tmp,n,"bad")
        p.inc(tmp,n,48);p.count(x,3);p.ne(x,tmp,"bad")
        p.set(tmp,112);p.rule(x,cap,tmp,111);p.count(tmp,4);p.ne(x,tmp,"bad")
        p.set(tmp,8);p.rule(x,cap,tmp,111);p.count(tmp,5);p.ne(x,tmp,"bad")
        p.eq(used,cap,"grow_scope");p.inc(tmp,cap,-1);p.rule(tmp,cap,tmp,31);p.ne(tmp,z,"bad")
        p.count(tmp,6);p.ne(tmp,z,"bad");p.count(tmp,7);p.ne(tmp,z,"bad")
        p.add(mask,cap,cap);p.inc(mask,mask,-1)
        p.set(i,0);p.rule(h,z,z,32)
        p.mark("name_hash");p.eq(i,n,"name_probe");p.inc(tmp,i,48);p.read(x,tmp,3)
        p.rule(h,h,x,30);p.inc(i,i);p.jmp("name_hash")
        p.mark("name_probe");p.rule(bucket,h,mask,31);p.set(j,0)
        p.mark("probe");p.add(tmp,bucket,bucket);p.add(tmp,tmp,tmp);p.op(19,x,tmp,imm=5)
        p.eq(x,z,"name_stage");p.lt(used,x,"bad");p.inc(j,j);p.lt(mask,j,"bad")
        p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
        p.mark("name_stage");p.set(tmp,112);p.rule(base,used,tmp,111)
        # Existing uncommitted row might have stale bytes after retry; clear it.
        p.set(i,0);p.set(tmp,8)
        p.mark("clear");p.set(x,112);p.eq(i,x,"store_name");p.add(x,base,i)
        p.op(23,a=x,b=z,c=tmp,imm=4);p.inc(i,i,8);p.jmp("clear")
        p.mark("store_name");p.op(23,a=base,b=value,c=tmp,imm=4)
        p.inc(tmp,base,8);p.write(tmp,n,4);p.inc(tmp,tmp);p.set(i,48);p.op(24,a=i,b=tmp,c=n,imm=0x43)
        p.inc(bucket,bucket);p.rule(tmp,z,bucket,24);p.halt(tmp)
        p.mark("grow_scope")
        growth=scope_grow_insert_plan(full=True)
        offset=len(p.code)
        for label,pc in growth.labels.items():
            if label!="bad": p.labels["scope_"+label]=offset+pc
        for op,d,a,b,c,imm,note in growth.code[:growth.labels["bad"]]:
            if op in (10,11,12,13) and imm!="bad": imm="scope_"+imm
            p.op(op,d,a,b,c,imm)
    p.mark("bad");p.set(0,0);p.halt(0)
    return p


def scope_grow_insert_plan(full=False):
    # Fresh dense and bucket owners; only publish them after both
    # allocations, old slot copy, new slot write and rehash succeed.
    # Regions: prior dense slots, key, new dense bytes, new bucket bytes.
    p=Plan()
    old,key,dense,buckets=(4,3,6,7) if full else (0,1,2,3)
    used,cap,value,n,newcap,mask,i,base,length,j,h,bucket,tmp,x,z,one=range(16)
    p.set(z,0);p.set(one,1);p.set(tmp,1048576);p.lt(tmp,used,"bad")
    p.eq(tmp,used,"bad");p.ne(cap,used,"bad")
    p.set(tmp,-1);p.eq(value,tmp,"bad");p.eq(n,z,"bad");p.set(tmp,96);p.lt(tmp,n,"bad")
    p.count(tmp,key)
    if full: p.inc(x,n,48);p.ne(tmp,x,"bad")
    else: p.ne(tmp,n,"bad")
    p.set(tmp,112);p.rule(x,used,tmp,111);p.count(tmp,old);p.ne(x,tmp,"bad")
    p.count(tmp,dense);p.ne(tmp,z,"bad");p.count(tmp,buckets);p.ne(tmp,z,"bad")
    p.inc(tmp,used);p.rule(newcap,cap,tmp,271);p.lt(newcap,tmp,"bad")
    p.set(tmp,1048576);p.lt(tmp,newcap,"bad")
    p.inc(tmp,newcap,-1);p.rule(tmp,newcap,tmp,31);p.ne(tmp,z,"bad")
    p.set(tmp,112);p.rule(tmp,newcap,tmp,111);p.op(16,a=tmp,imm=dense)
    p.set(tmp,8);p.rule(tmp,newcap,tmp,111);p.op(16,a=tmp,imm=buckets)
    p.op(24,a=z,b=z,c=x,imm=(dense<<4)|old)
    p.set(tmp,8);p.op(23,a=x,b=value,c=tmp,imm=dense)
    p.inc(tmp,x,8);p.write(tmp,n,dense);p.inc(tmp,tmp)
    if full: p.set(j,48)
    p.op(24,a=j if full else z,b=tmp,c=n,imm=(dense<<4)|key)
    p.inc(used,used);p.add(mask,newcap,newcap);p.inc(mask,mask,-1)
    p.set(i,0);p.set(base,0)
    p.mark("row");p.eq(i,used,"done");p.inc(tmp,base,8);p.read(length,tmp,dense)
    p.eq(length,z,"bad");p.set(x,96);p.lt(x,length,"bad")
    p.inc(tmp,tmp);p.set(j,0);p.rule(h,z,z,32)
    p.mark("hash");p.eq(j,length,"probe_start");p.read(x,tmp,dense);p.rule(h,h,x,30)
    p.inc(j,j);p.inc(tmp,tmp);p.jmp("hash")
    p.mark("probe_start");p.rule(bucket,h,mask,31)
    p.mark("probe");p.add(tmp,bucket,bucket);p.add(tmp,tmp,tmp);p.op(19,x,tmp,imm=buckets)
    p.eq(x,z,"insert");p.inc(bucket,bucket);p.rule(bucket,bucket,mask,31);p.jmp("probe")
    p.mark("insert");p.inc(i,i);p.op(22,a=tmp,b=i,imm=buckets);p.inc(base,base,112);p.jmp("row")
    p.mark("done");p.halt(newcap)
    p.mark("bad");p.halt(z)
    return p


def cir_verified_frame_plan():
    # Already checked block rows -> exact frame bases from validated array
    # extents. No new name or parameter index.
    p=Plan()
    count,i,row,offset,tag,at,tmp,x,range_,argc,z,one,limit,span,first,end=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,1048576)
    p.eq(count,z,"bad");p.lt(limit,count,"bad")
    p.set(tmp,5);p.rule(x,count,tmp,111);p.count(tmp,1);p.ne(x,tmp,"bad")
    p.count(tmp,2);p.ne(tmp,count,"bad");p.count(span,0);p.set(i,0);p.set(row,0);p.set(offset,0)
    p.mark("item");p.eq(i,count,"done");p.write(i,offset,2)
    for j in (3,2):
        p.inc(tmp,row,j);p.read(tag,tmp,1);p.times3(at,tag,x);p.inc(at,at,2)
        p.read(tag,at,0);p.mask(tag,tag,0xffffffff)
        p.rule(offset,offset,tag,743);p.set(tmp,-1);p.eq(offset,tmp,"bad")
    p.inc(row,row,5);p.inc(i,i);p.jmp("item")
    p.mark("done");p.inc(offset,offset);p.halt(offset)
    p.mark("bad");p.halt(z)
    return p


def cir_verified_targets_plan():
    # CSR offsets/edges + checked lowering recipe -> exact target IDs
    # for the current terminator (0 return, 1 jump, 2 branch).
    p=Plan()
    vertices,row,program,start,end,edges,n,i,code,x,tmp,z,one,two,expected,at=range(16)
    p.set(z,0);p.set(one,1);p.set(two,2)
    p.lt(row,vertices,"extent");p.jmp("bad")
    p.mark("extent");p.inc(x,vertices);p.count(tmp,0);p.ne(x,tmp,"bad")
    p.count(edges,1);p.count(tmp,2);p.ne(tmp,two,"bad")
    p.read(start,row,0);p.inc(tmp,row);p.read(end,tmp,0)
    p.lt(end,start,"bad");p.lt(edges,end,"bad");p.sub(n,end,start);p.lt(two,n,"bad")
    p.set(expected,0)
    p.mark("recipe");p.eq(program,z,"verify");p.mask(code,program,255);p.shr(program,program,8)
    p.set(tmp,64);p.eq(code,tmp,"edge");p.set(tmp,65);p.eq(code,tmp,"edge");p.set(tmp,66);p.eq(code,tmp,"edge")
    p.set(tmp,27);p.eq(code,tmp,"recipe");p.set(tmp,28);p.eq(code,tmp,"recipe");p.set(tmp,29);p.eq(code,tmp,"recipe");p.jmp("bad")
    p.mark("edge");p.inc(expected,expected);p.lt(two,expected,"bad");p.jmp("recipe")
    p.mark("verify");p.ne(n,expected,"bad");p.set(i,0)
    p.mark("target");p.eq(i,n,"done");p.add(at,start,i);p.read(x,at,1)
    p.lt(x,vertices,"publish");p.jmp("bad")
    p.mark("publish");p.write(i,x,2);p.inc(i,i);p.jmp("target")
    p.mark("done");p.inc(n,n);p.halt(n)
    p.mark("bad");p.halt(z)
    return p


def cir_body_schedule_plan(retained=False):
    # Mode 0 linked bodies, mode 1 individual body. Emit checked
    # effect requests (row<<3 | kind): 2 declare, 3 entry signature,
    # 4 body/block check, 5 graph close. Publish only the complete list.
    p=Plan()
    mode,count,n,i,at,word,tmp,z,one,limit,effect,want,stride,bytes_,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(limit,1048576)
    p.lt(one,mode,"bad");p.lt(limit,count,"bad")
    p.count(tmp,0);p.ne(tmp,z,"bad")
    if retained:
        # Initial registers 11/12: retain table and ABI byte stride.
        # Both byte grants begin empty. AILIG owns capacity and extent.
        p.lt(one,want,"bad");p.count(tmp,1);p.ne(tmp,z,"bad")
        p.eq(want,z,"schedule");p.set(tmp,1024);p.lt(tmp,stride,"bad")
        p.eq(stride,z,"bad");p.mask(tmp,stride,7);p.ne(tmp,z,"bad")
        p.ne(count,z,"table");p.eq(mode,z,"resource");p.jmp("schedule")
        p.mark("table");p.rule(bytes_,count,stride,111)
        p.set(tmp,134217728);p.lt(tmp,bytes_,"resource")
        p.mark("schedule")
    p.inc(n,count);p.eq(mode,z,"reserve");p.add(n,n,n)
    p.mark("reserve")
    if retained:
        p.add(tmp,n,n);p.add(tmp,tmp,tmp);p.op(16,a=tmp,imm=0)
        p.eq(want,z,"reserve_done");p.eq(count,z,"reserve_done")
        p.op(16,a=bytes_,imm=1);p.mark("reserve_done")
    else: p.op(16,a=n,imm=0)
    p.set(at,0);p.set(i,0)
    def write():
        if retained:
            p.op(22,a=at,b=word,imm=0);p.inc(at,at,4)
        else: p.write(at,word,0);p.inc(at,at)
    p.eq(mode,z,"check_init")
    p.mark("declare");p.eq(i,count,"entry")
    p.set(tmp,8);p.rule(word,i,tmp,111);p.inc(word,word,2)
    write();p.inc(i,i);p.jmp("declare")
    p.mark("entry");p.set(word,3);write()
    p.mark("check_init");p.set(i,0)
    p.mark("check");p.eq(i,count,"walk")
    p.set(tmp,8);p.rule(word,i,tmp,111);p.inc(word,word,4)
    write();p.inc(i,i);p.jmp("check")
    p.mark("walk");p.set(word,5);write()
    if retained:
        p.add(tmp,n,n);p.add(tmp,tmp,tmp);p.ne(at,tmp,"bad");p.halt(n)
        p.mark("resource");p.set(tmp,-1);p.halt(tmp)
    else:
        p.ne(at,n,"bad");p.op(18,a=n,imm=0)
    p.mark("bad");p.halt(z)
    return p


def token_pipeline_control_plan():
    # One effect/response transition, no storage or callbacks beyond
    # pure selector words. Low32 action: 1 decode, 2 module validation,
    # 3 CIR emission, 4 CIR recheck, 5 finish, 6 reject private CIR.
    # Terminal high32 is the exact result (including cycle/reachability).
    p=Plan()
    phase,want,status,tmp,action,z,one,encoded,*_=range(16)
    p.set(z,0);p.set(one,1);p.lt(one,want,"bad")
    p.eq(phase,z,"start")
    p.eq(phase,one,"decode")
    p.set(tmp,2);p.eq(phase,tmp,"module")
    p.eq(want,z,"bad");p.set(tmp,3);p.eq(phase,tmp,"emit")
    p.set(tmp,4);p.ne(phase,tmp,"bad")
    p.eq(status,z,"success");p.set(action,6);p.jmp("terminal")
    p.mark("start");p.ne(status,z,"bad");p.halt(one)
    p.mark("decode");p.eq(status,one,"module_next")
    p.eq(status,z,"invalid");p.set(status,-2);p.jmp("finish")
    p.mark("module_next");p.set(action,2);p.halt(action)
    p.mark("module");p.ne(status,z,"finish");p.eq(want,z,"success")
    p.set(action,3);p.halt(action)
    p.mark("emit");p.ne(status,z,"finish");p.set(action,4);p.halt(action)
    p.mark("invalid");p.set(status,-1);p.jmp("finish")
    p.mark("success");p.set(status,0)
    p.mark("finish");p.set(action,5)
    p.mark("terminal");p.mask(status,status,0xffffffff);p.rule(encoded,action,status,24);p.halt(encoded)
    p.mark("bad");p.halt(z)
    return p


def cir_document_control_plan(projected=False):
    # Bounded document lifecycle: parse, classify a checked root,
    # scalar validation or freestanding/record effects, optional emission.
    # Low32 effect 1..5, terminal 6; high32 exact signed result.
    p=Plan()
    phase,want,status,flags,z,one,tmp,action,encoded,parsed_pos,length,*_=range(16)
    p.set(z,0);p.set(one,1);p.lt(one,want,"bad")
    p.eq(phase,z,"start")
    p.eq(phase,one,"parse")
    p.set(tmp,2);p.eq(phase,tmp,"scalar")
    p.set(tmp,3);p.eq(phase,tmp,"finish")
    p.set(tmp,4);p.eq(phase,tmp,"finish")
    p.set(tmp,5);p.ne(phase,tmp,"bad");p.eq(want,z,"bad");p.jmp("finish")
    p.mark("start");p.ne(status,z,"bad");p.ne(flags,z,"bad");p.halt(one)
    p.mark("parse");p.eq(status,one,"route")
    p.set(tmp,-2);p.eq(status,tmp,"finish");p.jmp("invalid")
    p.mark("route")
    if projected:
        # The parse effect reports position/extent and null presence.
        # The entire immutable root is granted; derive route flags here.
        # Region0 packed nodes, 1 strings, 2 raw source, 3 literal bank.
        p.ne(parsed_pos,length,"invalid");p.lt(one,flags,"bad")
        p.add(flags,flags,flags);p.add(flags,flags,flags)
        obj,end,k,bound,at,text,event,total=phase,parsed_pos,length,11,12,13,14,15
        p.read(end,one,0);p.shr(end,end,32);p.eq(end,z,"bad")
        p.times3(action,end,at);p.count(at,0);p.ne(action,at,"bad")
        bank={};offset=0
        for key in ("schema","interface","profile","ailig.structured-memory-module/0.4","freestanding"):
            bank[key]=offset;offset+=len(key)+1
        def match(key,missing):
            p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,missing)
            p.set(tmp,bank[key]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.ne(event,one,missing)
        p.set(obj,0)
        memory_member(p,"schema",bank["schema"],"profile_lookup",obj,end,k,bound,at,text,tmp,event,total,z,one)
        match("ailig.structured-memory-module/0.4","profile_lookup");p.inc(flags,flags)
        p.mark("profile_lookup");p.set(obj,0)
        memory_member(p,"interface",bank["interface"],"flags_ready",obj,end,k,bound,at,text,tmp,event,total,z,one)
        memory_member(p,"profile",bank["profile"],"flags_ready",obj,end,k,bound,at,text,tmp,event,total,z,one)
        match("freestanding","flags_ready");p.inc(flags,flags,2)
        p.mark("flags_ready")
    p.set(tmp,7);p.lt(tmp,flags,"bad")
    p.rule(action,flags,z,847)
    p.eq(action,z,"invalid");p.set(tmp,3);p.lt(tmp,action,"invalid")
    p.inc(action,action);p.halt(action)
    p.mark("scalar");p.ne(status,z,"finish");p.eq(want,z,"finish")
    p.set(action,5);p.halt(action)
    p.mark("invalid");p.set(status,-1)
    p.mark("finish");p.set(action,6);p.mask(status,status,0xffffffff);p.rule(encoded,action,status,24);p.halt(encoded)
    p.mark("bad");p.halt(z)
    return p


def freestanding_lifetime(p):
    # Production modes of 192. V6 grants 0 state, 1 immutable document,
    # 2 workspace, 3 normalized text, 4 packed rows, 5 block arena,
    # 6 canonical encoding. Slots 2..6 are exclusive retained byte owners.
    # State words: phase, original flags, length, row count, path, scalar size.
    flags,route,scalar,status,size,encoding,output,oom,phase,mode,program,tmp,at,t,z,one=range(16)
    def load(d,i):
        p.set(at,i);p.read(d,at,0)
    def save(r,i):
        p.set(at,i);p.write(at,r,0)
    def constants():
        p.set(z,0);p.set(one,1)
    def request(shift,next_phase):
        # Schedule bytes come from module rule 863, never from mutable state.
        load(flags,1);p.rule(program,flags,z,863)
        p.shr(program,program,shift);p.mask(program,program,255)
        p.set(phase,next_phase);save(phase,0);p.halt(program)

    p.mark("lifetime");constants();p.set(t,4);p.eq(mode,t,"cancel")
    p.set(t,5);p.eq(mode,t,"cir_input")
    p.set(t,3);p.ne(mode,t,"reject")
    p.count(t,0);p.set(tmp,6);p.ne(t,tmp,"reject")
    p.ne(oom,z,"allocation");p.ne(status,z,"failed_lifetime")
    p.set(tmp,7);p.lt(tmp,flags,"reject");load(phase,0)
    p.eq(phase,z,"begin")
    load(t,1);p.ne(t,flags,"reject")
    p.eq(phase,one,"extracted");p.set(t,2);p.eq(phase,t,"checked")
    p.set(t,3);p.eq(phase,t,"encoded");p.set(t,4);p.ne(phase,t,"reject")
    p.mask(t,flags,4);p.eq(t,z,"reject");p.ne(output,z,"allocation");p.jmp("success")

    p.mark("begin")
    for slot in range(2,7):
        p.count(t,slot);p.ne(t,z,"reject")
    save(flags,1);save(scalar,5);save(z,3);save(z,4)
    p.count(t,1);p.eq(t,z,"reject");save(t,2)
    p.mask(tmp,flags,1);p.ne(tmp,z,"workspace_done")
    p.mask(tmp,flags,2);p.ne(tmp,z,"reject")
    p.set(tmp,1048576);p.lt(tmp,t,"reject")
    compose_stage(p,source_route_plan(),"scan_",{0:1},failure=None)
    p.mov(route,15);constants();p.jmp("route")
    # During the first memory-CIR step only the workspace is resizable.
    # Reuse source-only slots for strings and nodes. No fixed grant is
    # closed on a rejected route. The caller resumes cancellation on V6.
    p.mark("cir_input");p.count(t,0);p.set(tmp,6);p.ne(t,tmp,"no_route")
    load(t,0);p.ne(t,z,"no_route");p.count(t,2);p.ne(t,z,"no_route")
    p.set(tmp,6);p.lt(tmp,flags,"no_route");p.mask(t,flags,3);p.set(tmp,2);p.ne(t,tmp,"no_route")
    p.eq(scalar,z,"no_route");p.set(tmp,131072);p.lt(tmp,scalar,"no_route")
    p.ne(status,z,"no_route");p.ne(oom,z,"no_route");save(flags,1);save(scalar,5)
    compose_stage(p,memory_document_route(),"document_",{0:4,1:3,2:1,3:7,4:0},failure="no_route")
    p.mov(route,15);constants();p.count(t,1);save(t,2);save(z,3);p.jmp("route")
    p.mark("no_route");p.set(t,0);p.halt(t)
    p.mark("route");p.mask(t,route,1);save(t,4);p.eq(t,z,"new_scalar")
    p.shr(route,route,1);p.eq(route,z,"reject");p.set(t,64);p.lt(t,route,"reject")
    p.set(t,184);p.rule(tmp,route,t,111);p.inc(tmp,tmp,128);p.op(16,a=tmp,imm=2)
    p.set(t,68);p.op(22,a=t,b=route,imm=2);p.jmp("workspace_done")
    p.mark("new_scalar");load(scalar,5);p.eq(scalar,z,"reject")
    p.set(t,131072);p.lt(t,scalar,"reject");p.op(16,a=scalar,imm=2)
    p.mark("workspace_done");load(flags,1);p.mask(t,flags,2);p.ne(t,z,"first_effect")
    # Share the exact same parser rules as 244/99. The byte-row version
    # writes checked LE32 values and consumes LF while indexing each row.
    p.set(0,3)
    compose_stage(p,document_bytes_plan(normalize_only=True),"normalize_",{0:3,1:1},failure="reject",owned=True)
    p.mask(1,15,0xffffffff);p.shr(0,15,32);save(1,2);save(0,3)
    compose_stage(p,source_index_plan(byte_rows=True),"index_",{0:3,1:4},failure="reject",owned=True)
    constants()
    p.mark("first_effect");request(0,1)

    p.mark("extracted");p.mask(t,flags,2);p.ne(t,z,"validate")
    # Some legacy extractors split tokens in place. Restore every NUL
    # before canonical comparison, excluding the trailing sentinel.
    load(1,2);p.set(0,0);p.set(2,1)
    compose_stage(p,source_delimiter_plan(),"restore_",{0:3,1:4},failure="reject")
    constants();p.op(16,a=z,imm=4)
    p.mark("validate");request(8,2)
    p.mark("checked");request(16,3)

    # Effect 11 and the publication gate are internal. Do not issue an
    # emission request until exact equality, length and NUL all hold.
    p.mark("encoded");p.ne(encoding,z,"allocation");load(t,2);p.ne(t,size,"reject")
    p.count(tmp,6);p.lt(size,tmp,"terminator");p.jmp("reject")
    p.mark("terminator");p.read(tmp,size,6);p.ne(tmp,z,"reject")
    p.mask(t,flags,2);p.eq(t,z,"compare_text")
    p.op(25,d=tmp,a=z,b=z,c=size,imm=0x61);p.jmp("equal")
    p.mark("compare_text");p.op(25,d=tmp,a=z,b=z,c=size,imm=0x63)
    p.mark("equal");p.ne(tmp,one,"reject")
    p.op(16,a=z,imm=6);p.mask(t,flags,4);p.eq(t,z,"success");request(32,4)

    # Cancellation also works after a provider failure or fuel exhaustion
    # before initialization completed. Release the workspace last.
    p.mark("cancel");p.eq(status,z,"reject");p.jmp("failed_lifetime")
    p.mark("allocation");p.set(status,-2);p.jmp("failed_lifetime")
    p.mark("reject");p.set(status,-1)
    p.mark("failed_lifetime");p.set(tmp,17);p.mask(status,status,0xffffffff)
    p.rule(tmp,tmp,status,24);p.jmp("close")
    p.mark("success");p.set(tmp,16)
    p.mark("close");p.set(z,0)
    for slot in (6,4,3,5,2):p.op(16,a=z,imm=slot)
    p.set(phase,5);save(phase,0);p.halt(tmp)


def freestanding_control_plan():
    # Consume the existing schema-specific packed effect schedule.
    # Carry exact failure result; authorize final publication only after
    # the canonical equality effect has succeeded. No pointer in state.
    p=Plan()
    program,status,accepted,want,z,one,action,encoded,tmp,*_=range(16)
    # Register 9 selects initialization on V5. Region 0 is a fresh byte
    # owner. A zeroed header holds a little-endian capacity at offset 68.
    mode,functions,scalar=9,10,11
    # Modes 0..2 remain independently testable with V1/V5 grants.
    p.set(12,2);p.lt(12,mode,"lifetime")
    p.set(z,0);p.eq(mode,z,"resume")
    p.count(tmp,0);p.ne(tmp,z,"bad")
    p.set(one,1);p.eq(mode,one,"scalar")
    p.set(tmp,2);p.ne(mode,tmp,"bad");p.eq(functions,z,"bad")
    p.set(tmp,64);p.lt(tmp,functions,"bad")
    p.set(tmp,184);p.rule(encoded,functions,tmp,111);p.inc(encoded,encoded,128)
    p.op(16,a=encoded,imm=0);p.set(tmp,68);p.write(tmp,functions,0);p.halt(one)
    p.mark("scalar");p.ne(functions,z,"bad");p.eq(scalar,z,"bad")
    p.set(tmp,131072);p.lt(tmp,scalar,"bad");p.op(16,a=scalar,imm=0);p.halt(one)
    p.mark("resume")
    # Region 0 holds remaining effects and the phase pending acknowledgement.
    p.set(z,0);p.set(one,1)
    p.read(program,z,0);p.read(accepted,one,0)
    p.set(tmp,2);p.lt(tmp,accepted,"bad");p.lt(one,want,"bad")
    p.ne(status,z,"failure");p.eq(program,z,"finish")
    p.mask(action,program,255);p.eq(action,z,"bad")
    p.set(tmp,15);p.lt(tmp,action,"bad");p.set(tmp,11)
    p.lt(tmp,action,"publish_effect");p.ne(accepted,z,"bad")
    p.ne(action,tmp,"advance");p.set(accepted,1);p.jmp("advance")
    p.mark("publish_effect");p.ne(accepted,one,"bad");p.eq(want,z,"bad");p.set(accepted,2)
    p.mark("advance");p.shr(program,program,8);p.write(z,program,0);p.write(one,accepted,0);p.halt(action)
    p.mark("finish");p.add(tmp,one,want);p.ne(accepted,tmp,"invalid")
    p.set(action,16);p.halt(action)
    p.mark("invalid");p.set(status,-1)
    p.mark("failure");p.set(action,17);p.mask(status,status,0xffffffff);p.rule(encoded,action,status,24);p.halt(encoded)
    p.mark("bad");p.halt(z)
    freestanding_lifetime(p)
    return p


# Shared inline bounded member lookup used by the memory descriptor
# and route plans. Packed immutable parser nodes; all indices relative
# to the granted subtree. Rule 199 is the same exact key comparator
# as the existing JSON member plan.
def memory_member(p, name, key_offset, missing, obj, end, k, bound, at, text, tmp, event, total, z, one):
    p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff)
    p.read(tmp,text,2);p.set(event,123);p.ne(tmp,event,missing)
    p.inc(at,at);p.read(bound,at,0);p.shr(bound,bound,32);p.eq(bound,z,missing)
    p.add(bound,obj,bound);p.lt(end,bound,missing)
    p.inc(at,at);p.read(total,at,0);p.mask(total,total,0xffffffff);p.inc(k,obj)
    p.mark(name+"field");p.eq(total,z,missing);p.sub(tmp,bound,k);p.lt(tmp,one,missing)
    p.times3(at,k,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,missing)
    p.set(tmp,key_offset);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255)
    p.inc(k,k);p.lt(k,bound,name+"value");p.jmp(missing)
    p.mark(name+"value");p.times3(at,k,tmp);p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32)
    p.eq(tmp,z,missing);p.sub(text,bound,k);p.lt(text,tmp,missing)
    p.eq(event,one,name+"found");p.set(text,3);p.ne(event,text,missing)
    p.add(k,k,tmp);p.inc(total,total,-1);p.jmp(name+"field")
    p.mark(name+"found");p.mov(obj,k)


def memory_type_fields(p,item,obj,end,k,bound,at,text,tmp,event,total,candidate,z,one):
    p.mov(obj,item)
    memory_member(p,"type",12,"next",obj,end,k,bound,at,text,tmp,event,total,z,one)
    p.mov(candidate,obj)
    memory_member(p,"name",17,"kind",obj,end,k,bound,at,text,tmp,event,total,z,one)
    p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"kind")
    p.set(tmp,34);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,"number")
    p.set(tmp,38);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,"boolean")
    p.mark("kind");p.mov(obj,candidate)
    memory_member(p,"kind",22,"next",obj,end,k,bound,at,text,tmp,event,total,z,one)
    p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"next")
    p.set(tmp,43);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.ne(event,one,"next")
    p.mov(obj,candidate)
    memory_member(p,"target",27,"next",obj,end,k,bound,at,text,tmp,event,total,z,one)
    memory_member(p,"targetname",17,"next",obj,end,k,bound,at,text,tmp,event,total,z,one)
    p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"next")
    p.set(tmp,34);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,"reference")


def memory_hash_resolver(batch=False):
    # Regions: type descriptor array nodes, text arena, raw source,
    # literal bank, requested NUL-terminated hash, spare owned slot.
    # Batch mode binds 2..3 consecutive 65-byte hashes, private u32 tags
    # in region 5 and spare slot 6. Register 15 retains the hash offset
    # across type classification. Only successful plans publish tags.
    p=Plan()
    span,item,end,obj,k,bound,at,text,tmp,event,total,candidate,z,one,outer,digest=range(16)
    p.set(z,0);p.set(one,1)
    if batch:
        p.count(k,5);p.set(tmp,2);p.lt(k,tmp,"bad");p.set(tmp,3);p.lt(tmp,k,"bad")
        p.set(tmp,65);p.rule(bound,k,tmp,111);p.count(tmp,4);p.ne(tmp,bound,"bad")
        p.set(at,64);p.set(total,0)
        p.mark("clear");p.read(tmp,at,4);p.ne(tmp,z,"bad");p.write(total,z,5)
        p.inc(at,at,65);p.inc(total,total);p.lt(total,k,"clear")
    else:
        p.count(tmp,4);p.set(text,65);p.ne(tmp,text,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(tmp,2);p.read(outer,tmp,0);p.mask(outer,outer,0xffffffff);p.set(item,1)
    p.mark("descriptor");p.eq(outer,z,"bad");p.lt(item,span,"extent");p.jmp("bad")
    p.mark("extent");p.times3(at,item,tmp);p.inc(at,at);p.read(end,at,0);p.shr(end,end,32)
    p.eq(end,z,"bad");p.add(end,end,item);p.lt(span,end,"bad")
    p.mov(obj,item)
    # Bank: type_sha256\0type\0name\0kind\0target\0u64\0bool\0reference\0
    memory_member(p,"hash",0,"next",obj,end,k,bound,at,text,tmp,event,total,z,one)
    p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"next")
    if batch:
        p.mov(digest,text)
    else:
        p.pair(event,text,z,199,1,4);p.mask(event,event,255);p.ne(event,one,"next")
    memory_type_fields(p,item,obj,end,k,bound,at,text,tmp,event,total,candidate,z,one)
    p.mark("next");p.mov(item,end);p.inc(outer,outer,-1);p.jmp("descriptor")
    if batch:
        p.mark("number");p.set(candidate,1);p.jmp("ports")
        p.mark("boolean");p.set(candidate,7);p.jmp("ports")
        p.mark("reference");p.set(candidate,2)
        p.mark("ports");p.count(bound,5);p.set(k,0);p.set(at,0);p.set(total,0)
        p.mark("port");p.read(tmp,k,5);p.ne(tmp,z,"resolved")
        # Pair must consume exactly 64 bytes and terminate at both NULs.
        p.pair(event,digest,at,199,1,4);p.set(tmp,(64<<8)|1);p.ne(event,tmp,"advance")
        p.write(k,candidate,5)
        p.mark("resolved");p.inc(total,total)
        p.mark("advance");p.inc(at,at,65);p.inc(k,k);p.lt(k,bound,"port")
        p.ne(total,bound,"next");p.halt(one)
    else:
        p.mark("number");p.halt(one)
        p.mark("boolean");p.set(tmp,7);p.halt(tmp)
        p.mark("reference");p.set(tmp,2);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def memory_route_operations(p,tag0,item,span,at,tmp,end,z,obj,k,bound,text,event,blocks,one,base=0):
    p.mark("operation");p.eq(tag0,z,"plain");p.lt(item,span,"extent_op");p.jmp("bad")
    p.mark("extent_op");p.times3(at,item,tmp);p.inc(at,at);p.read(end,at,0);p.shr(end,end,32)
    p.eq(end,z,"bad");p.add(end,end,item);p.lt(span,end,"bad")
    p.mov(obj,item)
    # Bank: op\0const.value\0mem.alloc\0mem.free\0
    memory_member(p,"op",base,"next_op",obj,end,k,bound,at,text,tmp,event,blocks,z,one)
    p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"next_op")
    for offset in (3,15,25):
        p.set(tmp,base+offset);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,"borrowed")
    p.mark("next_op");p.mov(item,end);p.inc(tag0,tag0,-1);p.jmp("operation")


def memory_document_route():
    # Immutable root, decoded strings, original bytes and literal bank.
    # State words 2..4 are scratch until the first request. No pointer is
    # retained, including when a read or the workspace allocation fails.
    p=Plan()
    span,item,end,obj,k,bound,at,text,tmp,event,total,candidate,z,one,outer,digest=range(16)
    offsets={};offset=0
    for key in ("type_sha256","type","name","kind","target","u64","bool","reference",
                "op","const.value","mem.alloc","mem.free","bodies","blocks","parameters",
                "operations","interface","types"):
        offsets[key]=offset;offset+=len(key)+1
    def member(key,label=None,missing="bad"):
        memory_member(p,label or key,offsets[key],missing,obj,end,k,bound,at,text,tmp,event,total,z,one)
    def array(missing="bad"):
        p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff)
        p.read(tmp,text,2);p.set(event,91);p.ne(tmp,event,missing)
        p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32);p.eq(tmp,z,missing)
        p.add(span,obj,tmp);p.lt(end,span,missing);p.mov(end,span)
        p.inc(at,at);p.read(outer,at,0);p.mask(outer,outer,0xffffffff);p.inc(item,obj)
    def first():
        p.eq(outer,z,"bad");p.mov(obj,item);p.sub(tmp,end,obj);p.lt(tmp,one,"bad")
    def save(index,r):
        p.set(at,index);p.write(at,r,4)
    def load(r,index):
        p.set(at,index);p.read(r,at,4)
    def root():
        p.read(end,one,0);p.shr(end,end,32);p.set(obj,0)
    p.set(z,0);p.set(one,1);root();p.times3(tmp,end,at);p.count(at,0);p.ne(tmp,at,"bad")
    member("bodies");array();first()
    p.set(tmp,64);p.lt(tmp,outer,"bad");p.lt(one,outer,"many")
    member("blocks");array();first();p.lt(one,outer,"borrowed")
    save(4,obj)
    member("parameters",missing="plain");array("plain");p.eq(outer,z,"plain")
    save(2,z);save(3,z)
    for i in range(2):
        p.mov(obj,item)
        member("type_sha256","param"+str(i),"after"+str(i))
        p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);save(2+i,text)
        p.mark("after"+str(i))
        if not i:
            p.eq(outer,one,"interface_root")
            p.times3(at,item,tmp);p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32)
            p.eq(tmp,z,"bad");p.add(item,item,tmp);p.lt(item,end,"param1");p.jmp("bad");p.mark("param1")
    p.mark("interface_root");root();member("interface",missing="plain")
    member("types",missing="plain");array("plain")
    # Exact 64-byte hashes. A second reference selects the borrowed path.
    # A first reference needs one of the three operation names as well.
    p.mark("descriptor");p.eq(outer,z,"finish_types");p.lt(item,span,"extent");p.jmp("bad")
    p.mark("extent");p.times3(at,item,tmp);p.inc(at,at);p.read(end,at,0);p.shr(end,end,32)
    p.eq(end,z,"bad");p.add(end,end,item);p.lt(span,end,"bad");p.mov(obj,item)
    member("type_sha256","hash","next")
    p.times3(at,obj,tmp);p.read(digest,at,0);p.shr(digest,digest,32);p.eq(digest,z,"next")
    memory_type_fields(p,item,obj,end,k,bound,at,text,tmp,event,total,candidate,z,one)
    p.mark("number");p.mark("boolean");p.mark("next");p.mov(item,end);p.inc(outer,outer,-1);p.jmp("descriptor")
    p.mark("reference")
    for index,target in ((3,"borrowed"),(2,"operations_root")):
        load(text,index);p.eq(text,z,"skip"+str(index));p.set(tmp,-1);p.eq(text,tmp,"skip"+str(index))
        p.pair(event,digest,text,199,1,1);p.set(tmp,(64<<8)|1);p.eq(event,tmp,target)
        p.mark("skip"+str(index))
    p.jmp("next")
    p.mark("finish_types");load(tmp,2);p.set(text,-1);p.ne(tmp,text,"plain");p.jmp("scan_ops")
    p.mark("operations_root");p.set(tmp,-1);save(2,tmp);p.jmp("next")
    p.mark("scan_ops");root();load(obj,4);member("operations",missing="plain");array("plain")
    memory_route_operations(p,outer,item,span,at,tmp,end,z,obj,k,bound,text,event,total,one,offsets["op"])
    p.mark("plain");p.set(tmp,2);p.halt(tmp)
    p.mark("many");p.add(tmp,outer,outer);p.inc(tmp,tmp);p.halt(tmp)
    p.mark("borrowed");p.set(tmp,3);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def memory_cir_route():
    # Initial metadata (function/block counts, parameter tags), optional
    # operations array. Return function count*2 + borrowed route bit.
    p=Plan()
    functions,blocks,tag0,tag1,span,item,end,obj,k,bound,at,text,tmp,event,z,one=range(16)
    # Reuse blocks register for transient member-count only after the
    # early multi-function / multi-block decisions.
    p.set(z,0);p.set(one,1);p.add(functions,functions,functions)
    p.set(tmp,2);p.lt(tmp,functions,"borrowed");p.lt(one,blocks,"borrowed")
    p.eq(tag1,tmp,"borrowed");p.ne(tag0,tmp,"plain")
    p.count(tmp,0);p.eq(tmp,z,"plain")
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(tmp,2);p.read(tag0,tmp,0);p.mask(tag0,tag0,0xffffffff);p.set(item,1)
    memory_route_operations(p,tag0,item,span,at,tmp,end,z,obj,k,bound,text,event,blocks,one)
    p.mark("plain");p.halt(functions)
    p.mark("borrowed");p.inc(functions,functions);p.halt(functions)
    p.mark("bad");p.set(tmp,-1);p.halt(tmp)
    return p


def memory_operations_decode():
    # Whole operation-array projection into private zeroed m4_op rows.
    # Region 5 carries mode, literal-effect count, then packed requests
    # (low32 relative literal node, high32 descriptor offset + effect ID).
    # Numeric materialization remains a separately bounded AILIG effect.
    p=Plan()
    span,item,end,obj,k,bound,at,text,tmp,event,total,base,z,one,outer,scratch=range(16)
    # Bank offsets generated together with the host literal bank.
    # id, op, inputs, callee, storage, literal, heap, const.value, mem.alloc, call.memory
    keys={};offset=0
    for key in ("id","op","inputs","callee","storage","literal","heap","const.value","mem.alloc","call.memory"):
        keys[key]=offset;offset+=len(key)+1
    def member(key,name,missing="bad"):
        memory_member(p,name,keys[key],missing,obj,end,k,bound,at,text,tmp,event,total,z,one)
    def copy_text(dest,width):
        p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"bad")
        p.inc(at,at);p.read(tmp,at,0);p.shr(k,tmp,32);p.ne(k,one,"bad")
        p.mask(k,tmp,0xffffffff);p.set(tmp,3);p.lt(k,tmp,"bad");p.inc(k,k,-2)
        p.set(tmp,width);p.lt(k,tmp,dest+"copy");p.jmp("bad")
        p.mark(dest+"copy");p.inc(bound,base,{"id":0,"opcode":64,"callee":328}[dest])
        p.op(24,a=text,b=bound,c=k,imm=0x41);p.add(bound,bound,k);p.write(bound,z,4)
    def match(key,target):
        p.set(tmp,keys[key]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,target)
    p.set(z,0);p.set(one,1)
    p.count(tmp,5);p.set(k,258);p.ne(tmp,k,"bad")
    p.read(tmp,z,5);p.set(k,4);p.lt(k,tmp,"bad");p.read(tmp,one,5);p.ne(tmp,z,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(tmp,2);p.read(outer,tmp,0);p.mask(outer,outer,0xffffffff)
    p.set(tmp,256);p.lt(tmp,outer,"bad");p.set(tmp,440);p.rule(tmp,outer,tmp,111);p.count(at,4);p.ne(tmp,at,"bad")
    p.set(item,1);p.set(base,0)
    p.mark("operation");p.eq(outer,z,"done");p.lt(item,span,"extent");p.jmp("bad")
    p.mark("extent");p.times3(at,item,tmp);p.inc(at,at);p.read(end,at,0);p.shr(end,end,32)
    p.eq(end,z,"bad");p.add(end,end,item);p.lt(span,end,"bad")
    p.mov(obj,item);member("id","id");copy_text("id",64)
    p.mov(obj,item);member("op","opcode");copy_text("opcode",24)
    p.read(scratch,z,5);p.set(tmp,4);p.eq(scratch,tmp,"borrowed")
    p.mask(tmp,scratch,1);p.eq(tmp,z,"array_check");match("const.value","scalar_literal")
    p.mark("array_check");p.mask(tmp,scratch,2);p.eq(tmp,z,"normal");match("mem.alloc","array_literal");p.jmp("normal")
    p.mark("borrowed");match("const.value","scalar_literal");match("mem.alloc","heap");match("call.memory","callee");p.jmp("normal")
    p.mark("heap");p.mov(obj,item);member("storage","storage","normal")
    p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"normal")
    p.set(tmp,keys["heap"]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.ne(event,one,"normal")
    p.inc(tmp,base,428);p.op(22,a=tmp,b=one,imm=4);p.jmp("normal")
    p.mark("callee");p.mov(obj,item);member("callee","callee");copy_text("callee",64);p.jmp("normal")
    p.mark("scalar_literal");p.set(scratch,1);p.jmp("literal")
    p.mark("array_literal");p.set(scratch,2)
    p.mark("literal")
    # Insert effect kind into private descriptor offset before lookup;
    # scratch is not clobbered by member lookup.
    p.mov(obj,item);member("inputs","literalinputs")
    p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff);p.read(tmp,text,2)
    p.set(event,91);p.ne(tmp,event,"bad");p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32)
    p.set(bound,2);p.lt(tmp,bound,"bad");p.inc(at,at);p.read(tmp,at,0);p.mask(tmp,tmp,0xffffffff);p.ne(tmp,one,"bad")
    p.inc(obj,obj);member("literal","literalvalue")
    p.add(tmp,base,scratch);p.rule(event,obj,tmp,24);p.read(k,one,5)
    p.set(tmp,256);p.lt(k,tmp,"effect");p.jmp("bad")
    p.mark("effect");p.inc(tmp,k,2);p.write(tmp,event,5);p.inc(k,k);p.write(one,k,5);p.jmp("next")
    p.mark("normal");p.mov(obj,item);member("inputs","normalinputs")
    p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff);p.read(tmp,text,2)
    p.set(event,91);p.ne(tmp,event,"bad")
    p.inc(at,at);p.read(bound,at,0);p.shr(bound,bound,32);p.add(bound,obj,bound);p.lt(end,bound,"bad")
    p.inc(at,at);p.read(total,at,0);p.mask(total,total,0xffffffff);p.eq(total,z,"bad")
    p.read(tmp,z,5);p.set(k,4);p.eq(tmp,k,"three");p.set(k,2);p.jmp("arity")
    p.mark("three");p.set(k,3)
    p.mark("arity");p.lt(k,total,"bad")
    p.inc(k,obj);p.inc(scratch,base,88)
    p.mark("arg");p.eq(total,z,"argend");p.lt(k,bound,"argextent");p.jmp("bad")
    p.mark("argextent");p.times3(at,k,tmp);p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32)
    p.set(event,7);p.ne(tmp,event,"bad");p.sub(tmp,bound,k);p.lt(tmp,event,"bad")
    p.inc(tmp,k,4);p.times3(at,tmp,event);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"bad")
    p.inc(at,at);p.read(tmp,at,0);p.shr(event,tmp,32);p.ne(event,one,"bad")
    p.mask(tmp,tmp,0xffffffff);p.set(event,3);p.lt(tmp,event,"bad");p.inc(tmp,tmp,-2)
    p.set(event,80);p.lt(tmp,event,"argcopy");p.jmp("bad")
    p.mark("argcopy");p.op(24,a=text,b=scratch,c=tmp,imm=0x41);p.add(event,scratch,tmp);p.write(event,z,4)
    p.inc(scratch,scratch,80);p.inc(k,k,7);p.inc(total,total,-1);p.jmp("arg")
    p.mark("argend");p.ne(k,bound,"bad")
    p.mark("next");p.mov(item,end);p.inc(base,base,440);p.inc(outer,outer,-1);p.jmp("operation")
    p.mark("done");p.ne(item,span,"bad");p.set(tmp,2);p.read(tmp,tmp,0);p.mask(tmp,tmp,0xffffffff);p.inc(tmp,tmp);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def memory_function_lookup(result=False):
    # Shared descriptor scan. Input mode selects function-row name→hash
    # (return relative hash node +1) or hash→result tag. Last matching
    # valid row wins as in the portable reference; canonical validation
    # rejects ambiguous/duplicate definitions before emission.
    p=Plan()
    span,item,end,obj,k,bound,at,text,tmp,event,total,found,z,one,outer,*_=range(16)
    keys={};offset=0
    for key in ("name","type_sha256","type","result","kind","reference","u64"):
        keys[key]=offset;offset+=len(key)+1
    def member(key,name,missing="next"):
        memory_member(p,name,keys[key],missing,obj,end,k,bound,at,text,tmp,event,total,z,one)
    def text_at():
        p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"next")
    # Empty region 5 retains the single-query ABI. In batch mode it
    # contains a one-based cursor followed by shared string offsets.
    p.set(z,0);p.set(one,1);p.count(k,5);p.eq(k,z,"scan")
    p.set(tmp,65);p.lt(tmp,k,"bad");p.eq(k,one,"bad")
    p.inc(k,k,-1);p.set(tmp,184);p.rule(k,k,tmp,111);p.count(tmp,4);p.ne(tmp,k,"bad")
    p.write(z,one,5)
    p.mark("scan");p.set(found,0)
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(tmp,2);p.read(outer,tmp,0);p.mask(outer,outer,0xffffffff);p.set(item,1)
    p.mark("row");p.eq(outer,z,"done");p.lt(item,span,"extent");p.jmp("bad")
    p.mark("extent");p.times3(at,item,tmp);p.inc(at,at);p.read(end,at,0);p.shr(end,end,32)
    p.eq(end,z,"bad");p.add(end,end,item);p.lt(span,end,"bad")
    p.mov(obj,item);member("type_sha256" if result else "name","key");text_at()
    p.count(k,5);p.eq(k,z,"single");p.read(k,z,5)
    if result:
        p.read(tmp,k,5);p.eq(tmp,z,"bad");p.pair(event,text,tmp,199,1,1)
    else:
        p.inc(k,k,-1);p.set(tmp,184);p.rule(k,k,tmp,111);p.inc(k,k,64)
        p.pair(event,text,k,199,1,4)
    p.jmp("match");p.mark("single");p.pair(event,text,z,199,1,4)
    p.mark("match");p.mask(event,event,255);p.ne(event,one,"next")
    p.mov(obj,item)
    if result:
        member("type","type");member("result","result")
        # Preserve the result object in found? Use spare register 15.
        p.mov(15,obj);member("kind","kind","name");text_at()
        p.set(tmp,keys["reference"]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,"ref")
        p.mark("name");p.mov(obj,15);member("name","name","unrecognized");text_at()
        p.set(tmp,keys["u64"]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,"num")
        p.mark("unrecognized");p.set(found,0);p.jmp("next")
        p.mark("ref");p.set(found,2);p.jmp("next")
        p.mark("num");p.set(found,1)
    else:
        member("type_sha256","hash");text_at();p.inc(found,obj)
    p.mark("next");p.mov(item,end);p.inc(outer,outer,-1);p.jmp("row")
    p.mark("done");p.ne(item,span,"bad");p.count(bound,5);p.eq(bound,z,"scalar")
    p.eq(found,z,"bad");p.read(k,z,5)
    if result:
        p.inc(at,k,-1);p.set(tmp,184);p.rule(at,at,tmp,111);p.inc(at,at,144)
        p.op(22,a=at,b=found,imm=4)
    else:
        p.inc(obj,found,-1);p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32)
        p.eq(text,z,"bad");p.write(k,text,5)
    p.inc(k,k);p.write(z,k,5);p.ne(k,bound,"scan");p.halt(bound)
    p.mark("scalar");p.halt(found)
    p.mark("bad");p.halt(z)
    return p


def memory_type_catalogue():
    # Mode 0 scalar memory, 1 flat record, 2 borrowed memory.
    # state: mode, bit flags(array/unit/bool), function node+1,
    # reference length count, up to six length-node indices+1.
    p=Plan()
    span,item,end,obj,k,bound,at,text,tmp,event,total,candidate,z,one,outer,scratch=range(16)
    keys={};offset=0
    for key in ("type","kind","name","function","array","reference","target","length","unit","bool"):
        keys[key]=offset;offset+=len(key)+1
    def member(key,name,missing="next"):
        memory_member(p,name,keys[key],missing,obj,end,k,bound,at,text,tmp,event,total,z,one)
    def text_at(missing):
        p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,missing)
    def match(key,target):
        p.set(tmp,keys[key]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,target)
    def flag(value):
        p.read(tmp,one,4);p.set(event,value);p.rule(tmp,tmp,event,132);p.write(one,tmp,4)
    p.set(z,0);p.set(one,1);p.count(tmp,4);p.set(k,10);p.ne(tmp,k,"bad")
    p.read(scratch,z,4);p.set(tmp,2);p.lt(tmp,scratch,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(tmp,2);p.read(outer,tmp,0);p.mask(outer,outer,0xffffffff)
    p.eq(scratch,tmp,"start");p.set(tmp,6);p.add(tmp,tmp,scratch);p.lt(tmp,outer,"bad")
    p.mark("start");p.set(item,1)
    p.mark("row");p.eq(outer,z,"done");p.lt(item,span,"extent");p.jmp("bad")
    p.mark("extent");p.times3(at,item,tmp);p.inc(at,at);p.read(end,at,0);p.shr(end,end,32)
    p.eq(end,z,"bad");p.add(end,end,item);p.lt(span,end,"bad")
    p.mov(obj,item);member("type","type");p.mov(candidate,obj)
    p.set(tmp,2);p.eq(scratch,tmp,"name")
    member("kind","kind","name");text_at("name");match("function","function")
    p.ne(scratch,z,"next");match("array","array");match("reference","ref");p.jmp("name")
    p.mark("function");p.set(tmp,2);p.inc(event,candidate);p.write(tmp,event,4);p.jmp("next")
    p.mark("array");flag(1);p.jmp("next")
    p.mark("ref");p.mov(obj,candidate);member("target","target");member("length","length")
    p.set(tmp,3);p.read(k,tmp,4);p.set(event,6);p.lt(k,event,"length_store");p.jmp("bad")
    p.mark("length_store");p.inc(event,obj);p.inc(bound,k,4);p.write(bound,event,4);p.inc(k,k);p.write(tmp,k,4);p.jmp("next")
    p.mark("name");p.mov(obj,candidate);member("name","name");text_at("next");match("unit","unit")
    p.set(tmp,2);p.ne(scratch,tmp,"next");match("bool","bool");p.jmp("next")
    p.mark("unit");flag(2);p.jmp("next")
    p.mark("bool");flag(4)
    p.mark("next");p.mov(item,end);p.inc(outer,outer,-1);p.jmp("row")
    p.mark("done");p.ne(item,span,"bad");p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def memory_function_layout():
    # Scalar memory function descriptor: result width, parameter class,
    # slice/byte flags. Output four fixed u64 values, no host string tests.
    p=Plan()
    span,obj,k,bound,at,text,tmp,event,total,candidate,target,z,one,parameter,bytes_,scratch=range(16)
    keys={};offset=0
    for key in ("result","name","u64","u32","u8","parameters","kind","slice","element","reference","target","array"):
        keys[key]=offset;offset+=len(key)+1
    def member(key,name,missing):
        memory_member(p,name,keys[key],missing,obj,span,k,bound,at,text,tmp,event,total,z,one)
    def text_at(missing):
        p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,missing)
    def match(key,dest):
        p.set(tmp,keys[key]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,dest)
    p.set(z,0);p.set(one,1);p.count(tmp,4);p.set(k,4);p.ne(tmp,k,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(obj,0);member("result","result","parameter");member("name","resultname","parameter");text_at("parameter")
    match("u64","width8");match("u32","width4");match("u8","width1");p.jmp("parameter")
    p.mark("width8");p.set(tmp,8);p.jmp("width")
    p.mark("width4");p.set(tmp,4);p.jmp("width")
    p.mark("width1");p.set(tmp,1)
    p.mark("width");p.write(z,tmp,4)
    p.mark("parameter");p.set(parameter,1);p.set(bytes_,0);p.set(obj,0);member("parameters","parameters","finish")
    p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff);p.read(tmp,text,2);p.set(event,91);p.ne(tmp,event,"finish")
    p.inc(at,at,2);p.read(tmp,at,0);p.mask(tmp,tmp,0xffffffff);p.eq(tmp,z,"finish")
    p.inc(obj,obj);p.mov(candidate,obj)
    member("kind","kind","target");text_at("target");match("slice","slice");match("reference","ref");p.jmp("target")
    p.mark("slice");p.mov(obj,candidate);member("element","element","target");member("name","elementname","target");text_at("target")
    match("u8","span");p.jmp("target")
    p.mark("span");p.set(parameter,5);p.set(bytes_,1);p.set(tmp,2);p.write(tmp,one,4);p.jmp("finish")
    p.mark("ref");p.set(parameter,2)
    p.mark("target");p.mov(obj,candidate);member("target","target","finish");p.mov(target,obj)
    p.set(tmp,2);p.ne(parameter,tmp,"bytes")
    member("kind","targetkind","bytes");text_at("bytes");match("array","buffer");p.jmp("bytes")
    p.mark("buffer");p.set(parameter,5)
    p.mark("bytes");p.mov(obj,target);member("element","targetelement","finish");member("name","targetelementname","finish");text_at("finish")
    match("u8","byteflag");p.jmp("finish")
    p.mark("byteflag");p.set(bytes_,1)
    p.mark("finish");p.write(one,parameter,4);p.set(tmp,3);p.write(tmp,bytes_,4);p.halt(one)
    p.mark("bad");p.halt(z)
    return p


def memory_terminator_decode():
    # Regions 4=result, 5=condition, 6=two private borrowed_edge rows.
    # Result 1 return, 2 jump, 3 branch. Target/arguments use one common
    # bounded materialization loop, with true edge before false.
    p=Plan()
    span,obj,k,bound,at,text,tmp,event,total,base,z,one,stage,edge,unused1,unused2=range(16)
    keys={};offset=0
    for key in ("kind","return","jump","branch","value","source","condition","target","arguments","true_target","true_arguments","false_target","false_arguments"):
        keys[key]=offset;offset+=len(key)+1
    def member(key,name):
        memory_member(p,name,keys[key],"bad",obj,span,k,bound,at,text,tmp,event,total,z,one)
    def text_at():
        p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"bad")
    def match(key,target):
        p.set(tmp,keys[key]);p.pair(event,text,tmp,199,1,3);p.mask(event,event,255);p.eq(event,one,target)
    def copy(name,maximum,destination,region):
        text_at();p.inc(at,at);p.read(tmp,at,0);p.shr(k,tmp,32);p.ne(k,one,"bad")
        p.mask(k,tmp,0xffffffff);p.set(tmp,3);p.lt(k,tmp,"bad");p.inc(k,k,-2)
        p.set(tmp,maximum);p.lt(k,tmp,name+"copy");p.jmp("bad")
        p.mark(name+"copy");p.op(24,a=text,b=destination,c=k,imm=(region<<4)|1)
        p.add(tmp,destination,k);p.write(tmp,z,region)
    p.set(z,0);p.set(one,1);p.set(base,0)
    for region,size in ((4,80),(5,80),(6,648)):
        p.count(tmp,region);p.set(k,size);p.ne(tmp,k,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(obj,0);member("kind","kind");text_at();match("return","return");match("jump","jump");match("branch","branch");p.jmp("bad")
    p.mark("return");p.set(obj,0);member("value","value");member("source","returnsource");copy("result",80,z,4);p.halt(one)
    p.mark("jump");p.set(stage,1);p.set(obj,0);member("target","jump_target");p.jmp("targetproject")
    p.mark("branch");p.set(obj,0);member("condition","condition");member("source","conditionsource");copy("condition",80,z,5)
    p.set(stage,2);p.set(obj,0);member("true_target","true_target");p.jmp("targetproject")
    p.mark("false_target");p.set(stage,3);p.set(base,324);p.set(obj,0);member("false_target","false_target")
    p.mark("targetproject");copy("target",64,base,6);p.set(obj,0)
    p.eq(stage,one,"jump_args");p.set(tmp,2);p.eq(stage,tmp,"true_args")
    member("false_arguments","false_args");p.jmp("args")
    p.mark("jump_args");member("arguments","jump_args");p.jmp("args")
    p.mark("true_args");member("true_arguments","true_args")
    p.mark("args")
    p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff);p.read(tmp,text,2)
    p.set(event,91);p.ne(tmp,event,"bad")
    p.inc(at,at);p.read(bound,at,0);p.shr(bound,bound,32);p.add(bound,obj,bound);p.lt(span,bound,"bad")
    p.inc(at,at);p.read(total,at,0);p.mask(total,total,0xffffffff)
    p.set(tmp,3);p.lt(tmp,total,"bad");p.inc(tmp,base,304);p.op(22,a=tmp,b=total,imm=6)
    p.inc(k,obj);p.inc(edge,base,64)
    p.mark("arg");p.eq(total,z,"argend");p.lt(k,bound,"argextent");p.jmp("bad")
    p.mark("argextent");p.times3(at,k,tmp);p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32)
    p.set(event,5);p.ne(tmp,event,"bad");p.sub(tmp,bound,k);p.lt(tmp,event,"bad")
    p.inc(tmp,k,2);p.times3(at,tmp,event);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"bad")
    p.inc(at,at);p.read(tmp,at,0);p.shr(event,tmp,32);p.ne(event,one,"bad")
    p.mask(tmp,tmp,0xffffffff);p.set(event,3);p.lt(tmp,event,"bad");p.inc(tmp,tmp,-2)
    p.set(event,80);p.lt(tmp,event,"argcopy");p.jmp("bad")
    p.mark("argcopy");p.op(24,a=text,b=edge,c=tmp,imm=0x61);p.add(event,edge,tmp);p.write(event,z,6)
    p.inc(edge,edge,80);p.inc(k,k,5);p.inc(total,total,-1);p.jmp("arg")
    p.mark("argend");p.ne(k,bound,"bad");p.set(tmp,2);p.eq(stage,tmp,"false_target")
    p.eq(stage,one,"jump_done");p.set(tmp,3);p.halt(tmp)
    p.mark("jump_done");p.set(tmp,2);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def memory_hierarchy_decode(block=False):
    # Entire array -> fixed 96-byte effect rows. Region 4 is private
    # until success; offsets are 1-based relative packed-node ordinals.
    # Body row: name, blocks, count. Block row: name, parameters,
    # operations, terminator, arity, operation count. No host traversal.
    p=Plan()
    span,item,end,obj,k,bound,at,text,tmp,event,total,base,z,one,outer,scratch=range(16)
    keys={};offset=0
    for key in ("function","blocks","name","parameters","operations","terminator"):
        keys[key]=offset;offset+=len(key)+1
    def member(key):
        p.mov(obj,item)
        memory_member(p,key,keys[key],"bad",obj,end,k,bound,at,text,tmp,event,total,z,one)
    def field(dest):
        p.inc(tmp,obj);p.inc(at,base,dest);p.op(22,a=at,b=tmp,imm=4)
    def array_count(dest,minimum,maximum,key):
        p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff)
        p.read(tmp,text,2);p.set(event,91);p.ne(tmp,event,"bad")
        p.inc(at,at);p.read(tmp,at,0);p.shr(tmp,tmp,32);p.eq(tmp,z,"bad")
        p.sub(event,end,obj);p.lt(event,tmp,"bad")
        p.inc(at,at);p.read(total,at,0);p.mask(total,total,0xffffffff)
        p.set(tmp,minimum);p.lt(total,tmp,"bad");p.set(tmp,maximum);p.lt(tmp,total,"bad")
        p.inc(at,base,dest);p.op(22,a=at,b=total,imm=4)
    p.set(z,0);p.set(one,1);p.set(base,0)
    p.read(tmp,z,0);p.mask(tmp,tmp,0xffffffff);p.read(tmp,tmp,2);p.set(event,91);p.ne(tmp,event,"bad")
    p.read(span,one,0);p.shr(span,span,32);p.times3(tmp,span,at);p.count(at,0);p.ne(tmp,at,"bad")
    p.set(tmp,2);p.read(outer,tmp,0);p.mask(outer,outer,0xffffffff)
    p.set(tmp,255 if block else 64);p.lt(tmp,outer,"bad")
    p.set(tmp,96);p.rule(tmp,outer,tmp,111);p.count(at,4);p.ne(tmp,at,"bad")
    p.set(item,1)
    p.mark("row");p.eq(outer,z,"done");p.lt(item,span,"extent");p.jmp("bad")
    p.mark("extent");p.times3(at,item,tmp);p.inc(at,at);p.read(end,at,0);p.shr(end,end,32)
    p.eq(end,z,"bad");p.add(end,end,item);p.lt(span,end,"bad")
    member("name" if block else "function")
    p.times3(at,obj,tmp);p.read(text,at,0);p.shr(text,text,32);p.eq(text,z,"bad")
    p.inc(at,at);p.read(tmp,at,0);p.shr(k,tmp,32);p.ne(k,one,"bad")
    p.mask(k,tmp,0xffffffff);p.set(tmp,3);p.lt(k,tmp,"bad");p.inc(k,k,-2)
    p.set(tmp,64);p.lt(k,tmp,"namecopy");p.jmp("bad")
    p.mark("namecopy");p.op(24,a=text,b=base,c=k,imm=0x41);p.add(tmp,base,k);p.write(tmp,z,4)
    if block:
        member("parameters");field(64);array_count(76,1,3,"parameters")
        member("operations");field(68);array_count(80,0,256,"operations")
        member("terminator");field(72)
        p.times3(at,obj,tmp);p.read(text,at,0);p.mask(text,text,0xffffffff)
        p.read(tmp,text,2);p.set(event,123);p.ne(tmp,event,"bad")
    else:
        member("blocks");field(64);array_count(68,1,255,"blocks")
    p.mov(item,end);p.inc(base,base,96);p.inc(outer,outer,-1);p.jmp("row")
    p.mark("done");p.ne(item,span,"bad");p.set(tmp,2);p.read(tmp,tmp,0);p.mask(tmp,tmp,0xffffffff);p.inc(tmp,tmp);p.halt(tmp)
    p.mark("bad");p.halt(z)
    return p


def memory_source_terminator_decode(arena=False):
    # Exact canonical row grammar. Source bytes only, direct fixed
    # result/condition/edge grants; no host substring scans or offsets.
    p=Plan()
    mode,n,pos,dest,k,byte,tmp,want,argc,base,limit,z,one,*_=range(16)
    def expect(literal):
        for i in range(0,len(literal),4):
            raw=literal[i:i+4].encode()
            p.sub(tmp,n,pos);p.set(want,len(raw));p.lt(tmp,want,"bad")
            p.prefix(byte,pos,want,0);p.set(want,int.from_bytes(raw,"little"));p.ne(byte,want,"bad")
            p.inc(pos,pos,len(raw))
    def quoted(name,region,maximum,skip=False):
        p.set(k,0);p.set(limit,maximum)
        p.mark(name+"scan");p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(want,34);p.eq(byte,want,name+"end")
        p.eq(k,limit,"bad");p.eq(byte,z,"bad")
        if not skip:
            p.write(dest,byte,region);p.inc(dest,dest)
        p.inc(k,k);p.inc(pos,pos);p.jmp(name+"scan")
        p.mark(name+"end");p.eq(k,z,"bad")
        if not skip: p.write(dest,z,region)
        p.inc(pos,pos)
    def value(name,region):
        expect('{"source":"');quoted(name+"source",region,79)
        expect(',"type":"');quoted(name+"type",region,63,True);expect('}')
    def edge(name,offset,target):
        if arena:p.inc(base,13,117264+offset)
        else:p.set(base,offset)
        p.set(argc,0)
        p.mark(name+"args");p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(want,93);p.eq(byte,want,name+"target")
        p.set(tmp,3);p.eq(argc,tmp,"bad");p.set(tmp,80);p.rule(dest,argc,tmp,111);p.add(dest,dest,base);p.inc(dest,dest,64)
        value(name+"arg",3);p.inc(argc,argc)
        p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(want,93);p.eq(byte,want,name+"target")
        expect(',');p.eq(pos,n,"bad");p.read(byte,pos,0);p.set(want,93);p.eq(byte,want,"bad");p.jmp(name+"args")
        p.mark(name+"target");expect('],"'+target+'":"');p.mov(dest,base);quoted(name+"targetvalue",3,63)
        p.inc(tmp,base,304);p.op(22,a=tmp,b=argc,imm=3)
    p.set(z,0);p.set(one,1);p.set(pos,0);p.count(n,0)
    for region,size in (() if arena else ((1,80),(2,80),(3,648))):
        p.count(tmp,region);p.set(want,size);p.ne(tmp,want,"bad")
    p.eq(mode,one,"return");p.set(tmp,2);p.eq(mode,tmp,"jump");p.set(tmp,3);p.ne(mode,tmp,"bad")
    expect('branch {"condition":');p.inc(dest,13,117184) if arena else p.set(dest,0);value("condition",2)
    expect(',"false_arguments":[');edge("false",324,"false_target")
    expect(',"true_arguments":[');edge("true",0,"true_target");p.jmp("end")
    p.mark("jump");expect('jump {"arguments":[');edge("jump",0,"target");p.jmp("end")
    p.mark("return");expect('return {"value":');p.inc(dest,13,256) if arena else p.set(dest,0);value("return",1)
    p.mark("end");expect('}');p.ne(pos,n,"bad");p.halt(mode)
    p.mark("bad");p.halt(z)
    return p


def source_effect_executor():
    # 0 reusable line owner, 1 paths, 2 blocks, 3 scheduled triples,
    # 4 source, 5 state (six operand offsets, cursor, operation base and line size).
    p=Plan()
    def save(slot,r):
        p.set(14,slot);p.write(14,r,5)
    def get(r,slot):
        p.set(14,slot);p.read(r,14,5)
    def stage(plan,prefix,regions):
        # Logical line length replaces capacity in the embedded decoders.
        compose_stage(p,plan,prefix,regions,line_length=True)
    p.set(0,0);save(6,0)
    p.mark("next");get(0,6);p.count(1,3);p.eq(0,1,"done")
    p.read(2,0,3);p.inc(0,0);p.read(3,0,3);p.inc(0,0);p.read(4,0,3)
    p.inc(0,0);save(6,0);p.set(5,0);p.eq(4,5,"next")
    p.eq(3,5,"bad");p.add(6,2,3);p.count(7,4);p.lt(7,6,"bad")
    save(8,3);p.inc(8,3,8);p.count(9,0);p.lt(9,8,"grow");p.jmp("copy")
    p.mark("grow");p.op(16,a=8,imm=0)
    p.mark("copy");p.op(24,a=2,b=5,c=3,imm=4)
    p.set(8,8);p.op(23,a=3,b=5,c=8,imm=0)
    p.mask(6,4,255);p.shr(7,4,8);p.mask(7,7,255)
    p.set(8,184);p.rule(9,7,8,111);p.add(10,9,8);p.count(11,1);p.lt(11,10,"bad")
    p.set(8,7);p.eq(6,8,"function")
    p.shr(7,4,16);p.mask(7,7,255);p.inc(8,9,128);p.op(19,10,8,imm=1)
    p.lt(7,10,"block");p.jmp("bad")
    p.mark("block");p.inc(8,9,176);p.op(19,10,8,imm=1);p.add(7,7,10)
    p.set(8,117944);p.rule(9,7,8,111);p.add(10,9,8);p.count(11,2);p.lt(11,10,"bad")
    p.set(8,8);p.eq(6,8,"params");p.set(8,9);p.eq(6,8,"params")
    p.shr(7,4,24);p.set(8,10);p.eq(6,8,"let")
    for event,mode in ((11,2),(12,3),(13,1)):
        p.set(8,event);p.ne(6,8,"skip"+str(event));p.set(0,mode);p.ne(7,0,"bad");p.jmp("term")
        p.mark("skip"+str(event))
    p.jmp("bad")
    p.mark("function");p.set(0,1);p.inc(1,9,64);p.inc(2,9,144)
    stage(source_header_plan(),"fn_",{0:0,1:1});p.jmp("next")
    p.mark("params")
    for r,offset in enumerate((117120,64,117912,117924,112984)):p.inc(r,9,offset)
    stage(source_parameters_plan(),"params_",{0:0,1:2});p.jmp("next")
    p.mark("let");p.inc(8,9,112976);p.op(19,10,8,imm=2);p.lt(7,10,"op");p.jmp("bad")
    p.mark("op");p.set(8,440);p.rule(10,7,8,111);p.add(10,10,9);p.inc(1,10,336)
    save(7,1);p.set(0,0);p.inc(2,1,64)
    stage(source_header_plan(),"let_",{0:0,1:2})
    get(9,7)
    for slot,offset in enumerate((88,168,248,328,428,432)):
        p.inc(8,9,offset);save(slot,8)
    p.set(0,3);p.inc(1,9,64)
    stage(source_operation_plan(),"op_",{0:0,1:2,2:5})
    p.set(0,1);p.ne(15,0,"bad");p.jmp("next")
    p.mark("term");p.mov(13,9);p.inc(8,9,117928);p.inc(7,0,-1);p.op(22,a=8,b=7,imm=2)
    stage(memory_source_terminator_decode(True),"term_",{0:0,1:2,2:2,3:2})
    p.jmp("next")
    p.mark("done");p.set(0,0);p.op(16,a=0,imm=0);p.set(0,1);p.halt(0)
    p.mark("bad");p.set(0,0);p.op(16,a=0,imm=0);p.halt(0)
    return p


def memory_symbol_resolution(arena=False):
    # One checked pass over live operation descriptors. Identity uniqueness
    # and all three SSA references share one bounded search, including the
    # original missing-slot sentinel (258). No C string or per-op lookup.
    p=Plan()
    n,arity,i,base,phase,q,length,candidate,end,off,at,a,b,z,one,tmp=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0)
    p.set(tmp,2);p.lt(arity,tmp,"bad");p.set(tmp,3);p.lt(tmp,arity,"bad")
    p.add(tmp,n,arity);p.set(a,258);p.lt(a,tmp,"bad")
    if not arena:
        p.count(tmp,0);p.set(a,192);p.ne(tmp,a,"bad")
        p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(a,1);p.ne(tmp,a,"bad")
    if arena:p.read(base,z,7);p.inc(base,base,336)
    p.mark("operation");p.eq(i,n,"done");p.set(phase,0);p.mov(q,base)
    p.set(length,0)
    p.mark("identity");p.set(tmp,64);p.eq(length,tmp,"bad")
    p.add(at,q,length);p.read(a,at,1);p.eq(a,z,"identity_end")
    p.rule(tmp,a,length,145);p.ne(tmp,one,"bad");p.set(tmp,46);p.eq(a,tmp,"bad");p.set(tmp,45);p.eq(a,tmp,"bad")
    p.inc(length,length);p.jmp("identity")
    p.mark("identity_end");p.eq(length,z,"bad");p.set(tmp,5);p.ne(length,tmp,"duplicate")
    p.set(tmp,4);p.prefix(a,q,tmp,1);p.set(tmp,int.from_bytes(b"para","little"));p.ne(a,tmp,"duplicate")
    p.inc(at,q,4);p.read(a,at,1);p.set(tmp,109);p.eq(a,tmp,"bad")
    p.mark("duplicate");p.mov(candidate,arity);p.add(end,i,arity);p.jmp("search")
    p.mark("operand");p.set(length,0);p.set(tmp,80);p.rule(q,phase,tmp,111);p.inc(q,q,8);p.add(q,q,base)
    p.mark("length");p.set(tmp,80);p.eq(length,tmp,"missing");p.add(at,q,length);p.read(a,at,1)
    p.eq(a,z,"range");p.inc(length,length);p.jmp("length")
    p.mark("range");p.set(tmp,7);p.lt(length,tmp,"missing");p.set(tmp,69);p.lt(tmp,length,"missing")
    p.set(tmp,4);p.prefix(a,q,tmp,1);p.set(tmp,int.from_bytes(b"para","little"));p.ne(a,tmp,"value_ref")
    p.inc(at,q,4);p.set(tmp,2);p.prefix(a,at,tmp,1);p.set(tmp,int.from_bytes(b"m:","little"));p.ne(a,tmp,"value_ref")
    p.inc(q,q,6);p.inc(length,length,-6);p.set(candidate,0);p.mov(end,arity);p.jmp("search")
    p.mark("value_ref");p.inc(length,length,-6);p.add(at,q,length)
    p.set(tmp,4);p.prefix(a,at,tmp,1);p.set(tmp,int.from_bytes(b":val","little"));p.ne(a,tmp,"missing")
    p.inc(at,at,4);p.set(tmp,2);p.prefix(a,at,tmp,1);p.set(tmp,int.from_bytes(b"ue","little"));p.ne(a,tmp,"missing")
    p.mov(candidate,arity);p.add(end,i,arity)
    p.mark("search");p.eq(candidate,end,"missing")
    p.lt(candidate,arity,"parameter");p.sub(at,candidate,arity);p.set(tmp,440);p.rule(at,at,tmp,111)
    if arena:p.read(tmp,z,7);p.add(at,at,tmp);p.inc(at,at,336)
    p.add(tmp,at,length);p.read(a,tmp,1);p.jmp("check_length")
    p.mark("parameter");p.set(tmp,64);p.rule(at,candidate,tmp,111)
    if arena:p.read(tmp,z,7);p.add(at,at,tmp);p.inc(at,at,64)
    p.add(tmp,at,length);p.read(a,tmp,0)
    p.mark("check_length");p.ne(a,z,"next");p.set(off,0)
    p.mark("chunk");p.sub(tmp,length,off);p.set(a,8);p.lt(a,tmp,"wide");p.jmp("compare")
    p.mark("wide");p.mov(tmp,a)
    p.mark("compare");p.add(a,q,off);p.prefix(b,a,tmp,1);p.add(a,at,off)
    p.lt(candidate,arity,"parameter_read");p.prefix(a,a,tmp,1);p.jmp("match")
    p.mark("parameter_read");p.prefix(a,a,tmp,0)
    p.mark("match");p.ne(a,b,"next");p.add(off,off,tmp);p.ne(off,length,"chunk")
    p.eq(phase,z,"bad");p.jmp("store")
    p.mark("next");p.inc(candidate,candidate);p.jmp("search")
    p.mark("missing");p.eq(phase,z,"advance");p.set(candidate,258)
    p.mark("store");p.set(tmp,4);p.rule(at,phase,tmp,111);p.inc(at,at,392);p.add(at,at,base);p.op(22,a=at,b=candidate,imm=1)
    p.mark("advance");p.inc(phase,phase);p.set(tmp,4);p.ne(phase,tmp,"operand")
    p.inc(i,i);p.inc(base,base,440);p.jmp("operation")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def memory_reference_slots(arena=False):
    # Bounded SSA queries of 80 bytes each; resolve all ports directly
    # into the published slot vector. Optional expected type for return
    # or predicate; branch port tags are checked by the edge plan.
    p=Plan()
    n,arity,queries,tag,i,q,length,candidate,end,off,at,a,b,z,one,tmp=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0)
    p.set(tmp,2);p.lt(arity,tmp,"bad");p.set(tmp,3);p.lt(tmp,arity,"bad");p.lt(tmp,queries,"bad")
    p.add(tmp,n,arity);p.set(a,258);p.lt(a,tmp,"bad")
    if not arena:
        p.count(tmp,0);p.set(a,192);p.ne(tmp,a,"bad")
        p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(a,1);p.ne(tmp,a,"bad")
    if not arena:
        p.set(tmp,80);p.rule(tmp,queries,tmp,111);p.count(a,2);p.ne(tmp,a,"bad")
        p.count(tmp,3);p.ne(tmp,queries,"bad")
        p.eq(tag,z,"query");p.count(tmp,4);p.add(a,n,arity);p.ne(tmp,a,"bad")
    p.mark("query");p.eq(i,queries,"done");p.set(tmp,80);p.rule(q,i,tmp,111);p.set(length,0)
    if arena:p.set(tmp,2);p.read(tmp,tmp,7);p.add(q,q,tmp)
    p.mark("length");p.set(tmp,80);p.eq(length,tmp,"bad");p.add(at,q,length);p.read(a,at,2)
    p.eq(a,z,"range");p.inc(length,length);p.jmp("length")
    p.mark("range");p.set(tmp,7);p.lt(length,tmp,"bad");p.set(tmp,69);p.lt(tmp,length,"bad")
    p.set(tmp,4);p.prefix(a,q,tmp,2);p.set(tmp,int.from_bytes(b"para","little"));p.ne(a,tmp,"value")
    p.inc(at,q,4);p.set(tmp,2);p.prefix(a,at,tmp,2);p.set(tmp,int.from_bytes(b"m:","little"));p.ne(a,tmp,"value")
    p.inc(q,q,6);p.inc(length,length,-6);p.set(candidate,0);p.mov(end,arity);p.jmp("search")
    p.mark("value");p.inc(length,length,-6);p.add(at,q,length)
    p.set(tmp,4);p.prefix(a,at,tmp,2);p.set(tmp,int.from_bytes(b":val","little"));p.ne(a,tmp,"bad")
    p.inc(at,at,4);p.set(tmp,2);p.prefix(a,at,tmp,2);p.set(tmp,int.from_bytes(b"ue","little"));p.ne(a,tmp,"bad")
    p.mov(candidate,arity);p.add(end,n,arity)
    p.mark("search");p.eq(candidate,end,"bad")
    p.lt(candidate,arity,"parameter");p.sub(at,candidate,arity);p.set(tmp,440);p.rule(at,at,tmp,111)
    if arena:p.read(tmp,z,7);p.add(at,at,tmp);p.inc(at,at,336)
    p.add(tmp,at,length);p.read(a,tmp,1);p.jmp("check_length")
    p.mark("parameter");p.set(tmp,64);p.rule(at,candidate,tmp,111)
    if arena:p.read(tmp,z,7);p.add(at,at,tmp);p.inc(at,at,64)
    p.add(tmp,at,length);p.read(a,tmp,0)
    p.mark("check_length");p.ne(a,z,"next");p.set(off,0)
    p.mark("chunk");p.sub(tmp,length,off);p.set(a,8);p.lt(a,tmp,"wide");p.jmp("compare")
    p.mark("wide");p.mov(tmp,a)
    p.mark("compare");p.add(a,q,off);p.prefix(b,a,tmp,2);p.add(a,at,off)
    p.lt(candidate,arity,"parameter_read");p.prefix(a,a,tmp,1);p.jmp("match")
    p.mark("parameter_read");p.prefix(a,a,tmp,0)
    p.mark("match");p.ne(a,b,"next");p.add(off,off,tmp);p.ne(off,length,"chunk")
    p.eq(tag,z,"publish");p.read(a,candidate,4);p.ne(a,tag,"bad")
    p.mark("publish")
    if arena:
        p.set(tmp,3);p.read(tmp,tmp,7);p.add(at,i,i);p.add(at,at,at);p.add(at,at,tmp)
        p.op(22,a=at,b=candidate,imm=1)
    else:p.write(i,candidate,3)
    p.inc(i,i);p.jmp("query")
    p.mark("next");p.inc(candidate,candidate);p.jmp("search")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def borrowed_edge_rows(arena=False):
    # Resolve target identity and check typed unique ports directly from
    # the 324-byte edge and strided block catalogue. Publish only target.
    p=Plan()
    n,count,target,base,arity,i,slot,tag,actual,j,prior,tmp,pos,z,one,spare=range(16)
    p.set(z,0);p.set(one,1);p.set(target,0);p.set(base,0)
    p.set(tmp,255);p.lt(tmp,n,"bad");p.set(tmp,258);p.lt(tmp,count,"bad")
    if arena:
        p.set(spare,4);p.read(spare,spare,7);p.set(base,16);p.read(base,base,7)
    else:
        p.count(tmp,0);p.set(pos,324);p.ne(tmp,pos,"bad")
        p.set(tmp,117944);p.rule(tmp,n,tmp,111);p.count(pos,1);p.ne(tmp,pos,"bad")
        p.count(tmp,2);p.ne(tmp,count,"bad")
    if arena:p.inc(pos,spare,304)
    else:p.set(pos,304)
    p.set(tmp,4);p.prefix(arity,pos,tmp,0)
    p.set(tmp,2);p.lt(arity,tmp,"bad");p.set(tmp,3);p.lt(tmp,arity,"bad")
    p.mark("target");p.eq(target,n,"bad");p.inc(pos,base,117120)
    if arena:
        # Compare exactly one 64-byte name field, including its terminator.
        p.set(j,0)
        p.mark("name");p.set(tmp,64);p.eq(j,tmp,"bad");p.add(tmp,spare,j);p.read(actual,tmp,0)
        p.add(tmp,pos,j);p.read(tag,tmp,1);p.ne(actual,tag,"different");p.eq(actual,z,"found")
        p.inc(j,j);p.jmp("name")
        p.mark("different")
    else:p.pair(tmp,z,pos,199,0,1);p.mask(tmp,tmp,255);p.eq(tmp,one,"found")
    p.inc(target,target);p.inc(base,base,117944);p.jmp("target")
    p.mark("found");p.inc(pos,base,117924);p.set(tmp,4);p.prefix(actual,pos,tmp,1);p.ne(actual,arity,"bad")
    p.set(i,0)
    p.mark("port");p.eq(i,arity,"publish")
    p.set(tmp,4);p.rule(pos,i,tmp,111);p.inc(pos,pos,312)
    if arena:p.add(pos,pos,spare)
    p.prefix(slot,pos,tmp,0)
    p.lt(slot,count,"typed");p.jmp("bad")
    p.mark("typed");p.set(tmp,4);p.rule(pos,i,tmp,111);p.inc(pos,pos,117912);p.add(pos,pos,base);p.prefix(tag,pos,tmp,1)
    p.read(actual,slot,2);p.ne(actual,tag,"bad");p.set(tmp,2);p.ne(tag,tmp,"next");p.set(j,0)
    p.mark("prior");p.eq(j,i,"next");p.set(tmp,4);p.rule(pos,j,tmp,111);p.inc(pos,pos,312)
    if arena:p.add(pos,pos,spare)
    p.prefix(prior,pos,tmp,0)
    p.eq(slot,prior,"bad");p.inc(j,j);p.jmp("prior")
    p.mark("next");p.inc(i,i);p.jmp("port")
    p.mark("publish");p.inc(target,target);p.halt(target)
    p.mark("bad");p.halt(z)
    return p


def memory_scalar_metadata(extended=False):
    # Validated operation rows -> scalar/byte kind and type-machine word.
    # Region 0 is the mutable 440-byte row ABI, 1 is the packed metadata.
    p=Plan()
    n,byte,config,i,base,pos,k,a,b,c,kind,route,tmp,z,one,work=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0)
    p.set(tmp,256);p.lt(tmp,n,"bad");p.lt(one,byte,"bad")
    p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(pos,0);p.ne(tmp,pos,"bad")
    p.count(pos,1);p.ne(n,pos,"bad")
    p.mark("row");p.eq(i,n,"done");p.inc(pos,base,64);p.set(k,0)
    if extended:
        offset=0
        for kind_id,name in enumerate(("u64.sub.wrapping","u64.mul.wrapping","u64.and","u64.or","u64.xor"),24):
            p.set(tmp,offset);p.pair(kind,pos,tmp,199,0,3);p.mask(kind,kind,255)
            p.ne(kind,one,"nextbinary"+str(kind_id))
            if kind_id in (25,27):p.eq(byte,one,"nextbinary"+str(kind_id))
            p.set(work,kind_id);p.set(kind,6);p.set(route,0);p.eq(byte,one,"publish")
            p.set(route,4);p.jmp("publish")
            p.mark("nextbinary"+str(kind_id));offset+=len(name)+1
    p.mark("length");p.set(tmp,24);p.eq(k,tmp,"bad");p.add(tmp,pos,k);p.read(tmp,tmp,0)
    p.eq(tmp,z,"classified");p.inc(k,k);p.jmp("length")
    p.mark("classified");p.eq(k,z,"bad");p.eq(byte,z,"scalar")
    p.set(a,0);p.set(b,0);p.set(c,0);p.set(tmp,8);p.lt(k,tmp,"short_a")
    p.prefix(a,pos,tmp,0);p.sub(k,k,tmp);p.inc(pos,pos,8);p.eq(k,z,"byte_kind")
    p.lt(k,tmp,"short_b");p.prefix(b,pos,tmp,0);p.sub(k,k,tmp);p.inc(pos,pos,8)
    p.eq(k,z,"byte_kind");p.prefix(c,pos,k,0);p.jmp("byte_kind")
    p.mark("short_a");p.prefix(a,pos,k,0);p.jmp("byte_kind")
    p.mark("short_b");p.prefix(b,pos,k,0)
    p.mark("byte_kind");p.op(9,kind,a,b,c,103);p.eq(kind,z,"bad")
    p.shr(work,kind,8);p.mask(kind,kind,255);p.set(route,0);p.jmp("publish")
    p.mark("scalar");p.set(tmp,16);p.eq(k,tmp,"add")
    p.set(tmp,8);p.lt(k,tmp,"bad");p.set(tmp,9);p.lt(tmp,k,"bad")
    p.set(tmp,8);p.prefix(a,pos,tmp,0);p.inc(pos,pos,8);p.read(b,pos,0)
    p.rule(kind,a,b,301);p.rule(route,kind,config,303);p.set(tmp,-1);p.eq(route,tmp,"bad")
    p.mov(work,kind);p.jmp("publish")
    p.mark("add");p.set(tmp,8);p.prefix(a,pos,tmp,0);p.inc(pos,pos,8);p.prefix(b,pos,tmp,0)
    p.rule(kind,a,b,300);p.set(tmp,6);p.ne(kind,tmp,"bad");p.mov(work,kind);p.set(route,4)
    p.mark("publish");p.inc(pos,base,392);p.op(22,a=pos,b=work,imm=0)
    p.inc(pos,base,396);p.set(tmp,4);p.prefix(a,pos,tmp,0)
    p.inc(pos,base,168);p.read(b,pos,0);p.ne(b,z,"second");p.set(b,65535);p.jmp("pack")
    p.mark("second");p.inc(pos,base,400);p.set(tmp,4);p.prefix(b,pos,tmp,0)
    p.mark("pack");p.set(tmp,65536);p.rule(b,b,tmp,111);p.add(b,b,a);p.rule(b,b,tmp,111)
    p.set(tmp,256);p.rule(route,route,tmp,111);p.add(b,b,route);p.add(b,b,kind)
    p.write(i,b,1);p.inc(i,i);p.inc(base,base,440);p.jmp("row")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def memory_encode_shapes(extended=False):
    # Project canonical encode shapes directly from the validated row ABI.
    p=Plan()
    n,array,profile,i,base,pos,kind,argc,shape,tmp,z,one=range(12)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0)
    p.set(tmp,256);p.lt(tmp,n,"bad");p.lt(one,array,"bad")
    p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(pos,0);p.ne(pos,tmp,"bad")
    p.count(pos,1);p.ne(pos,n,"bad")
    p.mark("row");p.eq(i,n,"done");p.inc(pos,base,392);p.set(tmp,4);p.prefix(kind,pos,tmp,0)
    p.inc(pos,base,420);p.prefix(argc,pos,tmp,0);p.set(tmp,3);p.lt(tmp,argc,"bad")
    if extended:
        p.set(tmp,24);p.lt(kind,tmp,"encode")
        p.set(tmp,28);p.lt(tmp,kind,"bad");p.set(kind,6)
        p.mark("encode")
    p.rule(shape,kind,array,304);p.op(9,shape,kind,profile,shape,91)
    p.set(tmp,-1);p.eq(shape,tmp,"bad");p.shr(tmp,shape,56);p.ne(tmp,z,"bad")
    p.set(tmp,65536)
    for _ in range(3):p.rule(argc,argc,tmp,111)
    p.set(tmp,256);p.rule(argc,argc,tmp,111);p.add(shape,shape,argc)
    p.write(i,shape,1);p.inc(i,i);p.inc(base,base,440);p.jmp("row")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def borrowed_semantic_metadata(extended=False,arena=False):
    # Resolved row fields -> checked type-machine inputs plus private
    # classification/callee fields. Signature rows carry names and shape;
    # binding non-contiguous entry blocks is the only host-side traversal.
    p=Plan()
    n,f,functions,i,base,kind,meta,a,b,c,sig,pos,tmp,z,one,k=range(16)
    def read(field,d):
        p.inc(pos,base,field);p.set(tmp,4);p.prefix(d,pos,tmp,0)
    def write(field,d):
        p.inc(pos,base,field);p.op(22,a=pos,b=d,imm=0)
    def missing(field,d,mode):
        p.inc(pos,base,field);p.read(tmp,pos,0);p.set(d,65535)
        p.eq(tmp,z,mode+"end");p.set(d,0);p.mark(mode+"end")
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0)
    p.set(tmp,256);p.lt(tmp,n,"bad");p.set(tmp,64);p.lt(tmp,functions,"bad");p.lt(f,functions,"extent");p.jmp("bad")
    p.mark("extent")
    if arena:p.read(base,z,7);p.inc(base,base,336)
    else:p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(pos,0);p.ne(tmp,pos,"bad")
    p.set(tmp,72);p.rule(tmp,functions,tmp,111);p.count(pos,1);p.ne(tmp,pos,"bad")
    if not arena:p.add(tmp,n,n);p.count(pos,2);p.ne(tmp,pos,"bad")
    p.mark("operation");p.eq(i,n,"done");p.set(sig,0)
    p.inc(pos,base,64);p.set(tmp,0);p.pair(kind,pos,tmp,199,0,3);p.mask(kind,kind,255);p.eq(kind,one,"constant")
    p.set(tmp,12);p.pair(kind,pos,tmp,199,0,3);p.mask(kind,kind,255);p.eq(kind,one,"call")
    if extended:
        offset=24
        for kind_id,name in enumerate(("u64.sub.wrapping","u64.mul.wrapping","u64.and","u64.or","u64.xor"),24):
            p.set(tmp,offset);p.pair(kind,pos,tmp,199,0,3);p.mask(kind,kind,255)
            p.ne(kind,one,"nextbinary"+str(kind_id));p.set(kind,kind_id);p.jmp("normal")
            p.mark("nextbinary"+str(kind_id));offset+=len(name)+1
    p.set(k,0)
    p.mark("length");p.set(tmp,24);p.eq(k,tmp,"bad");p.add(tmp,pos,k);p.read(tmp,tmp,0);p.eq(tmp,z,"classify");p.inc(k,k);p.jmp("length")
    p.mark("classify");p.set(tmp,16);p.eq(k,tmp,"mixed");p.set(tmp,6);p.eq(k,tmp,"comparison")
    p.set(tmp,8);p.eq(k,tmp,"memory");p.set(tmp,9);p.ne(k,tmp,"bad")
    p.mark("memory");p.set(tmp,8);p.prefix(a,pos,tmp,0);p.inc(tmp,pos,8);p.read(b,tmp,0);p.rule(kind,a,b,301);p.jmp("normal")
    p.mark("mixed");p.set(tmp,8);p.prefix(a,pos,tmp,0);p.inc(pos,pos,8);p.prefix(b,pos,tmp,0);p.rule(kind,a,b,300);p.jmp("normal")
    p.mark("comparison");p.set(tmp,6);p.prefix(a,pos,tmp,0);p.rule(kind,a,k,302)
    p.mark("normal");p.eq(kind,z,"bad");p.set(tmp,255);p.lt(tmp,kind,"bad")
    read(396,a);missing(168,b,"normal_y");p.set(tmp,65535);p.eq(b,tmp,"normal_z")
    read(400,b)
    p.mark("normal_z");missing(248,c,"normal_third");write(404,z);p.jmp("pack")
    p.mark("constant");p.set(kind,13);missing(88,a,"const_x");missing(168,b,"const_y");missing(248,c,"const_z")
    write(396,z);write(400,z);write(404,z);p.jmp("pack")
    p.mark("call");p.set(k,0);p.inc(pos,base,328)
    p.mark("callee");p.eq(k,functions,"bad");p.set(tmp,72);p.rule(tmp,k,tmp,111)
    p.pair(kind,pos,tmp,199,0,1);p.mask(kind,kind,255);p.eq(kind,one,"callee_found");p.inc(k,k);p.jmp("callee")
    p.mark("callee_found");p.eq(k,f,"bad");p.inc(tmp,tmp,64);p.set(pos,8);p.prefix(sig,tmp,pos,1)
    p.set(kind,12);write(408,k);p.mask(k,sig,255);write(420,k)
    p.shr(tmp,sig,8);p.mask(tmp,tmp,255);write(412,tmp)
    p.shr(tmp,sig,16);p.mask(tmp,tmp,255);write(416,tmp)
    read(396,a);missing(168,b,"call_y");p.set(tmp,65535);p.eq(b,tmp,"call_z");read(400,b)
    p.mark("call_z");p.set(tmp,3);p.eq(k,tmp,"third")
    missing(248,c,"call_extra");write(404,z);p.jmp("pack")
    p.mark("third");read(404,c)
    p.mark("pack");write(392,kind)
    # Pack in reverse order using 16-bit limbs; preserve the original
    # heap and unresolved/absent sentinel semantics.
    p.set(k,65536);p.rule(meta,c,k,111);p.add(meta,meta,b);p.rule(meta,meta,k,111);p.add(meta,meta,a)
    p.rule(meta,meta,k,111);p.add(meta,meta,kind)
    p.inc(pos,base,428);p.read(tmp,pos,0);p.eq(tmp,z,"metadata");p.inc(meta,meta,256)
    p.mark("metadata");p.add(pos,i,i);p.write(pos,meta,2);p.inc(pos,pos);p.write(pos,sig,2)
    p.inc(base,base,440);p.inc(i,i);p.jmp("operation")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def borrowed_allocation_publish(arena=False):
    # Publish only allocation ordinals selected by type validation.
    p=Plan()
    n,i,base,at,kind,tmp,z,one,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0)
    if arena:p.read(base,z,7);p.inc(base,base,336)
    else:p.count(tmp,1);p.ne(tmp,n,"bad");p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(at,0);p.ne(tmp,at,"bad")
    p.mark("row");p.eq(i,n,"done");p.inc(at,base,392);p.set(tmp,4);p.prefix(kind,at,tmp,0);p.ne(kind,one,"next")
    p.read(tmp,i,1);p.set(kind,5);p.lt(tmp,kind,"store");p.jmp("bad")
    p.mark("store");p.inc(at,base,424);p.op(22,a=at,b=tmp,imm=0)
    p.mark("next");p.inc(i,i);p.inc(base,base,440);p.jmp("row")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def borrowed_loan_metadata():
    # Direct descriptor grants after type validation. Return-origin effects
    # read only the previously published path summary; no host op loop.
    p=Plan()
    n,functions,stride,origin,i,base,meta,kind,first,second,at,tmp,k,z,one,a=range(16)
    def read(field,d):
        p.inc(at,base,field);p.set(tmp,4);p.prefix(d,at,tmp,0)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0)
    p.set(tmp,256);p.lt(tmp,n,"bad");p.set(tmp,64);p.lt(tmp,functions,"bad")
    p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(at,0);p.ne(tmp,at,"bad")
    p.rule(tmp,functions,stride,111);p.count(at,1);p.ne(tmp,at,"bad")
    p.inc(tmp,origin,4);p.lt(stride,tmp,"bad")
    p.times3(tmp,n,at);p.count(at,2);p.ne(tmp,at,"bad")
    p.mark("op");p.eq(i,n,"done");read(392,kind);p.mov(meta,kind)
    p.set(first,0);p.set(second,0);p.eq(kind,one,"allocate")
    p.set(tmp,2);p.eq(kind,tmp,"first");p.set(tmp,3);p.eq(kind,tmp,"first");p.set(tmp,4);p.eq(kind,tmp,"first")
    p.set(tmp,12);p.ne(kind,tmp,"store");read(396,first)
    read(412,k);p.set(tmp,2);p.ne(k,tmp,"result")
    read(400,second);p.inc(meta,meta,16777216)
    p.mark("result");read(416,k);p.set(tmp,2);p.ne(k,tmp,"store")
    read(408,k);p.lt(k,functions,"origin");p.jmp("bad")
    p.mark("origin");p.rule(at,k,stride,111);p.add(at,at,origin);p.set(tmp,4);p.prefix(k,at,tmp,1)
    p.eq(k,z,"bad");p.set(tmp,3);p.lt(tmp,k,"bad");p.set(tmp,65536);p.rule(k,k,tmp,111);p.add(meta,meta,k);p.jmp("store")
    p.mark("first");read(396,first);p.jmp("store")
    p.mark("allocate");read(424,k);p.set(tmp,5);p.lt(k,tmp,"allocation");p.jmp("bad")
    p.mark("allocation");p.set(a,2048)
    p.mark("power");p.eq(k,z,"mask");p.add(a,a,a);p.inc(k,k,-1);p.jmp("power")
    p.mark("mask");p.add(meta,meta,a)
    p.mark("store");p.times3(at,i,tmp);p.write(at,meta,2);p.inc(at,at);p.write(at,first,2);p.inc(at,at);p.write(at,second,2)
    p.inc(i,i);p.inc(base,base,440);p.jmp("op")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def borrowed_loan_repeat(integrated=False):
    # n, arity, live, function count, path stride, return-origin offset,
    # allocation count, heap flag; grants: mutable operations, callee
    # summaries, mutable loan slots. Pure rules 74/75 remain authoritative.
    # All mutations are private until the containing path is accepted.
    p=Plan()
    n,arity,live,functions,stride,origin,alloc,heap,i,base,meta,a,b,tmp,z,one=range(16)
    def field(off,d):
        p.inc(tmp,base,off);p.op(19,d,tmp,imm=0)
    p.set(z,0);p.set(one,1);p.set(i,0)
    if not integrated:p.set(base,0)
    p.set(tmp,256);p.lt(tmp,n,"bad");p.set(tmp,2);p.lt(arity,tmp,"bad")
    p.set(tmp,3);p.lt(tmp,arity,"bad");p.set(tmp,255);p.lt(tmp,live,"bad")
    p.eq(functions,z,"bad");p.set(tmp,64);p.lt(tmp,functions,"bad")
    p.set(tmp,5);p.lt(tmp,alloc,"bad");p.inc(tmp,origin,4);p.lt(stride,tmp,"bad")
    p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(a,0)
    if integrated:p.add(tmp,tmp,base);p.lt(a,tmp,"bad")
    else:p.ne(a,tmp,"bad")
    p.rule(tmp,functions,stride,111);p.count(a,1);p.ne(a,tmp,"bad")
    p.add(tmp,n,arity);p.count(a,2)
    if integrated:p.lt(a,tmp,"bad")
    else:p.ne(a,tmp,"bad")
    p.mark("operation");p.eq(i,n,"done");field(392,meta)
    p.set(a,0);p.set(b,0);p.eq(meta,one,"allocate")
    p.set(tmp,2);p.eq(meta,tmp,"access");p.set(tmp,3);p.eq(meta,tmp,"access")
    p.set(tmp,4);p.eq(meta,tmp,"access");p.set(tmp,12);p.ne(meta,tmp,"transition")
    field(396,a);field(412,b);p.set(tmp,2);p.ne(b,tmp,"no_second")
    field(400,b);p.inc(meta,meta,16777216);p.jmp("return_origin")
    p.mark("no_second");p.set(b,0)
    p.mark("return_origin");field(416,tmp)
    p.set(a,2);p.ne(tmp,a,"restore_first")
    field(408,tmp);p.lt(tmp,functions,"callee");p.jmp("bad")
    p.mark("callee");p.rule(tmp,tmp,stride,111);p.add(tmp,tmp,origin);p.op(19,tmp,tmp,imm=1)
    p.eq(tmp,z,"bad");p.set(a,3);p.lt(a,tmp,"bad")
    p.set(a,65536);p.rule(tmp,tmp,a,111);p.add(meta,meta,tmp)
    p.mark("restore_first");field(396,a);p.jmp("transition")
    p.mark("access");field(396,a);p.jmp("transition")
    p.mark("allocate");field(424,b);p.set(tmp,5);p.lt(b,tmp,"bit");p.jmp("bad")
    p.mark("bit");p.set(a,2048)
    p.mark("power");p.eq(b,z,"mask");p.add(a,a,a);p.inc(b,b,-1);p.jmp("power")
    p.mark("mask");p.add(meta,meta,a);p.set(a,0)
    p.mark("transition");p.add(tmp,i,arity);p.lt(a,tmp,"left");p.jmp("bad")
    p.mark("left");p.lt(b,tmp,"right");p.jmp("bad")
    p.mark("right");p.read(a,a,2);p.read(b,b,2);p.rule(meta,meta,live,75)
    p.op(9,meta,meta,a,b,74);p.eq(meta,z,"bad");p.inc(meta,meta,-1)
    p.mask(a,meta,0xffffff);p.write(tmp,a,2);p.shr(live,meta,24);p.mask(live,live,255)
    p.eq(heap,z,"next");p.shr(a,meta,32);p.eq(a,z,"next")
    p.set(meta,0);p.set(b,8)
    p.mark("freed");p.eq(meta,alloc,"bad");p.eq(a,b,"publish");p.add(b,b,b);p.inc(meta,meta);p.jmp("freed")
    p.mark("publish");p.inc(tmp,base,424);p.op(22,a=tmp,b=meta,imm=0)
    p.mark("next");p.inc(i,i);p.inc(base,base,440);p.jmp("operation")
    p.mark("done");p.inc(live,live);p.halt(live)
    p.mark("bad");p.halt(z)
    return p


def borrowed_path_provenance(module=False):
    # Compile-time composition, not a runtime callback or nested VM.
    # Grant 0 complete block rows (w), 1 callee paths, 2 reusable slots,
    # 3 loan states, 4 topological order (w when deriving), 5 private control.
    # Initial n, functions, stride, origin, alloc, heap, result, total ops,
    # mode (0 supplied order for oracles; 1 derive from admitted edges).
    # Control cells 0..7 mirror initial; 8 step, 9 returned, 10 block,
    # 11 arity, 12 ops, 13 edges, 14 return slot, 15 live, 16 active slots,
    # 17 block byte base, 18 running operation count, 19.. visited.
    p=Plan()
    def save(reg,index):
        p.set(14,index);p.write(14,reg,5)
    def load(reg,index):
        p.set(14,index);p.read(reg,14,5)
    def stage(sub,name,regions,success):
        # Remap only region-bearing instructions and labels. HALT becomes
        # a branch with its result in r15; zero always rejects the path.
        marks={}
        for label,pc in sub.labels.items():marks.setdefault(pc,[]).append(label)
        for pc,(op,d,a,b,c,imm,note) in enumerate(sub.code):
            for label in marks.get(pc,[]):p.mark(name+label)
            if op==14:
                p.mov(15,a);p.jmp(success);continue
            if op in (16,18,21,24,25):
                raise ValueError(f"unsupported composed region operation: {name}/{op}")
            if op in (7,8,17,19,20,22,23):imm=regions.get(imm,imm)
            elif isinstance(imm,str):imm=name+imm
            p.op(op,d,a,b,c,imm,note)
        for label in marks.get(len(sub.code),[]):p.mark(name+label)
    def result(index,limit):
        p.set(13,0);p.eq(15,13,"bad");p.set(13,limit);p.lt(13,15,"bad")
        p.inc(15,15,-1);save(15,index)
    if module:
        # 0 arena, 1 paths, 2 slots, 3 degrees/states, 4 rows/order,
        # 5 queue/control, 6 call edges. No nested VM or pointer grants.
        # Cells 274..277: path byte base, descriptor, remaining, functions.
        # Cells 280..343 retain the module queue through CFG scratch reuse.
        for region,size in ((2,258),(3,2040),(4,255),(5,344),(6,10000)):
            p.count(12,region);p.set(13,size);p.ne(12,13,"bad")
        save(0,277);p.set(2,1)
        stage(borrowed_module_calls(True),"calls_sub_",{0:1,1:0,2:4,3:6},"calls_done")
        p.mark("calls_done");p.set(13,0);p.eq(15,13,"bad");p.inc(1,15,-1)
        load(0,277);p.set(2,1);p.set(3,0)
        p.mark("zero_degrees");p.write(3,13,3);p.inc(3,3);p.lt(3,0,"zero_degrees")
        stage(topology_plan(),"module_",{0:4,1:6,2:3,3:5},"ordered")
        p.mark("ordered");p.set(13,1);p.ne(15,13,"bad");load(0,277);p.set(1,0)
        p.mark("retain");p.read(2,1,5);p.inc(3,1,280);p.write(3,2,5)
        p.inc(1,1);p.lt(1,0,"retain");save(0,276)
        p.mark("function");load(0,276);p.set(13,0);p.eq(0,13,"accepted")
        p.inc(0,0,-1);save(0,276);p.inc(1,0,280);p.read(2,1,5)
        p.set(3,184);p.rule(10,2,3,111);save(10,275)
        for reg,off in ((0,128),(4,152),(5,160),(6,144),(7,180),(9,176)):
            p.inc(11,10,off);p.op(19,reg,11,imm=1)
        p.set(11,117944);p.rule(9,9,11,111);save(9,274)
        load(1,277);p.set(2,184);p.set(3,148);p.set(8,1)
        p.set(9,8);p.rule(9,0,9,111);p.set(10,0);p.set(11,0)
        p.mark("zero_states");p.write(10,11,3);p.inc(10,10);p.lt(10,9,"zero_states")
        p.inc(12,0,19)
    else:
        # Preflight all lengths and initialize private control.
        p.set(13,0);p.eq(0,13,"bad");p.set(13,255);p.lt(13,0,"bad")
        p.set(13,510);p.lt(13,7,"bad")
        p.set(13,117944);p.rule(12,0,13,111);p.count(13,0);p.ne(12,13,"bad")
        p.rule(12,1,2,111);p.count(13,1);p.ne(12,13,"bad")
        p.count(13,2);p.set(12,258);p.ne(12,13,"bad")
        p.set(13,8);p.rule(12,0,13,111);p.count(13,3);p.ne(12,13,"bad")
        p.count(13,4);p.ne(0,13,"bad")
        p.inc(12,0,19);p.count(13,5);p.ne(12,13,"bad")
    for i in range(8):save(i,i)
    p.set(15,0);save(15,8);save(15,9);save(15,18)
    # Visited flags are internal, clear independently of caller storage.
    p.set(10,19);p.mov(11,12)
    p.mark("clear_seen");p.eq(10,11,"schedule");p.write(10,15,5);p.inc(10,10);p.jmp("clear_seen")
    # Kahn directly over the admitted block rows. The private visited
    # cells double as indegrees until the complete order is established.
    # Require unique entry root 0, no out-of-bounds edge, and all vertices
    # processed; no cyclic or disconnected body reaches the loan phases.
    p.mark("schedule");p.eq(8,15,"block");p.set(13,1);p.ne(8,13,"bad")
    load(0,0);p.set(1,0);p.set(2,0);p.set(13,0);p.set(15,1)
    if module:load(2,274)
    p.mark("degree_block");p.eq(1,0,"roots");p.inc(5,2,117928);p.op(19,3,5,imm=0)
    p.set(9,2);p.lt(9,3,"bad");p.set(4,0);p.inc(5,2,117572)
    p.mark("degree_edge");p.eq(4,3,"degree_next");p.op(19,6,5,imm=0)
    p.lt(6,0,"degree_valid");p.jmp("bad")
    p.mark("degree_valid");p.inc(7,6,19);p.read(8,7,5);p.inc(8,8);p.write(7,8,5)
    p.inc(5,5,324);p.inc(4,4);p.jmp("degree_edge")
    p.mark("degree_next");p.inc(2,2,117944);p.inc(1,1);p.jmp("degree_block")
    p.mark("roots");p.set(7,19);p.read(8,7,5);p.ne(8,13,"bad")
    p.set(1,1);p.mark("root_check");p.eq(1,0,"queue");p.inc(7,1,19);p.read(8,7,5)
    p.eq(8,13,"bad");p.inc(1,1);p.jmp("root_check")
    p.mark("queue");p.write(13,13,4);p.set(10,0);p.set(11,1)
    p.mark("pop");p.eq(10,11,"schedule_done");p.read(12,10,4);p.inc(10,10)
    p.set(9,117944);p.rule(2,12,9,111)
    if module:load(5,274);p.add(2,2,5)
    p.inc(5,2,117928);p.op(19,3,5,imm=0)
    p.set(4,0);p.inc(5,2,117572)
    p.mark("visit");p.eq(4,3,"pop");p.op(19,6,5,imm=0);p.inc(7,6,19);p.read(8,7,5)
    p.eq(8,13,"bad");p.inc(8,8,-1);p.write(7,8,5);p.ne(8,13,"visit_next")
    p.lt(11,0,"enqueue");p.jmp("bad")
    p.mark("enqueue");p.write(11,6,4);p.inc(11,11)
    p.mark("visit_next");p.inc(5,5,324);p.inc(4,4);p.jmp("visit")
    p.mark("schedule_done");p.ne(11,0,"bad")
    # All indegrees are zero after a successful schedule; reuse them.
    p.mark("block");load(0,8);load(1,0);p.eq(0,1,"finished")
    p.read(2,0,4);p.lt(2,1,"index");p.jmp("bad")
    p.mark("index");p.inc(3,2,19);p.read(4,3,5);p.set(5,0);p.ne(4,5,"bad");p.set(4,1);p.write(3,4,5)
    save(2,10);p.set(3,117944);p.rule(3,2,3,111)
    if module:load(4,274);p.add(3,3,4)
    save(3,17)
    p.inc(4,3,117924);p.op(19,5,4,imm=0);p.set(6,2);p.lt(5,6,"bad");p.set(6,3);p.lt(6,5,"bad");save(5,11)
    p.inc(4,3,112976);p.op(19,6,4,imm=0);p.set(7,256);p.lt(7,6,"bad");save(6,12)
    p.add(7,5,6);p.set(4,258);p.lt(4,7,"bad");save(7,16)
    load(4,18);p.add(4,4,6);load(8,7);p.lt(8,4,"bad");save(4,18)
    p.inc(4,3,117928);p.op(19,6,4,imm=0);p.set(4,2);p.lt(4,6,"bad");save(6,13)
    p.set(7,512);p.set(4,0);p.ne(6,4,"ret");load(5,6);p.set(4,2);p.ne(5,4,"ret")
    p.inc(4,3,112980);p.op(19,7,4,imm=0)
    p.mark("ret");save(7,14)
    # Reset every logically active slot before the entry phase.
    load(6,16);p.set(7,0);p.set(8,0)
    p.mark("clear_slots");p.eq(7,6,"entry");p.write(7,8,2);p.inc(7,7);p.jmp("clear_slots")
    p.mark("entry");load(0,10);load(1,11);load(14,17)
    stage(loan_entry_plan(True),"entry_sub_",{0:3,1:0,2:2},"entry_done")
    p.mark("entry_done");result(15,256)
    load(0,12);load(1,11);load(2,15);load(3,1);load(4,2);load(5,3);load(6,4);load(7,5)
    load(9,17);p.inc(9,9,336)
    stage(borrowed_loan_repeat(True),"ops_sub_",{},"ops_done")
    p.mark("ops_done");result(15,256)
    load(0,13);load(1,15);load(2,9);load(3,14);load(4,10);load(5,0)
    stage(loan_edge_plan(True,True,module),"edge_sub_",{0:0,1:2,2:3,5:5},"edge_done")
    p.mark("edge_done");result(9,4);load(0,8);p.inc(0,0);save(0,8);p.jmp("block")
    p.mark("finished");load(0,18);load(1,7);p.ne(0,1,"bad");load(0,9);load(1,6)
    p.set(2,2);p.ne(1,2,"done");p.set(2,0);p.eq(0,2,"bad")
    if module:
        p.mark("done");load(1,275);p.inc(1,1,148);p.op(22,a=1,b=0,imm=1);p.jmp("function")
        p.mark("accepted");p.set(0,1);p.halt(0)
    else:
        p.mark("done");p.inc(0,0);p.halt(0)
    p.mark("bad");p.set(0,0);p.halt(0)
    return p


def borrowed_free_publish():
    # A freed mask has exactly one owned heap identity. Materialize the
    # checked allocation ordinal directly for the existing emitter.
    p=Plan()
    n,allocations,heap,i,base,mask,k,power,at,tmp,z,one,*_=range(16)
    p.set(z,0);p.set(one,1);p.set(i,0);p.set(base,0)
    p.set(tmp,5);p.lt(tmp,allocations,"bad");p.count(tmp,1);p.ne(tmp,n,"bad")
    p.set(tmp,440);p.rule(tmp,n,tmp,111);p.count(at,0);p.ne(tmp,at,"bad");p.eq(heap,z,"done")
    p.mark("row");p.eq(i,n,"done");p.read(mask,i,1);p.eq(mask,z,"next");p.set(k,0);p.set(power,8)
    p.mark("match");p.eq(k,allocations,"bad");p.eq(mask,power,"publish");p.add(power,power,power);p.inc(k,k);p.jmp("match")
    p.mark("publish");p.inc(at,base,424);p.op(22,a=at,b=k,imm=0)
    p.mark("next");p.inc(i,i);p.inc(base,base,440);p.jmp("row")
    p.mark("done");p.halt(one);p.mark("bad");p.halt(z)
    return p


def render_shard(name,sections):
    actions=[(a,plan) for a,plan in sorted(SELECTORS.items()) if shard(a)==name]
    if not actions:
        raise ValueError("empty selector shard "+name)
    lines=["ailig 0.3",f"module bootstrap.{name}","profile pure",
           "# Generated selector shard; stable actions in tools/bootstrap/selector_registry.py."]
    ordered=sorted(plan for _,plan in actions)
    lines.extend(sections[plan].rstrip() for plan in ordered if plan<"main")
    lines.append("export fn main(action:u64,color:u64,count:u64,visited:u64) -> u64")
    for i,(action,plan) in enumerate(actions):
        block="entry" if i==0 else f"query{action}"
        tail=f"query{actions[i+1][0]}(action,color,count,visited)" if i+1<len(actions) else "bad()"
        lines.extend([f"  block {block}(action:u64,color:u64,count:u64,visited:u64)",
                      f"    let code:u64 = {action}", "    let match:bool = u64.eq action code",
                      f"    branch match then run{action}(color) else {tail}",
                      f"  block run{action}(color:u64)",f"    let word:u64 = call {plan} color",
                      "    return word"])
    lines.extend(["  block bad()","    let zero:u64 = 0","    return zero","end"])
    lines.extend(sections[plan].rstrip() for plan in ordered if plan>"main")
    return "\n".join(lines)+"\n"


def render_dispatch():
    # Fixed symbol binding only: a read-only byte table names the shard.
    # No PC/word/semantic processing, no C callback, no dynamic address.
    symbols=[f"ailig_{name}_main" for name in SHARDS]
    routes={action:SHARDS.index(shard(action))+1 for action in SELECTORS}
    for component,ids in RULE_EXPORTS.items():
        symbols.append(f"ailig_{component}_rules")
        for action in ids:
            if action in routes or action<1024:
                raise ValueError(f"rule selector collision: {action}")
            routes[action]=len(symbols)
    high=max(routes)
    if min(routes)<0 or high>65535 or len(symbols)>255:
        raise ValueError("selector route outside bounded ABI")
    route=[routes.get(i,0) for i in range(high+1)]
    lines=["# Generated by tools/bootstrap/generate_index_plans.py; do not edit.",
           ".text",".globl ailig_graph_main",".type ailig_graph_main,@function",
           "ailig_graph_main:",f"    cmpq ${high}, %rdi","    ja ailig_graph_core",
           "    leaq .Lgraph_route(%rip), %rax","    movzbl (%rax,%rdi), %eax"]
    for i,symbol in enumerate(symbols,1):
        lines.extend([f"    cmpb ${i}, %al",f"    je {symbol}"])
    lines.extend(["    jmp ailig_graph_core",".size ailig_graph_main,.-ailig_graph_main",
                  ".section .rodata",".Lgraph_route:"])
    for i in range(0,len(route),16):
        lines.append("    .byte "+",".join(map(str,route[i:i+16])))
    lines.append(".text")
    return "\n".join(lines)+"\n"

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    sections={"jsonplan":generate_json()}
    for name,plan in (
        ("asmoperationplan",asm_operation_plan()),
        ("asmtermplan",asm_term_plan()),
        ("bodyplan",body_plan()),
        ("borrowedcallscan",borrowed_call_scan()),
        ("borrowedpathcalls",borrowed_path_calls()),
        ("borrowedcfgplan",borrowed_cfg_plan()),
        ("borrowededgeplan",borrowed_edge_plan()),
        ("borrowedframeplan",borrowed_frame_plan()),
        ("borrowedinterfaceplan",borrowed_interface_plan()),
        ("borrowedmodulecsr",borrowed_module_csr()),
        ("borrowedsourceschedule",borrowed_source_schedule()),
        ("borrowedtypeplan",borrowed_type_plan()),
        ("bytecheckplan",byte_check_plan()),
        ("cirarrayprojectionplan",cir_array_projection_plan()),
        ("cirblockplan",cir_block_plan()),
        ("memorypathencode",cir_block_plan(True)),
        ("sourceeffects",source_effect_executor()),
        ("interfacetypes",interface_types_plan()),
        ("canonicalorder",canonical_order_plan()),
        ("cirencodeplan",cir_encode_plan()),
        ("ciritemplan",cir_item_plan()),
        ("cirnumericmaterializeplan",cir_numeric_materialize_plan()),
        ("cirporthashplan",cir_port_hash_plan()),
        ("cirschemaprojectionplan",cir_schema_projection_plan()),
        ("cirmnemonicplan",cir_mnemonic_plan()),
        ("cirnameclassplan",cir_name_class_plan()),
        ("cirsignaturetypesplan",cir_signature_types_plan()),
        ("cirnamedportsplan",cir_named_ports_plan()),
        ("cirparameterscopeplan",cir_parameter_scope_plan()),
        ("cirparameterscopeowned",cir_parameter_scope_plan(True)),
        ("cirrecordscopeowned",cir_parameter_scope_plan(True,True)),
        ("ciridentityplan",cir_identity_plan()),
        ("cirbodybinding",cir_body_binding_plan()),
        ("cirsignaturemark",cir_signature_mark_plan()),
        ("shadigestplan",sha_digest_plan()),
        ("outputpublication",output_publication_plan()),
        ("documentbytesplan",document_bytes_plan()),
        ("cirlocalindexowned",cir_local_index_plan(True)),
        ("cirnamedportsowned",cir_named_ports_plan(True)),
        ("cirsignaturetypesowned",cir_signature_types_plan(True)),
        ("cirreferencelookupplan",cir_reference_lookup_plan()),
        ("cirargumentsplan",cir_arguments_plan()),
        ("cirentrysignatureplan",cir_entry_signature_plan()),
        ("cirobjectarrayplan",cir_object_array_plan()),
        ("cirblockframeplan",cir_block_frame_plan()),
        ("cirexportsplan",cir_exports_plan()),
        ("cirmixedreciperows",cir_mixed_recipe_rows()),
        ("cirrecipeowned",cir_recipe_owned()),
        ("cirobjectarrayowned",cir_object_array_plan(True)),
        ("cirscalareffectverified",cir_scalar_effect_verified()),
        ("cirrecipepreflight",cir_recipe_preflight()),
        ("cirlocalindexplan",cir_local_index_plan()),
        ("cireffectcontinuation",cir_effect_continuation()),
        ("cirpairedeffects",cir_effect_continuation(True)),
        ("cirscalaroperands",cir_arguments_plan(scalar=True)),
        ("cirscalarliteral",cir_scalar_literal_plan()),
        ("cirtargetsignature",cir_target_signature_plan()),
        ("cirentrytargetverified",cir_target_signature_plan(True)),
        ("cirentryarenaverified",cir_target_signature_plan(True,True)),
        ("cirboundarguments",cir_arguments_plan(bound=True)),
        ("recordcsrappend",records_csr_append_plan()),
        ("recordcsroffsets",records_csr_offsets_plan()),
        ("ciramd64localschedule",cir_amd64_local_schedule()),
        ("recordparameterappend",record_parameter_append_plan()),
        ("recordsignatureappend",record_signature_append_plan()),
        ("recorddeclarationappend",record_declaration_append_plan()),
        ("scopegrowinsert",scope_grow_insert_plan()),
        ("recordfullpublication",record_declaration_append_plan(True)),
        ("cirbodyschedule",cir_body_schedule_plan()),
        ("cirretainedbodyschedule",cir_body_schedule_plan(True)),
        ("tokenpipelinecontrol",token_pipeline_control_plan()),
        ("cirdocumentcontrol",cir_document_control_plan()),
        ("cirdocumentprojected",cir_document_control_plan(True)),
        ("freestandingcontrol",freestanding_control_plan()),
        ("memoryhashresolver",memory_hash_resolver()),
        ("memoryporttypes",memory_hash_resolver(True)),
        ("memorycirroute",memory_cir_route()),
        ("memoryoperationsdecode",memory_operations_decode()),
        ("memoryfunctionlookup",memory_function_lookup()),
        ("memoryfunctionresult",memory_function_lookup(True)),
        ("memorytypecatalogue",memory_type_catalogue()),
        ("memoryfunctionlayout",memory_function_layout()),
        ("memoryterminatordecode",memory_terminator_decode()),
        ("memorybodydecode",memory_hierarchy_decode()),
        ("memoryblockdecode",memory_hierarchy_decode(True)),
        ("memorysourceterminators",memory_source_terminator_decode()),
        ("memorysymbolresolution",memory_symbol_resolution()),
        ("memoryscalarmetadata",memory_scalar_metadata()),
        ("memoryreferenceslots",memory_reference_slots()),
        ("borrowededgerows",borrowed_edge_rows()),
        ("borrowedtermrows",asm_term_plan(True)),
        ("memoryencodeshapes",memory_encode_shapes()),
        ("memoryasmrows",memory_asm_plan(True)),
        ("memoryasmarguments",memory_asm_plan(True,True)),
        ("borrowedasmrows",asm_operation_plan(True)),
        ("borrowedsemanticmetadata",borrowed_semantic_metadata()),
        ("borrowedbinarymetadata",borrowed_semantic_metadata(True)),
        ("borrowedbinarytype",borrowed_type_plan(True)),
        ("borrowedbinaryasm",asm_operation_plan(True,True)),
        ("memorybinaryencode",memory_encode_shapes(True)),
        ("memorybinarymetadata",memory_scalar_metadata(True)),
        ("memorybinaryasm",memory_asm_plan(True,True,True)),
        ("borrowedallocationpublish",borrowed_allocation_publish()),
        ("borrowedloanmetadata",borrowed_loan_metadata()),
        ("borrowedloanrepeat",borrowed_loan_repeat()),
        ("borrowedpathprovenance",borrowed_path_provenance()),
        ("borrowedarenaappend",borrowed_arena_append()),
        ("borrowedarenapartition",borrowed_arena_partition()),
        ("borrowedmodulecalls",borrowed_module_calls()),
        ("borrowedmoduleprovenance",borrowed_path_provenance(True)),
        ("borrowedmodulesignatures",borrowed_module_signatures()),
        ("borrowedblocksemantics",borrowed_block_semantics()),
        ("borrowedmodulesemantics",borrowed_module_semantics()),
        ("borrowedfreepublish",borrowed_free_publish()),
        ("cirverifiedframe",cir_verified_frame_plan()),
        ("cirverifiedtargets",cir_verified_targets_plan()),
        ("descriptorfieldcopy",descriptor_field_copy()),
        ("emissionplan",emission_preflight()),
        ("eventfill",event_fill()),
        ("eventsize",event_size()),
        ("fieldplan",fields()),
        ("flowplan",flow_plan()),
        ("formatappendplan",format_append_plan()),
        ("formatbindplan",format_bind_plan()),
        ("formatjoinplan",format_join_plan()),
        ("formatownedappendplan",format_owned_append_plan()),
        ("formatscheduleplan",format_schedule_plan()),
        ("formattypedrequestsplan",format_typed_requests_plan()),
        ("identifierplan",identifier_plan()),
        ("insertplan",insertion()),
        ("scopeupsertplan",scope_upsert_plan()),
        ("recordscsrowned",records_csr_append_plan(True)),
        ("pendingcallappend",pending_call_append_plan()),
        ("jsontextplan",json_text_plan()),
        ("lookupplan",lookup()),
        ("loanedgeplan",loan_edge_plan()),
        ("loanedgedirect",loan_edge_plan(True)),
        ("loanentryplan",loan_entry_plan()),
        ("loanplan",loan_plan()),
        ("memoryasmplan",memory_asm_plan()),
        ("memorycheckplan",memory_check_plan()),
        ("memorybufferplan",memory_buffer_plan()),
        ("memoryentryplan",memory_entry_plan()),
        ("memorylookupplan",memory_lookup_plan()),
        ("memorysourceschedule",memory_source_schedule()),
        ("recordasmplan",record_asm_plan()),
        ("recordencodeplan",record_encode_plan()),
        ("recorddescriptorplan",record_descriptor_plan()),
        ("recordcirfieldsplan",record_cir_fields_plan()),
        ("recordcirvaluesplan",record_cir_values_plan()),
        ("recordlayoutplan",record_layout_plan()),
        ("recordsignatureplan",record_signature_plan()),
        ("recordvaluesplan",record_values_plan()),
        ("metaplan",metadata()),
        ("nameplan",name_order()),
        ("operationplan",operation_plan()),
        ("numbertextplan",number_text_plan()),
        ("outputeditplan",output_edit_plan()),
        ("paramplan",parameter_plan()),
        ("payloadplan",payload_plan()),
        ("rowplan",rows()),
        ("tokenlayoutowned",token_layout_owned()),
        ("tokenlayoutrelease",token_layout_release()),
        ("tokeneventowned",token_event_owned()),
        ("scheduleplan",schedule()),
        ("scopeplan",symbols()),
        ("signatureplan",signature_plan()),
        ("tokensignatureowned",signature_plan(True)),
        ("sourcedelimiterplan",source_delimiter_plan()),
        ("sourceedgeplan",source_edge_plan()),
        ("sourcefindplan",source_find_plan()),
        ("sourceheaderplan",source_header_plan()),
        ("sourceparametersplan",source_parameters_plan()),
        ("sourcerouteplan",source_route_plan()),
        ("sourceindexplan",source_index_plan()),
        ("sourcenumberplan",source_number_plan()),
        ("sourceoperationplan",source_operation_plan()),
        ("sourcescanplan",source_scan_plan()),
        ("textbankplan",text_bank_plan()),
        ("topologyplan",topology_plan()),
    ):
        if name in sections:
            raise SystemExit("duplicate generated selector "+name)
        start=f"# BEGIN GENERATED {name.upper()}\n"
        end=f"# END GENERATED {name.upper()}\n"
        sections[name]=render(plan.code,plan.labels,name,start,end)
    if set(sections)!=set(SELECTORS.values()) or len(sections)!=len(SELECTORS):
        raise SystemExit("selector body/registry mismatch")
    outputs={ROOT/"bootstrap"/f"{name}.ailig":render_shard(name,sections)
             for name in SHARDS}
    outputs[ROOT/"tools/bootstrap/graph_dispatch.S"]=render_dispatch()
    core=ROOT/"bootstrap/graph.ailig"
    if "# BEGIN GENERATED " in core.read_text() or "export fn core(" not in core.read_text():
        raise SystemExit("graph core must not contain generated selector bodies")
    for path,source in outputs.items():
        if len(source.encode("utf-8"))>1048576:
            raise SystemExit(f"{path.name} exceeds native 1 MiB source contract; partition selectors")
        if args.check:
            if not path.exists() or source!=path.read_text():
                raise SystemExit(f"{path.name} is stale")
        else:
            path.write_text(source)

if __name__=="__main__": main()
