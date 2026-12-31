"""Exercise dynamic graph boundaries and high-index provenance end to end."""
from pathlib import Path
import argparse
import copy
import subprocess
import tempfile
from ailig import g_memory_0_4
from ailig.canonical import canonical_bytes, canonical_hash
from tools.bootstrap.audit_composition import ROOT, assembly, run


def verify(reader, text, accepted=True):
    raw = canonical_bytes(g_memory_0_4.compile(text))
    reference_asm = assembly(raw) if accepted else None
    expected = (b"ok\n", raw, b"ok\n", reference_asm, reference_asm) if accepted else (None,)*5
    result = None
    for (mode, data), want in zip((("--validate", text.encode()), ("--cir", text.encode()),
                                  ("--check-cir",raw), ("--asm",text.encode()), ("--asm-cir",raw)), expected):
        r = run(reader,mode,data)
        if r.returncode != (0 if accepted else 1):
            raise AssertionError((mode,r.stderr))
        if accepted:
            if r.stdout != want:
                raise AssertionError(mode)
            if mode=="--asm": result=r.stdout
    return raw,result


def execute(asm, prototype, body):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/"generated.s").write_bytes(asm)
        (p/"test.c").write_text("#include <stdint.h>\n"+prototype+"\nint main(void){"+body+"}\n")
        subprocess.run(["cc",str(p/"test.c"),str(p/"generated.s"),"-o",str(p/"run")],check=True,timeout=30)
        subprocess.run([str(p/"run")],check=True,timeout=30)


def check(reader):
    root=ROOT/"tools/bootstrap/fixtures/gaps"
    text=(root/"borrowed_cfg.ailig").read_text()
    jump=text[text.index("jump "):text.index("block work")]
    header='block {name} = [{"name":"cell","type":"ref"},{"name":"delta","type":"u64"}]\n'
    # 255 blocks with two slots each exactly fill the scalar ABI budget.
    text=text[:text.index("let old:")]+ 'return {"value":{"source":"param:delta","type":"u64"}}\nendblock\nend\n'
    for count in (255,256):
        names=[f"path{i:03d}" for i in range(count-2)]+["work"]
        seq=jump.replace('"target":"work"',f'"target":"{names[0]}"')
        for name,target in zip(names,names[1:]):
            seq+=header.replace("{name}",name)+jump.replace('"target":"work"',f'"target":"{target}"')
        _,asm=verify(reader,text.replace(jump,seq),count==255)
        if asm:
            execute(asm,"extern uint64_t ailig_entry(uint64_t*,uint64_t);",
                    "uint64_t a=9;return ailig_entry(&a,4)!=4 || a!=9;")
    print("PASS: 255-block exact frame executed; 256 rejected in all five modes")

    # Join at a high lexical index after a long branch. Origins must remain
    # distinct on each path even though each port has two possible roots.
    text=(root/"borrowed_join.ailig").read_text()
    prefix=text[:text.index("block merge")]
    merge=text[text.index("block merge"):text.index("block patha")].replace("block merge","block zzmerge",1)
    a=text[text.index("block patha"):text.index("block pathb")].replace('"target":"merge"','"target":"r000"')
    b=text[text.index("block pathb"):].rsplit("end\n",1)[0].replace('"target":"merge"','"target":"zzmerge"')
    header='block {name} = [{"name":"left","type":"ref"},{"name":"right","type":"ref"}]\n'
    jump='jump {"arguments":[{"source":"param:left","type":"ref"},{"source":"param:right","type":"ref"}],"target":"TARGET"}\nendblock\n'
    names=[f"r{i:03d}" for i in range(70)]+["zzmerge"]
    chain="".join(header.replace("{name}",name)+jump.replace("TARGET",target) for name,target in zip(names,names[1:]))
    source=prefix+a+b+chain+merge+"end\n"
    raw,asm=verify(reader,source)
    execute(asm,"extern uint64_t ailig_entry(uint64_t*,uint64_t*);",
            "uint64_t a=9,b=4;if(ailig_entry(&a,&b)!=4||a!=4||b!=4)return 1;"
            "a=4;b=9;return ailig_entry(&a,&b)!=4||a!=4||b!=4;")
    valid=g_memory_0_4.compile(source)
    for kind in ("late_cycle","late_alias"):
        invalid=copy.deepcopy(valid)
        body=invalid["bodies"][0]
        block=next(x for x in body["blocks"] if x["name"]=="r069")
        term=block["terminator"]
        if kind=="late_cycle":term["target"]="r069"
        else: term["arguments"][1]=copy.deepcopy(term["arguments"][0])
        body["body_sha256"]=canonical_hash({k:v for k,v in body.items() if k!="body_sha256"})
        invalid["memory_module_sha256"]=canonical_hash({k:v for k,v in invalid.items() if k!="memory_module_sha256"})
        for mode in ("--check-cir","--asm-cir"):
            if run(reader,mode,canonical_bytes(invalid)).returncode!=1:
                raise AssertionError(kind)
    print("PASS: 74-block high-index join executes both paths; re-signed late cycle and alias rejected")

    text=(root/"borrowed_chain.ailig").read_text()
    prologue=text[:text.index("fn helper = ")]
    helper=text[text.index("fn helper = "):text.index("fn main = ")]
    template=text[text.index("fn write = "):]
    pieces=[prologue+helper.replace("fn helper = ","fn f000 = ",1)]
    for i in range(1,63):
        pieces.append(template.replace("fn write = ",f"fn f{i:03d} = ",1)
                      .replace('"callee":"helper"',f'"callee":"f{i-1:03d}"'))
    pieces.append(template.replace("fn write = ","fn main = ",1)
                  .replace('"export":false','"export":true',1)
                  .replace('"callee":"helper"','"callee":"f062"'))
    _,asm=verify(reader,"".join(pieces))
    execute(asm,"extern uint64_t ailig_entry(uint64_t*,uint64_t);",
            "uint64_t a=9;return ailig_entry(&a,4)!=13 || a!=13;")
    print("PASS: 64 genuinely dependent functions assembled and executed")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader",type=Path)
    check(parser.parse_args().reader.resolve())
