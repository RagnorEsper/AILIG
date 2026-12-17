from copy import deepcopy
from pathlib import Path
import unittest

from ailig import hosted_flow_0_4 as flow, g_flow_0_5 as source, flow_base_0_5 as base

EXAMPLES = Path(__file__).resolve().parents[1]/"examples"


def program(body,profile="pure"):
    return source.compile(f"ailig flow 0.5\nprofile {profile}\nfn main\n{body}\nend\n")


class FlowSourceTests(unittest.TestCase):
    def test_profiles_and_receipts(self):
        for profile in base.PROFILES:
            p = program("const 4\npush\nadd 1\npush\nsum\nmul 5\nsub 3",profile)
            result = source.run(p)
            self.assertEqual(result["value"],42)
            self.assertEqual(flow.replay(p,result),result)
            with self.assertRaises(ValueError):
                flow.replay(p,dict(result,value=43))
            if profile != "pure":
                result = source.run(program("alloc 16\nfill 7\nbyte 15\nfree",profile))
                self.assertEqual(result["value"],7)
        with self.assertRaises(ValueError):
            program("alloc 8")

    def test_encoding_and_zero_initialization(self):
        for profile in ("hosted","systems","freestanding"):
            for order,expected in [("be",1),("le",8)]:
                p = program(f"alloc 9\nconst 72623859790382856\nstore_{order} 1\nbyte 1\nfree",profile)
                self.assertEqual(source.run(p)["value"],expected)
                p = program(f"alloc 8\nfill 255\nfree\nalloc 8\nload_{order} 0",profile)
                self.assertEqual(source.run(p)["value"],0)
        p = source.compile((EXAMPLES/"m7_base.flow").read_text())
        self.assertEqual(source.run(p)["value"],42)

    def test_collection(self):
        p = program("const 9\npush\nmin 3\npush\nget 0\nmax 10\npush\npop\nclear\nlength")
        self.assertEqual(source.run(p)["value"],0)
        state = base.State("pure")
        for i in range(256):
            state.apply("push",None,i)
        with self.assertRaises(ValueError):
            state.apply("push",None,0)

    def test_terminal_failure(self):
        for body,code in [("pop","empty"),("get 0","bounds"),("sub 1","overflow"),
                          ("alloc 7\nstore_be 0","bounds"),("alloc 1\nalloc 1","already_allocated"),
                          ("alloc 1\nfree\nbyte 0","unallocated"),("free","unallocated"),
                          (f"const {base.MASK}\npush\npush\nsum","overflow")]:
            p = program(body+"\nconst 99","systems")
            r = source.run(p)
            self.assertEqual(r["failure"]["code"],code)
            self.assertEqual(r["status"],"base_error")
            self.assertNotEqual(r["value"],99)
            flow.replay(p,r)

    def test_source_rejections(self):
        for body in ("const 01","const -1","push 1","get","const 18446744073709551616",
                     "alloc 0","alloc 4097","call main","if_eq 1\npop\nend",
                     "repeat 2\npop\nelse\npush\nend","effect timer",
                     "const 1\nend\nfn main\npop","const 0\nelse\nconst 1"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                program(body,"hosted")
        for text in ("", "ailig flow 0.5", "é", "a"*65537):
            with self.assertRaises(ValueError):
                source.compile(text)

    def test_effects_and_profile_forgery(self):
        text = (EXAMPLES/"m7_hosted.flow").read_text()
        bindings = flow.example(EXAMPLES)["imports"]
        valid = source.compile(text,bindings)
        with self.assertRaises(PermissionError):
            source.run(valid)
        for bad in (text.replace("timer clock","timer read"),text.replace("hosted","pure"),
                    text.replace("fn main","import timer clock\nfn main")):
            with self.assertRaises(ValueError):
                source.compile(bad,bindings)
        for profile in ("pure","systems","freestanding"):
            with self.assertRaises(ValueError):
                flow.validate(dict(valid,profile=profile))
        old = flow.example(EXAMPLES)
        flow.validate(old)
        bad = deepcopy(old)
        bad["functions"]["main"] = [dict(op="base",name="const",arg=3)]
        with self.assertRaises(ValueError):
            flow.validate(bad)
        p = program("const 1")
        p["functions"]["main"][0]["arg"] = True
        with self.assertRaises(ValueError):
            source.run(p)
