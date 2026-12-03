import os,subprocess,unittest
from pathlib import Path
from ailig.soft_float_program_0_4 import execute
from ailig.validator import ValidationError,canonical_bytes

BIN=Path(__file__).parents[1]/('validator-rs/target/debug/ailig-float.exe' if os.name=='nt' else 'validator-rs/target/debug/ailig-float')
def example():
    return {'schema':'ailig.soft-float-program/0.4','mode':'reproducible-soft','width':32,'arguments':{'a':{'bits':'3fc00000'},'b':{'bits':'40000000'}},'operations':[{'id':'sum','op':'float.soft.add','inputs':['a','b']},{'id':'product','op':'float.soft.mul','inputs':['sum','b']}],'result':'product'}

class ProgramTests(unittest.TestCase):
    def test_full_program_exact_receipt_parity(self):
        program=example();receipt=execute(program)
        self.assertEqual({'bits':'40e00000'},receipt['result'])
        self.assertEqual(16,receipt['peak_value_bytes'])
        result=subprocess.run([str(BIN)],input=canonical_bytes(program),capture_output=True,check=True,timeout=10)
        self.assertEqual(canonical_bytes(receipt),result.stdout)

    def test_rejects_invalid_programs_in_both_runtimes(self):
        variants=[]
        for key,value in [('mode','target-native'),('width',True),('width',10**30),('result','missing'),('operations',[])]:
            p=example();p[key]=value;variants.append(p)
        p=example();p['arguments']['a']['bits']='7fa00001';variants.append(p)
        p=example();p['operations'][0]['inputs'][0]='product';variants.append(p)
        p=example();p['operations'][0]['id']='a';variants.append(p)
        p=example();p['operations'][0]['op']='shell.run';variants.append(p)
        p=example();p['operations']=p['operations']*65;variants.append(p)
        for program in variants:
            with self.subTest(program=program):
                with self.assertRaises(ValidationError):execute(program)
                result=subprocess.run([str(BIN)],input=canonical_bytes(program),capture_output=True,timeout=10)
                self.assertNotEqual(0,result.returncode)

    def test_mode_and_source_changes_bind_identity(self):
        program=example();old=execute(program)
        program['arguments']['a']['bits']='3f800000'
        new=execute(program)
        self.assertNotEqual(old['program_sha256'],new['program_sha256'])
        self.assertNotEqual(old['receipt_sha256'],new['receipt_sha256'])
