import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3,format_g_structured_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import canonical_bytes

ROOT=Path(__file__).parents[1]
BIN=ROOT/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')
SOURCE=(ROOT/'examples/soft_float_structured.ailig').read_text()

class FloatStructuredTests(unittest.TestCase):
    def both(self,source,entry,args,limits=None):
        limits=limits or build_structured_linked_execution_limits_0_3(8,100,100,128,512)
        py=run_g_structured_transaction_0_3(source,'demo',entry,args,limits)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'source.ailig';path.write_bytes(source.encode())
            result=subprocess.run([str(BIN),'run-g-structured-transaction-0.3',str(path),'demo',entry,json.dumps(args),json.dumps(limits)],capture_output=True,check=True,timeout=15)
        rust=json.loads(result.stdout)
        if py['status']=='succeeded':self.assertEqual(canonical_bytes(py),canonical_bytes(rust))
        else:self.assertEqual('failed',rust['status'])
        return py

    def test_branch_calls_and_join_both_widths(self):
        for name,one,two in [('f32','3f800000','40000000'),('f64','3ff0000000000000','4000000000000000')]:
            source=SOURCE.replace('f32',name);interface,_,_=compile_g_structured_0_3(source)
            types={v['type'].get('name'):v['type_sha256'] for v in interface['types']}
            for flag in (False,True):
                args=[{'type_sha256':types['bool'],'value':flag},{'type_sha256':types[name],'value':{'bits':one}}]
                result=self.both(source,'choose',args)
                self.assertEqual('succeeded',result['status'],result)
                self.assertEqual({'bits':two if flag else one},result['execution']['receipt']['result']['value'])
            self.assertEqual(compile_g_structured_0_3(source),compile_g_structured_0_3(format_g_structured_0_3(source)))

    def test_noncanonical_arguments_and_limits_fail(self):
        interface,_,_=compile_g_structured_0_3(SOURCE)
        types={v['type'].get('name'):v['type_sha256'] for v in interface['types']}
        args=[{'type_sha256':types['bool'],'value':True},{'type_sha256':types['f32'],'value':{'bits':'7fa00001'}}]
        self.assertEqual('failed',self.both(SOURCE,'choose',args)['status'])
        args[1]['value']={'bits':'3f800000'}
        limits=build_structured_linked_execution_limits_0_3(8,100,100,128,1)
        self.assertEqual('failed',self.both(SOURCE,'choose',args,limits)['status'])

    def test_recursive_compound_values_preserve_float_bits(self):
        source='''ailig 0.3
module compound
profile pure
export fn package(value:f64) -> result<tuple<f64,bool>,string<16>>
  block entry(value:f64)
    let enabled:bool = true
    let pair:tuple<f64,bool> = tuple.make value enabled
    let wrapped:result<tuple<f64,bool>,string<16>> = result.ok pair
    return wrapped
end
'''
        interface,_,linked=compile_g_structured_0_3(source)
        identity=next(v['type_sha256'] for v in interface['types'] if v['type']=={'kind':'primitive','name':'f64'})
        result=self.both(source,'package',[{'type_sha256':identity,'value':{'bits':'8000000000000000'}}])
        self.assertEqual('succeeded',result['status'],result)
        from ailig.structured_linked_execution_requirements_0_3 import build_structured_linked_execution_requirements_0_3
        requirements=build_structured_linked_execution_requirements_0_3(linked)
        self.assertEqual(8,requirements['entrypoints'][0]['argument_bytes'])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'linked.json';path.write_bytes(canonical_bytes(linked))
            rust=subprocess.run([str(BIN),'derive-structured-linked-requirements-0.3',str(path)],capture_output=True,check=True,timeout=15)
        self.assertEqual(canonical_bytes(requirements),canonical_bytes(json.loads(rust.stdout)))

    def test_structured_literals_execute_through_existing_frontend(self):
        source=(ROOT/'examples/soft_float_bounded.ailig').read_text().replace('export fn main() -> f32','export fn main() -> f32\n  block entry()')
        result=self.both(source,'main',[])
        self.assertEqual('succeeded',result['status'],result)
        self.assertEqual({'bits':'40e00000'},result['execution']['receipt']['result']['value'])
