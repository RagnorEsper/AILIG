"""Local, operator-owned transactional workspace for typed graph patches."""
import json
import os
from contextlib import closing
from pathlib import Path
import re
import sqlite3

from .client import BackendError
from .execution import Budget, Executor

SCHEMA = "ailig.ai-graph/0.1"
_ID = re.compile(r"[0-9a-f]{64}\Z")


class ConflictError(RuntimeError):
    """The workspace head changed or the requested patch is stale."""


class Workspace:
    """Read and propose against a pre-existing operator-configured database."""
    def __init__(self, database, worker):
        self.database = Path(database).resolve()
        self._worker = Executor(worker, authorized=True)

    def _connect(self, write=False):
        return sqlite3.connect(self.database.as_uri() + ("?mode=rw" if write else "?mode=ro"),
                               uri=True, timeout=10, isolation_level=None)

    def _call(self, operation, source, **fields):
        data = json.dumps({"schema": SCHEMA, "operation": operation, "source": source, **fields},
                          ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(data) > 131072:
            return {"schema": SCHEMA, "status": "quota_exceeded", "diagnostic": "input limit exceeded"}
        return self._worker._run(data, Budget(wall_ms=10000, cpu_seconds=5, memory_bytes=512*1024**2), None, SCHEMA)

    @staticmethod
    def _head(db):
        row = db.execute("SELECT r.id, r.source, r.snapshot FROM revisions r JOIN settings s ON r.id=s.head WHERE s.id=1").fetchone()
        if row is None:
            raise BackendError("workspace head missing")
        scope = json.loads(db.execute("SELECT scope FROM settings WHERE id=1").fetchone()[0])
        return row, scope

    def inspect_source(self, source):
        """Inspect an operator-supplied source before creating a workspace."""
        return self._call("inspect", source)

    def inspect(self):
        with closing(self._connect()) as db:
            (head, source, digest), scope = self._head(db)
        result = self._call("inspect", source)
        if result["status"] == "success":
            if result["snapshot_sha256"] != digest:
                raise BackendError("workspace snapshot mismatch")
            result["head"] = head
            result["allowed_node_ids"] = scope
        return result

    def propose(self, base, replacements):
        with closing(self._connect()) as db:
            (head, source, _), scope = self._head(db)
        result = self._call("propose", source, base=base, replacements=replacements, allowed=scope)
        if result["status"] == "success":
            result["head"] = head
        return result

    def validate(self, patch):
        with closing(self._connect()) as db:
            (head, source, _), scope = self._head(db)
        result = self._call("validate", source, patch=patch, allowed=scope)
        if result["status"] == "success":
            result["head"] = head
        return result

    @classmethod
    def create(cls, database, worker, source, allowed_node_ids, *, authorized=False):
        if authorized is not True:
            raise PermissionError("operator authorization required")
        scope = list(allowed_node_ids)
        if not 1 <= len(scope) <= 64 or len(set(scope)) != len(scope) or not all(
                isinstance(node, str) and _ID.fullmatch(node) for node in scope):
            raise ValueError("scope must contain 1..64 unique node hashes")
        workspace = cls(database, worker)
        result = workspace._call("inspect", source)
        if result["status"] != "success":
            raise ValueError("source rejected by graph worker")
        if not set(scope) <= {n["node_id"] for n in result["nodes"]}:
            raise ValueError("scope contains unknown nodes")
        fd = os.open(workspace.database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        db = workspace._connect(write=True)
        try:
            db.executescript("""BEGIN IMMEDIATE;
                CREATE TABLE revisions (id INTEGER PRIMARY KEY, parent INTEGER, kind TEXT NOT NULL,
                    source TEXT NOT NULL, snapshot TEXT NOT NULL, patch TEXT, receipt TEXT);
                CREATE TABLE settings (id INTEGER PRIMARY KEY CHECK(id=1), head INTEGER NOT NULL, scope TEXT NOT NULL);
            """)
            db.execute("INSERT INTO revisions VALUES (1,NULL,'initial',?,?,NULL,NULL)", (source, result["snapshot_sha256"]))
            db.execute("INSERT INTO settings VALUES (1,1,?)", (json.dumps(sorted(scope)),))
            db.commit()
        finally:
            db.close()
        return workspace


class Operator:
    """Write authority for a local operator. Never expose this object through MCP."""
    def __init__(self, workspace, *, authorized=False):
        self.workspace = workspace
        self.authorized = authorized is True

    def _require_authority(self):
        if not self.authorized:
            raise PermissionError("operator authorization required")

    def commit(self, patch, *, expected_head):
        self._require_authority()
        db = self.workspace._connect(write=True)
        try:
            db.execute("BEGIN IMMEDIATE")
            (head, source, _), scope = self.workspace._head(db)
            if type(expected_head) is not int or head != expected_head:
                raise ConflictError("workspace head changed")
            result = self.workspace._call("validate", source, patch=patch, allowed=scope)
            if result["status"] == "conflict":
                raise ConflictError("patch base changed")
            if result["status"] != "success":
                raise ValueError("patch rejected")
            cursor = db.execute("INSERT INTO revisions(parent,kind,source,snapshot,patch,receipt) VALUES (?,'commit',?,?,?,?)",
                (head, result["source"], result["snapshot_sha256"], json.dumps(patch), json.dumps(result["receipt"])))
            new_head = cursor.lastrowid
            db.execute("UPDATE settings SET head=? WHERE id=1", (new_head,))
            db.commit()
            return {"head": new_head, "snapshot_sha256": result["snapshot_sha256"], "receipt": result["receipt"]}
        finally:
            db.close()

    def rollback(self, *, expected_head):
        self._require_authority()
        db = self.workspace._connect(write=True)
        try:
            db.execute("BEGIN IMMEDIATE")
            (head, current, digest), scope = self.workspace._head(db)
            if type(expected_head) is not int or head != expected_head:
                raise ConflictError("workspace head changed")
            row = db.execute("SELECT parent,kind,patch,receipt FROM revisions WHERE id=?", (head,)).fetchone()
            if row is None or row[1] != "commit":
                raise ValueError("head is not a reversible commit")
            parent, _, patch, receipt = row
            previous = db.execute("SELECT source,snapshot FROM revisions WHERE id=?", (parent,)).fetchone()
            if previous is None:
                raise BackendError("previous revision missing")
            check = self.workspace._call("validate", previous[0], patch=json.loads(patch), allowed=scope)
            if (check["status"] != "success" or check["source"] != current or
                    check["snapshot_sha256"] != digest or check["receipt"] != json.loads(receipt) or
                    check["receipt"]["before_snapshot_sha256"] != previous[1]):
                raise BackendError("rollback replay mismatch")
            cursor = db.execute("INSERT INTO revisions(parent,kind,source,snapshot,patch,receipt) VALUES (?,'rollback',?,?,NULL,?)",
                                (head, previous[0], previous[1], receipt))
            new_head = cursor.lastrowid
            db.execute("UPDATE settings SET head=? WHERE id=1", (new_head,))
            db.commit()
            return {"head": new_head, "snapshot_sha256": previous[1], "reverted_head": head}
        finally:
            db.close()
