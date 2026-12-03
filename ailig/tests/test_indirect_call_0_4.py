import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from copy import deepcopy

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3,format_g_structured_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_execution_requirements_0_3 import build_structured_linked_execution_requirements_0_3
from ailig.validator import canonical_bytes

BIN=Path(__file__).parents[1]/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')
SOURCE='''ailig 0.3
module dispatch
profile pure
export fn choose(index:u32,value:u64) -> u64
  block entry(index:u32,value:u64)
    let answer:u64 = call.table double,identity index value
    return answer
end
fn double(value:u64) -> u64
  block entry(value:u64)
    let answer:u64 = u64.add.checked value value
    return answer
end
fn identity(value:u64) -> u64
  block entry(value:u64)
    return value
end
'''


class IndirectCallTests(unittest.TestCase):
    def native(self,command,source,*args):
        self.assertTrue(BIN.is_file(),'native conformance binary required')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'input.json';path.write_bytes(source.encode('utf-8') if isinstance(source,str) else canonical_bytes(source))
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def both(self,index,limits=None):
        interface,_,_=compile_g_structured_0_3(SOURCE)
        ids={t['type']['name']:t['type_sha256'] for t in interface['types'] if t['type'].get('kind')=='primitive'}
        arguments=[{'type_sha256':ids['u32'],'value':index},{'type_sha256':ids['u64'],'value':21}]
        limits=limits or build_structured_linked_execution_limits_0_3(8,100,100,128,1024)
        py=run_g_structured_transaction_0_3(SOURCE,'dispatch','choose',arguments,limits)
        p=self.native('run-g-structured-transaction-0.3',SOURCE,'dispatch','choose',json.dumps(arguments),json.dumps(limits))
        self.assertEqual(0,p.returncode,p.stderr.decode())
        rust=json.loads(p.stdout)
        if py['status']=='succeeded':self.assertEqual(canonical_bytes(py),canonical_bytes(rust))
        else:self.assertEqual('failed',rust['status'])
        return py

    def test_dynamic_targets_and_original_source_roundtrip(self):
        for index,expected in ((0,42),(1,21)):
            result=self.both(index)
            self.assertEqual('succeeded',result['status'],result)
            self.assertEqual(expected,result['execution']['receipt']['result']['value'])
        formatted=format_g_structured_0_3(SOURCE)
        self.assertEqual(compile_g_structured_0_3(SOURCE),compile_g_structured_0_3(formatted))
        self.assertEqual(formatted,self.native('format-g-structured-0.3',SOURCE).stdout.decode())

    def test_out_of_range_and_wrong_selector_type_fail(self):
        for index in (2,4294967295,-1,True):
            self.assertEqual('failed',self.both(index)['status'])
        source=SOURCE.replace('call.table double,identity index value','call.table double,identity value value')
        with self.assertRaises(BoundedSyntaxError):compile_g_structured_0_3(source)
        self.assertNotEqual(0,self.native('compile-g-structured-0.3',source).returncode)

    def test_all_targets_contribute_to_static_cost_and_runtime_limits(self):
        _,_,linked=compile_g_structured_0_3(SOURCE)
        py=build_structured_linked_execution_requirements_0_3(linked)
        p=self.native('derive-structured-linked-requirements-0.3',linked)
        self.assertEqual(0,p.returncode,p.stderr.decode())
        self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(p.stdout)))
        row=py['entrypoints'][0]
        self.assertEqual((2,2,4,28),(row['call_depth'],row['max_operations'],row['max_trace_entries'],row['peak_live_value_bytes']))
        for limits in (build_structured_linked_execution_limits_0_3(1,100,100,128,1024),build_structured_linked_execution_limits_0_3(8,1,100,128,1024)):
            self.assertEqual('failed',self.both(0,limits)['status'])

    def test_duplicates_order_unknown_and_signature_mismatch_rejected(self):
        for targets in ('double,double','identity,double','double,missing'):
            source=SOURCE.replace('double,identity',targets)
            with self.subTest(targets=targets),self.assertRaises(BoundedSyntaxError):compile_g_structured_0_3(source)
            self.assertNotEqual(0,self.native('compile-g-structured-0.3',source).returncode)
        source=SOURCE.replace('fn identity(value:u64) -> u64','fn identity(value:u32) -> u32').replace('block entry(value:u64)\n    return value','block entry(value:u32)\n    return value')
        with self.assertRaises(BoundedSyntaxError):compile_g_structured_0_3(source)
        self.assertNotEqual(0,self.native('compile-g-structured-0.3',source).returncode)

    def test_possible_indirect_cycle_is_rejected_even_if_other_target_selected(self):
        source=SOURCE.replace('    let answer:u64 = u64.add.checked value value','    let zero:u32 = 0\n    let answer:u64 = call choose zero value')
        with self.assertRaises(BoundedSyntaxError):compile_g_structured_0_3(source)
        result=self.native('compile-g-structured-0.3',source)
        self.assertNotEqual(0,result.returncode)
        self.assertIn('acyclic',result.stderr.decode())
