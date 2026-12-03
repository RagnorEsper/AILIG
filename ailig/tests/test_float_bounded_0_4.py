import json,os,subprocess,tempfile,unittest
from pathlib import Path
from ailig.g_bounded_transaction_0_3 import run_g_bounded_transaction_0_3
from ailig.g_bounded_parser_0_3 import compile_g_bounded_0_3,format_g_bounded_0_3
from ailig.validator import canonical_bytes

ROOT=Path(__file__).parents[1]
BIN=ROOT/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')
SOURCE=(ROOT/'examples/soft_float_bounded.ailig').read_text(encoding='utf-8')

class FloatBoundedTests(unittest.TestCase):
    def test_expected_vectors_through_existing_language_pipeline(self):
        vectors=json.loads((ROOT/'conformance/soft_float_candidate_0_4.json').read_text())
        for v in vectors:
            with self.subTest(vector=v):
                kind=f"f{v['width']}"
                source=f'''ailig 0.3
module vector
profile pure
export fn main(a:{kind}, b:{kind}) -> {kind}
  let result:{kind} = float.soft.{kind}.{v['op']} a b
  return result
end
'''
                result=self.both(source,[{'bits':v['left']},{'bits':v['right']}])
                self.assertEqual('succeeded',result['status'],result)
                self.assertEqual({'bits':v['expected']},result['execution']['receipt']['result']['value'])

    def both(self,source,arguments=None,limit=1024):
        arguments=[] if arguments is None else arguments
        py=run_g_bounded_transaction_0_3(source,'demo','main',arguments,limit)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'source.ailig';path.write_bytes(source.encode())
            result=subprocess.run([str(BIN),'run-g-bounded-transaction-0.3',str(path),'demo','main',json.dumps(arguments),str(limit)],capture_output=True,check=True,timeout=15)
        rust=json.loads(result.stdout)
        if py['status']=='succeeded':self.assertEqual(canonical_bytes(py),canonical_bytes(rust))
        else:self.assertEqual('failed',rust['status'])
        return py

    def test_existing_frontends_and_cir_execute_same_receipt(self):
        for width,a,b,seven in [(32,'3fc00000','40000000','40e00000'),(64,'3ff8000000000000','4000000000000000','401c000000000000')]:
            source=SOURCE.replace('f32','f'+str(width)).replace('3fc00000',a).replace('40000000',b)
            result=self.both(source)
            self.assertEqual('succeeded',result['status'],result)
            self.assertEqual({'bits':seven},result['execution']['receipt']['result']['value'])
            formatted=format_g_bounded_0_3(source)
            self.assertEqual(compile_g_bounded_0_3(source),compile_g_bounded_0_3(formatted))

    def test_noncanonical_nan_type_confusion_and_bad_modes_rejected(self):
        for source in [SOURCE.replace('3fc00000','7fa00001'),SOURCE.replace('3fc00000','3FC00000'),SOURCE.replace('float.soft.f32.add','float.native.f32.add'),SOURCE.replace('float.soft.f32.add','float.soft.f64.add')]:
            self.assertEqual('failed',self.both(source)['status'])

    def test_memory_budget_applies_to_float_values(self):
        self.assertEqual('failed',self.both(SOURCE,limit=15)['status'])

    def test_typed_parameter_and_comparison(self):
        source='''ailig 0.3
module comparison
profile pure
export fn main(a:f32, b:f32) -> bool
  let result:bool = float.soft.f32.eq a b
  return result
end
'''
        result=self.both(source,[{'bits':'00000000'},{'bits':'80000000'}])
        self.assertEqual(True,result['execution']['receipt']['result']['value'])
