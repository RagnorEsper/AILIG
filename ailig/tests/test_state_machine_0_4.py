from copy import deepcopy
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from ailig import g_epoch_0_4 as frontend, structured_epoch_0_4 as epoch
from ailig.g_profile_0_4 import PROFILES
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_bytes

ROOT=Path(__file__).parents[1]
BIN=ROOT/"validator-rs/target/debug"/("ailig-validator.exe" if os.name=="nt" else "ailig-validator")
LIMITS=build_structured_linked_execution_limits_0_3(8,128,128,1024,8192)


class StateMachineTests(unittest.TestCase):
    def native(self,command,value,*args):
        self.assertTrue(BIN.is_file())
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"input.json";path.write_bytes(value.encode("utf-8") if isinstance(value,str) else canonical_bytes(value))
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def compile_both(self,filename,profile,values,capacity=16):
        source=(ROOT/"examples"/filename).read_text(encoding="utf-8").replace("profile pure","profile "+profile,1).replace("graph<16,",f"graph<{capacity},")
        module=frontend.lower(source)[3]
        step=next(b for b in module["bodies"] if b["function"]=="step")
        parameters=next(b for b in step["blocks"] if b["name"]==step["entry_block"])["parameters"]
        arguments=[{"type_sha256":p["type_sha256"],"value":v} for p,v in zip(parameters,values,strict=True)]
        program=frontend.compile(source,arguments,LIMITS)
        native=self.native("compile-g-epoch-0.4",source,json.dumps(arguments),json.dumps(LIMITS))
        self.assertEqual(0,native.returncode,native.stderr.decode())
        self.assertEqual(canonical_bytes(program),canonical_bytes(json.loads(native.stdout)))
        return source,program

    def native_epoch(self,program,current):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"checkpoint.json";path.write_bytes(canonical_bytes(current))
            return self.native("execute-loop-epoch-0.4",program,str(path),current["checkpoint_sha256"])

    def run_both(self,program,expect_failure=False):
        current=epoch.start(program);steps=0;peak=0
        for index in range(128): # test harness timeout, not a language lifetime limit
            previous=deepcopy(current)
            try:result=epoch.execute_epoch(program,current,current["checkpoint_sha256"])
            except ValidationError:
                if not expect_failure:raise
                self.assertEqual(previous,current)
                native=self.native_epoch(program,current)
                self.assertNotEqual(0,native.returncode)
                self.assertFalse(native.stdout,"failed epoch must not publish a checkpoint")
                return current,steps,peak
            native=self.native_epoch(program,current)
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(result),canonical_bytes(json.loads(native.stdout)))
            self.assertEqual(previous,current)
            current=result["checkpoint"];steps+=result["steps"]
            state=current["arguments"][-1]["value"]
            peak=max(peak,len(state.get("frames",{"nodes":[]})["nodes"]))
            self.assertLess(len(canonical_bytes(current)),8192)
            if result["status"]=="completed":
                self.assertFalse(expect_failure,"expected checked failure did not occur")
                return current,steps,peak
            self.assertEqual("yielded",result["status"])
        self.fail("state-machine fixture exceeded test harness iteration limit")

    @staticmethod
    def initial(n):
        return {"acc":1,"current":{"case":"none"},"descending":True,"frames":{"nodes":[]},"n":n,"stop":False}

    def test_explicit_recursive_activation_stack_in_four_profiles(self):
        for profile in PROFILES:
            for n in (0,1,5):
                _,program=self.compile_both("explicit_stack_factorial.ailig",profile,[self.initial(n)])
                current,steps,peak=self.run_both(program)
                state=current["arguments"][0]["value"]
                self.assertEqual(math.factorial(n),state["acc"])
                self.assertTrue(state["stop"])
                self.assertEqual({"case":"none"},state["current"])
                self.assertEqual(max(0,n-1),peak)
                self.assertEqual(2 if n<=1 else 2*(n-1)+1,steps)

    def test_explicit_stack_capacity_and_integer_overflow_preserve_checkpoint(self):
        for profile in ("pure","freestanding"):
            _,program=self.compile_both("explicit_stack_factorial.ailig",profile,[self.initial(18)])
            current,_,peak=self.run_both(program,True)
            self.assertEqual(16,peak)
            self.assertEqual(2,current["arguments"][0]["value"]["n"])
            _,program=self.compile_both("explicit_stack_factorial.ailig",profile,[self.initial(21)],32)
            current,_,_=self.run_both(program,True)
            self.assertEqual(math.factorial(20),current["arguments"][0]["value"]["acc"])

    def test_nested_source_loops_in_four_profiles(self):
        for profile in PROFILES:
            for rows,cols in ((3,4),(0,4),(3,0)):
                _,program=self.compile_both("nested_loop_machine.ailig",profile,[cols,rows,{"i":0,"j":0,"total":0}])
                current,steps,_=self.run_both(program)
                state=current["arguments"][2]["value"]
                self.assertEqual(sum(i+j for i in range(rows) for j in range(cols)),state["total"])
                self.assertEqual((rows,0),(state["i"],state["j"]))
                self.assertEqual(rows*(cols+1),steps)

    def test_control_flow_source_roundtrip_and_original_positions(self):
        for filename,values in (("explicit_stack_factorial.ailig",[self.initial(5)]),("nested_loop_machine.ailig",[4,3,{"i":0,"j":0,"total":0}])):
            source,program=self.compile_both(filename,"systems",values)
            original="# state machine\n"+source.replace("\n","\r\n")
            formatted=frontend.format(original)
            self.assertEqual(program,frontend.compile(formatted,program["arguments"],LIMITS))
            self.assertEqual(formatted,frontend.format(formatted))
            native=self.native("format-g-epoch-0.4",original)
            self.assertEqual(0,native.returncode,native.stderr.decode());self.assertEqual(formatted,native.stdout.decode())
            mapping=frontend.source_map(original,filename)
            for entry in mapping["body_map"]["entries"]:
                self.assertTrue(original.splitlines()[entry["line"]-1].strip())
            native=self.native("source-map-g-epoch-0.4",original,filename)
            self.assertEqual(0,native.returncode,native.stderr.decode())
            self.assertEqual(canonical_bytes(mapping),canonical_bytes(json.loads(native.stdout)))
