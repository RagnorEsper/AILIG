"""Apply each source migration only to the previous accepted project."""
from pathlib import Path

DATA = Path(__file__).resolve().parents[2]/"docs/maintenance"


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"unexpected source context: {old}")
    return text.replace(old,new)


def advance(stage, root, previous):
    packages = previous.copy()
    if stage == 1:
        packages["bank.quota"] = replace(packages["bank.quota"],"u64.le quota sum","u64.lt quota sum")
    elif stage == 2:
        old = "key:u64,state:u64"
        new = "key:u64,mask:u64,state:u64"
        index = replace(previous["bank.index"],old,new,3)
        index = replace(index,"read(key,state)","read(key,mask,state)")
        index = replace(index,"let mask:u64 = 255","let full:u64 = 255\n    let bits:u64 = u64.and mask full")
        packages["bank.index"] = replace(index,"shifted mask","shifted bits")
        root = replace(root,"bank.index.main("+old,"bank.index.main("+new)
        root = replace(root,"call bank.index.main key state","call bank.index.main key full",2)
        root = replace(root,"    let current:", "    let full:u64 = 255\n    let current:")
        root = replace(root,"    let result:u64 = call bank.index", "    let full:u64 = 255\n    let result:u64 = call bank.index")
    elif stage == 3:
        quota = previous["bank.quota"]
        old = "candidate:u64,quota:u64,state:u64"
        new = old+",total:u64"
        start = quota.index("    let byte:")
        end = quota.index("    let excess:")
        packages["bank.sum"] = ("ailig 0.3\nmodule bank.sum\nprofile pure\n"
            "export fn main(candidate:u64) -> u64\n  block entry(candidate:u64)\n"
            + quota[start:end] + "    return sum\nend\n")
        packages["bank.quota"] = replace(quota[:start]+quota[end:],old,new,2).replace("quota sum","quota total")
        root = replace(root,"bank.quota.main("+old,"bank.quota.main("+new)
        root = replace(root,"import bench.store", "import bank.sum.main(candidate:u64) -> u64\nimport bench.store")
        root = replace(root,"    let final:u64 = call bank.quota.main candidate quota state",
                       "    let total:u64 = call bank.sum.main candidate\n"
                       "    let final:u64 = call bank.quota.main candidate quota state total")
    elif stage == 4:
        packages["bank.transfer"] = (DATA/"transfer.ailig").read_text()
        root = replace(root,"import bench.store",
            "import bank.transfer.main(amount:u64,cancel:u64,dst:u64,src:u64,state:u64) -> u64\nimport bench.store")
    else:
        raise ValueError("unspecified change")
    if stage > 1:
        calls = {2:"bank.index.main key mask state",3:"bank.sum.main state",
                 4:"bank.transfer.main batch cancel expected key state"}
        names = "batch,cancel,expected,key,mask,mode,quota,state"
        params = ",".join(n+":u64" for n in names.split(","))
        root = replace(root,"  block write("+params+")",f"""  block write({params})
    let code:u64 = {stage}
    let selected:bool = u64.eq mode code
    branch selected then action{stage}({names}) else fallback{stage}({names})
  block action{stage}({params})
    let answer:u64 = call {calls[stage]}
    return answer
  block fallback{stage}({params})""")
    return root, packages
