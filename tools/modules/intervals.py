"""Check property ranges in the linked CIR without executing millions of CLI calls."""
from tools.novel.evaluate import require


def intervals(body, start, stop):
    blocks = {block["name"]: block for block in body["blocks"]}
    pending = [(body["entry_block"], start, stop)]
    seen = set()
    while pending:
        name, low, high = pending.pop()
        require(low < high and name not in seen, "empty range or repeated block")
        seen.add(name)
        block = blocks[name]
        ops, term = block["operations"], block["terminator"]
        require(ops[0]["op"] == "const.u64", "unexpected decision constant")
        value = ops[0]["inputs"][0]["literal"]
        if term["kind"] == "return":
            require(len(ops) == 1 and term["value"]["source"] == ops[0]["id"]+":value",
                    "unexpected leaf")
            yield low, high, value
            continue
        require(term["kind"] == "branch" and len(ops) == 2 and ops[1]["op"] == "u64.lt"
                and term["condition"]["source"] == ops[1]["id"]+":value"
                and [arg["source"] for arg in ops[1]["inputs"]] == ["param:x", ops[0]["id"]+":value"],
                "unexpected decision")
        for key, lo, hi in (("false", value, high), ("true", low, value)):
            require([v["source"] for v in term[key+"_arguments"]] == ["param:x"], "changed input")
            pending.append((term[key+"_target"], lo, hi))
    require(seen == set(blocks), "unvisited blocks")


def verify(bodies, fields, labels):
    by_name = {body["function"]: body for body in bodies}
    count = 0
    for field, fn in enumerate(fields):
        for lo, hi, page in intervals(by_name[f"uc.index{field}.main"], 0, 0x110000):
            data = by_name[f"uc.data{field}p{page}.main"]
            for start, stop, code in intervals(data, lo, hi):
                expected = labels[field][code] if field < 2 else code
                for point in range(start, stop):
                    if fn(chr(point)) != expected:
                        raise ValueError(f"field {field} differs at U+{point:04X}")
                count += stop-start
    return count
