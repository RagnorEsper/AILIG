"""Bounded hosted composition. Only the caller supplies provider objects."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import re
import sqlite3
import time

from ailig import hosted_clock_0_4 as clock, hosted_file_0_4 as file
from ailig import hosted_create_0_4 as create
from ailig.hosted_create_provider_0_4 import OperatorCreateProvider
from ailig.canonical import canonical_bytes, canonical_hash, ValidationError
from ailig import flow_base_0_5 as base, hosted_resources_0_5 as resources

MODULES = {"process":resources, "network":resources, "clock": clock, "read": file, "create": create}
TYPES = {"process":resources.Process, "network":resources.Network, "clock": clock.ClockAuthority, "read": file.NativeFileAuthority,
         "create": OperatorCreateProvider}


def _name(value):
    if type(value) is not str or not re.fullmatch("[a-z][a-z0-9_]{0,47}", value):
        raise ValueError("invalid identifier")
    return value


def _uint(value, maximum=2**64-1):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("invalid unsigned value")
    return value


def validate(program):
    clock._exact(program, {"schema","profile","imports","functions"})
    modern = program["schema"] == "ailig.flow/0.5"
    if (not (modern or program["schema"] == "ailig.hosted-flow/0.4")
            or program["profile"] not in base.PROFILES
            or (program["profile"] != "hosted" and (not modern or program["imports"]))
            or len(canonical_bytes(program)) > 4194304):
        raise ValueError("invalid hosted flow")
    imports, functions = program["imports"], program["functions"]
    for table in (imports, functions):
        if type(table) is not dict or len(table) > 16 or (not modern and not table):
            raise ValueError("invalid flow table")
        for name in table:
            _name(name)
    for item in imports.values():
        clock._exact(item, {"kind","artifact","arguments"})
        kind, artifact, args = item["kind"], item["artifact"], item["arguments"]
        if modern and kind in resources.KINDS:
            resources.validate(item)
        elif kind == "create":
            if create.prepare(artifact,args)["status"] != "succeeded":
                raise ValueError("invalid create kernel")
        elif kind in ("clock","read"):
            MODULES[kind]._preflight(artifact,args)
            interface = artifact["kernel"]["interface"]
            entry = next(f for f in interface["functions"] if f["name"] == artifact["entrypoint"])
            types = {t["type_sha256"]:t["type"] for t in interface["types"]}
            if types[entry["type_sha256"]]["result"] != {"kind":"primitive","name":"u64"}:
                raise ValueError("flow needs u64 result")
        else:
            raise ValueError("unsupported effect")

    # Include both arms in the expansion bound, even for unreachable branches.
    def cost(block, depth):
        if depth > 12 or type(block) is not list or not 1 <= len(block) <= 64:
            raise ValueError("invalid block or recursive call")
        total = 0
        for instruction in block:
            if type(instruction) is not dict:
                raise ValueError("invalid instruction")
            op = instruction.get("op")
            total += 1
            if modern and op == "base":
                clock._exact(instruction, {"op","name","arg"})
                base.check(program["profile"],instruction["name"],instruction["arg"])
            elif op == "effect":
                clock._exact(instruction, {"op","import"})
                if _name(instruction["import"]) not in imports:
                    raise ValueError("unknown import")
            elif op == "call":
                clock._exact(instruction, {"op","function"})
                total += cost(functions.get(_name(instruction["function"])), depth+1)
            elif op == "repeat":
                clock._exact(instruction, {"op","count","body"})
                n = _uint(instruction["count"],64)
                if not n:
                    raise ValueError("empty repeat")
                total += n*cost(instruction["body"],depth+1)
            elif op == "if_eq":
                clock._exact(instruction, {"op","value","then","else"})
                _uint(instruction["value"])
                total += cost(instruction["then"],depth+1)+cost(instruction["else"],depth+1)
            else:
                raise ValueError("unknown flow instruction")
            if total > 128:
                raise ValueError("flow expansion limit")
        return total

    if "main" not in functions:
        raise ValueError("missing main")
    for block in functions.values():
        cost(block,0)


def _run(program, invoke):
    events, value, status = [], 0, "succeeded"
    remaining = 16*1024*1024
    state = base.State(program["profile"])
    failure = None

    def walk(block):
        nonlocal value, status, remaining, failure
        for ins in block:
            if status != "succeeded":
                return
            op = ins["op"]
            if op == "base":
                try:
                    value = state.apply(ins["name"],ins["arg"],value)
                except ValidationError as exc:
                    status = "base_error"
                    failure = dict(operation=ins["name"],code=exc.message)
            elif op == "call":
                walk(program["functions"][ins["function"]])
            elif op == "repeat":
                for _ in range(ins["count"]):
                    walk(ins["body"])
            elif op == "if_eq":
                walk(ins["then"] if value == ins["value"] else ins["else"])
            else:
                name = ins["import"]
                item = program["imports"][name]
                kind = item["kind"]
                r = invoke(name,item)
                remaining -= len(canonical_bytes(r))
                if remaining < 0:
                    raise ValueError("flow receipt limit")
                if kind in resources.KINDS:
                    resources.validate_receipt(item["artifact"],r)
                elif kind == "create":
                    create.validate_receipt(item["artifact"],r)
                else:
                    computed = MODULES[kind].replay(item["artifact"],item["arguments"],
                                                    r["observations"],r["terminal_failure"])
                    if canonical_bytes(computed) != canonical_bytes(r):
                        raise ValueError("invalid effect receipt")
                if canonical_bytes(r["arguments"]) != canonical_bytes(item["arguments"]):
                    raise ValueError("different effect arguments")
                events.append({"import":name,"receipt":r})
                if kind == "create":
                    if r["status"] != "created":
                        status = r["status"]
                elif kind in resources.KINDS:
                    if r["error"] is not None:
                        status = "failed"
                        failure = dict(operation=name,code=r["error"])
                    else:
                        value = r["value"]
                elif r["status"] != "succeeded":
                    status = "failed"
                else:
                    value = _uint(r["kernel_outcome"]["receipt"]["result"]["value"])

    walk(program["functions"]["main"])
    body = dict(schema="ailig.hosted-flow-receipt/0.4",program_sha256=canonical_hash(program),
                events=events,status=status,value=value)
    if program["schema"] == "ailig.flow/0.5":
        body.update(schema="ailig.flow-receipt/0.5",failure=failure)
    return dict(body,receipt_sha256=canonical_hash(body))


def replay(program, receipt):
    validate(program)
    events = iter(receipt["events"])

    def consume(name,item):
        event = next(events,None)
        if not event or event["import"] != name:
            raise ValueError("effect order mismatch")
        return event["receipt"]

    expected = _run(program,consume)
    if canonical_bytes(expected) != canonical_bytes(receipt):
        raise ValueError("flow receipt mismatch")
    return expected


class Journal:
    """Private host database. One row per charged import, including unknown outcomes."""
    def __init__(self,path,quota):
        self.path = Path(path).resolve()
        if not _uint(quota,1000000):
            raise ValueError("positive quota required")
        with closing(self.connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS policy(id INTEGER PRIMARY KEY, quota INTEGER)")
            db.execute("INSERT OR IGNORE INTO policy VALUES(1,?)",(quota,))
            if db.execute("SELECT quota FROM policy WHERE id=1").fetchone() != (quota,):
                raise ValueError("quota change requires operator migration")
            db.execute("CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, program TEXT)")
            db.execute("""CREATE TABLE IF NOT EXISTS charges(
                session TEXT, seq INTEGER, name TEXT, receipt BLOB,
                PRIMARY KEY(session,seq))""")

    def connect(self):
        return sqlite3.connect(self.path,timeout=2,isolation_level="IMMEDIATE")

    def recover(self,session):
        with closing(self.connect()) as db:
            return [dict(seq=i,name=n,receipt=json.loads(r) if r is not None else None)
                    for i,n,r in db.execute("SELECT seq,name,receipt FROM charges WHERE session=? ORDER BY seq",
                                             (_name(session),))]

    def execute(self,program,authorities,session,*,timeout_ms=5000,cancel=None):
        program = deepcopy(program)
        validate(program)
        _name(session)
        if not _uint(timeout_ms,60000):
            raise ValueError("positive timeout required")
        authorities = dict(authorities)
        for name,item in program["imports"].items():
            provider = authorities.get(name)
            kind = item["kind"]
            if type(provider) is not TYPES[kind]:
                raise PermissionError("missing host authority")
            if kind != "create" and provider._artifact != item["artifact"]["artifact_sha256"]:
                raise PermissionError("different provider artifact")
            if kind == "create":
                identity = provider._identity
                intent = create.intent_sha256(item["artifact"],item["arguments"],
                                              identity["session"],identity["nonce"])
                if intent != identity["intent_sha256"]:
                    raise PermissionError("different operator approval")
        deadline = time.monotonic_ns()+timeout_ms*1000000
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO sessions VALUES(?,?)",(session,canonical_hash(program)))

        def check():
            if cancel is not None and cancel.is_set():
                raise InterruptedError("cancelled")
            if time.monotonic_ns() >= deadline:
                raise TimeoutError("flow deadline")

        def invoke(name,item):
            check()
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                used = db.execute("SELECT count(*) FROM charges").fetchone()[0]
                if used >= db.execute("SELECT quota FROM policy WHERE id=1").fetchone()[0]:
                    raise PermissionError("persistent flow quota")
                check()
                db.execute("INSERT INTO charges VALUES(?,?,?,NULL)",(session,used,name))
            # Never repeat an uncertain operation. Reservation survives provider failure.
            check()
            provider = authorities[name]
            kind = item["kind"]
            if kind in resources.KINDS:
                r = provider.execute(item,deadline,cancel)
            elif kind == "create":
                r = provider.guest().execute()
            else:
                r = MODULES[kind].execute(item["artifact"],item["arguments"],provider)
            MODULES[kind].validate_receipt(item["artifact"],r)
            with closing(self.connect()) as db, db:
                db.execute("UPDATE charges SET receipt=? WHERE session=? AND seq=?",
                           (canonical_bytes(r),session,used))
            check()
            return r

        return _run(program,invoke)


def example(examples):
    def load(name,kind):
        def part(key):
            return json.loads((examples/f"hosted_{name}_{key}_0_4.json").read_bytes())
        return dict(kind=kind,artifact=part("artifact"),arguments=part("arguments"))
    read = {"op":"effect","import":"input"}
    tick = {"op":"effect","import":"timer"}
    branch = {"op":"if_eq","value":5,"then":[tick],"else":[read]}
    return {"schema":"ailig.hosted-flow/0.4","profile":"hosted",
            "imports":{"timer":load("clock","clock"),"input":load("file","read")},
            "functions":{"main":[{"op":"repeat","count":2,"body":[{"op":"call","function":"sample"}]}],
                         "sample":[read,branch]}}


def smoke(examples,binary):
    import secrets
    import tempfile
    from ailig import g_flow_0_5 as source
    from ailig import flow_verified_0_5 as verified
    text = (examples/"m7_hosted.flow").read_text()
    program = source.compile(text,example(examples)["imports"])
    imports = program["imports"]
    plain = source.compile((examples/"m7_base.flow").read_text())
    if source.run(plain)["value"] != 42:
        raise RuntimeError("base flow failed")
    timer = clock.ClockAuthority(imports["timer"]["artifact"]["artifact_sha256"],
        {"timer":["clock.monotonic-ns"]},epoch=secrets.token_hex(16))
    with tempfile.TemporaryDirectory() as directory, file.NativeFileAuthority(
            imports["input"]["artifact"],"workspace",examples/"hosted_file_root",binary) as reader:
        from ailig.hosted_flow_0_4 import Journal as PrivateJournal
        journal = PrivateJournal(Path(directory)/"charges.db",4)
        result = verified.execute(text,imports,{"timer":timer,"input":reader},journal=journal,
                                  session="sample",binary=binary,approved_sha256=canonical_hash(program))
        replay(program,result)
        if (result["status"] != "succeeded" or result["value"] != 10 or
                [e["import"] for e in result["events"]] != ["input","timer"]*2):
            raise RuntimeError("hosted flow failed")
        return {"status":"passed","charges":len(journal.recover("sample"))}


if __name__ == "__main__":
    prefix = Path(__file__).resolve().parents[1]
    print(json.dumps(smoke(prefix/"examples",prefix/"bin/ailig")))
