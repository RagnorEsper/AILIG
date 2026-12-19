import json
import unittest

from tools.context2b.measure import HERE, OUT, choose, count, patch
from tools.context2b.prompt import prompt
from tools.context2b.selection import section, ticket, restore


class Selection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = HERE/"expr.ailig"
        cls.base = patch.build_snapshot(path.read_text(),path.name)
        row = json.loads((HERE/"changes.json").read_bytes())["tasks"]["expr"][0]
        cls.key = row["node"]
        cls.answer = next(n["statement"] for n in cls.base["nodes"] if n["node_id"] == cls.key)
        edit = patch.build_patch(cls.base,{cls.key:row["mutation"]})
        cls.changed = patch.apply(cls.base,edit,[cls.key])["snapshot"]
        cls.binding = ticket(cls.changed,cls.key)

    def test_calls(self):
        def view(name):
            return section(self.base,next(n["node_id"] for n in self.base["nodes"]
                                          if n["function"] == name))
        self.assertEqual(view("main")["callees"],["number","operate"])
        self.assertNotIn("fn main",view("number")["source"])
        with self.assertRaises(ValueError):
            section(self.base,"unknown")

    def test_permissions(self):
        for binding, scope in [(self.binding,[]),(ticket(self.base,self.key),[self.key]),
                               (dict(self.binding,view="0"*64),[self.key])]:
            with self.assertRaises(ValueError):
                restore(self.changed,binding,self.answer,scope)
        _, result = restore(self.changed,self.binding,self.answer,[self.key])
        self.assertEqual(result["snapshot"],self.base)

    def test_prompt(self):
        self.assertEqual(choose(dict(source=5,slice=5)),"source")
        self.assertEqual(choose(dict(source=6,slice=5)),"slice")
        request = prompt("expr",0)
        self.assertEqual(json.loads(request)["binding"],self.binding)
        rows = json.loads(OUT.read_bytes())["rows"]
        row = next(r for r in rows if r["task"]=="expr" and r["index"]==0)
        self.assertEqual(count([request]),[row["selected"]])

    def test_merged_control_flow(self):
        from tools.context2b.selection import sections
        path = HERE/"vm.ailig"
        snapshot = patch.build_snapshot(path.read_text(), path.name)
        keys = [n["node_id"] for n in snapshot["nodes"] if n["block"] in ("xor", "sub")]
        self.assertEqual(len(keys), 2)
        view = sections(snapshot, keys)
        self.assertEqual(view, sections(snapshot, keys[::-1] + keys))
        self.assertEqual(view, section(snapshot, keys[0]))
        self.assertEqual(view["source"].count("fn step("), 1)
        self.assertIn("branch x then xor", view["source"])
        self.assertIn("else sub(", view["source"])
        self.assertNotIn("fn main(", view["source"])
        for invalid in ([], keys + ["unknown"]):
            with self.assertRaises(ValueError):
                sections(snapshot, invalid)

    def test_multiple_owners(self):
        from tools.context2b.selection import sections
        view = sections(self.base, [n["node_id"] for n in self.base["nodes"]])
        self.assertEqual(view["source"], self.base["source"])
