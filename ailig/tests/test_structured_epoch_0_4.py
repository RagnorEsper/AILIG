from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from jsonschema import Draft202012Validator

from ailig import structured_epoch_0_4 as epoch
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.structured_conditional_loop_0_4 import build_structured_conditional_loop_plan_0_4
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_bytes,canonical_hash

BIN=Path(__file__).parents[1]/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')


def fixture(maximum=2):
    source="""ailig 0.3
module epoch.counter
profile pure
export fn predicate(limit:u64,state:u64) -> bool
  block entry(limit:u64,state:u64)
    let condition:bool = u64.lt state limit
    return condition
end
export fn step(limit:u64,state:u64) -> u64
  block entry(limit:u64,state:u64)
    let one:u64 = 1
    let next:u64 = u64.add.checked state one
    return next
end
"""
    interface,_,module=compile_g_structured_0_3(source)
    ty=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':'u64'})
    return build_structured_conditional_loop_plan_0_4(module,'predicate','step',
        [{'type_sha256':ty,'value':3},{'type_sha256':ty,'value':0}],1,maximum,
        build_structured_linked_execution_limits_0_3(4,32,32,64,128))


class StructuredEpochTests(unittest.TestCase):
    def test_cli_rejects_oversized_program_before_json_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'oversized.json'
            path.write_bytes(b' '*(1048576+1))
            result=subprocess.run([str(BIN),'start-loop-epochs-0.4',str(path)],capture_output=True,timeout=30)
            self.assertNotEqual(0,result.returncode)
            self.assertIn('epoch input limit exceeded',result.stderr.decode())

    def test_public_checkpoint_and_outcome_schemas(self):
        root=Path(__file__).parents[1]/'schemas'
        checkpoint=json.loads((root/'loop-checkpoint-0.4.schema.json').read_text(encoding='utf-8'))
        outcome=json.loads((root/'loop-epoch-outcome-0.4.schema.json').read_text(encoding='utf-8'))
        for schema in (checkpoint,outcome):Draft202012Validator.check_schema(schema)
        self.assertEqual({k:v for k,v in checkpoint.items() if not k.startswith('$')},outcome['$defs']['checkpoint'])
        program=fixture(2);current=epoch.start(program)
        Draft202012Validator(checkpoint).validate(current)
        for cancelled in (False,True):
            result=epoch.execute_epoch(program,current,current['checkpoint_sha256'],cancelled)
            Draft202012Validator(outcome).validate(result)
            result['approval']=True
            self.assertTrue(list(Draft202012Validator(outcome).iter_errors(result)))

    def native(self,program,current=None,anchor=None,cancel=False):
        self.assertTrue(BIN.is_file(),'Rust conformance binary required')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);p=root/'program.json';p.write_bytes(canonical_bytes(program))
            args=[str(BIN),'start-loop-epochs-0.4',str(p)]
            if current is not None:
                c=root/'checkpoint.json';c.write_bytes(canonical_bytes(current))
                args=[str(BIN),'cancel-loop-epoch-0.4' if cancel else 'execute-loop-epoch-0.4',str(p),str(c),anchor]
            return subprocess.run(args,capture_output=True,timeout=30)

    def both(self,program,current,cancel=False):
        original=deepcopy(current)
        py=epoch.execute_epoch(program,current,current['checkpoint_sha256'],cancel)
        rust=self.native(program,current,current['checkpoint_sha256'],cancel)
        self.assertEqual(0,rust.returncode,rust.stderr.decode())
        self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(rust.stdout)))
        self.assertEqual(original,current)
        return py

    def test_completion_across_epochs_and_terminal_rejection(self):
        program=fixture(2);current=epoch.start(program)
        self.assertEqual(current,json.loads(self.native(program).stdout))
        first=self.both(program,current)
        self.assertEqual(('yielded',2),(first['status'],first['steps']))
        second=self.both(program,first['checkpoint'])
        self.assertEqual(('completed',1),(second['status'],second['steps']))
        self.assertEqual(3,second['checkpoint']['arguments'][1]['value'])
        with self.assertRaisesRegex(ValidationError,'terminal'):
            epoch.execute_epoch(program,second['checkpoint'],second['checkpoint']['checkpoint_sha256'])
        self.assertNotEqual(0,self.native(program,second['checkpoint'],second['checkpoint']['checkpoint_sha256']).returncode)

    def test_nonterminating_program_keeps_bounded_checkpoint(self):
        source='''ailig 0.3
module epoch.toggle
profile pure
export fn predicate(state:bool) -> bool
  block entry(state:bool)
    let yes:bool = true
    return yes
end
export fn step(state:bool) -> bool
  block entry(state:bool)
    let next:bool = bool.not state
    return next
end
'''
        interface,_,module=compile_g_structured_0_3(source)
        ty=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':'bool'})
        program=build_structured_conditional_loop_plan_0_4(module,'predicate','step',[{'type_sha256':ty,'value':False}],0,3,build_structured_linked_execution_limits_0_3(4,32,32,64,128))
        current=epoch.start(program)
        for index in range(32):
            result=self.both(program,current)
            self.assertEqual('yielded',result['status'])
            self.assertEqual(current['checkpoint_sha256'],result['checkpoint']['parent_checkpoint_sha256'])
            current=result['checkpoint']
            self.assertEqual(index%2==0,current['arguments'][0]['value'])
            self.assertLess(len(canonical_bytes(current)),1024)
        cancelled=self.both(program,current,True)
        self.assertEqual(('cancelled',0),(cancelled['status'],cancelled['steps']))
        self.assertEqual(current['arguments'],cancelled['checkpoint']['arguments'])

    def test_stale_foreign_and_modified_state_rejected(self):
        program=fixture(2);current=epoch.start(program)
        for kind in ('anchor','state','foreign'):
            changed=deepcopy(current);anchor=current['checkpoint_sha256']
            if kind=='anchor':anchor='f'*64
            elif kind=='state':changed['arguments'][1]['value']=2
            else:changed['program_sha256']='e'*64
            with self.subTest(kind=kind),self.assertRaises(ValidationError):epoch.execute_epoch(program,changed,anchor)
            self.assertNotEqual(0,self.native(program,changed,anchor).returncode)

    def test_bad_state_and_epoch_overages_fail_before_execution(self):
        for name in ('fuel','arguments','limits','trace-product','operation-product'):
            program=fixture(2)
            if name=='fuel':program['max_iterations']=257
            elif name=='arguments':program['arguments'][1]['value']=True
            elif name=='limits':
                limits=program['limits'];limits['max_operations']=10001
                limits['limits_sha256']=canonical_hash({k:v for k,v in limits.items() if k!='limits_sha256'})
            else:
                limits=program['limits']
                if name=='trace-product':limits.update(max_trace_entries=10000,max_live_value_bytes=65536)
                else:program['max_iterations']=64;limits['max_operations']=10000
                limits['limits_sha256']=canonical_hash({k:v for k,v in limits.items() if k!='limits_sha256'})
            program['plan_sha256']=canonical_hash({k:v for k,v in program.items() if k!='plan_sha256'})
            with self.subTest(name=name),self.assertRaises(ValidationError):epoch.start(program)
            self.assertNotEqual(0,self.native(program).returncode)
