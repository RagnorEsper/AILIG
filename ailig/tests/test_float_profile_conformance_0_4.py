"""Complete registered soft-float opcode parity in the four CIR profiles."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig import float_bounded_0_4 as extension
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import canonical_bytes

ROOT=Path(__file__).resolve().parents[1]
BIN=ROOT/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')
PROFILES=('pure','hosted','systems','freestanding')


def embed(source, profile):
    original,bodies,_=compile_g_structured_0_3(source)
    types=[build_language_type_descriptor_0_3(profile,t['type']) for t in original['types']]
    identities={old['type_sha256']:new['type_sha256'] for old,new in zip(original['types'],types)}
    def ports(value):
        if isinstance(value,dict):
            return {key:(identities.get(item,item) if key=='type_sha256' else item if key=='literal' else ports(item)) for key,item in value.items()}
        if isinstance(value,list):return [ports(item) for item in value]
        return value
    interface=build_typed_module_interface_0_3(original['module'],profile,sorted(types,key=lambda t:t['type_sha256']),ports(original['functions']))
    converted={name:build_structured_function_body_0_3(interface,name,body['entry_block'],ports(body['blocks'])) for name,body in bodies.items()}
    return interface,build_structured_linked_module_0_3(interface,converted,['main'])


class FloatProfileConformanceTests(unittest.TestCase):
    def both(self, linked, arguments, limits=None):
        limits=limits or build_structured_linked_execution_limits_0_3(8,100,100,4096,4096)
        reference=execute_structured_linked_module_outcome_0_3(linked,'main',arguments,limits)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'module.json';path.write_bytes(canonical_bytes(linked))
            ap=Path(directory)/'args.json';ap.write_bytes(canonical_bytes(arguments))
            lp=Path(directory)/'limits.json';lp.write_bytes(canonical_bytes(limits))
            result=subprocess.run([str(BIN),'execute-structured-linked-outcome-0.3',str(path),'main',str(ap),str(lp)],capture_output=True,timeout=30)
            self.assertEqual(0,result.returncode,result.stderr.decode(errors='replace'))
            self.assertEqual(canonical_bytes(reference),canonical_bytes(json.loads(result.stdout)))
        return reference

    def test_every_registered_operation_in_every_profile(self):
        covered=set()
        for opcode in sorted(extension.OPERATIONS):
            incoming,outgoing=extension.types(opcode)
            incoming,outgoing=incoming['name'],outgoing['name']
            operands='a' if extension.unary(opcode.split('.')[-1]) else 'a a'
            source=f'ailig 0.3\nmodule float.coverage\nprofile pure\nexport fn main(a:{incoming}) -> {outgoing}\n  block entry(a:{incoming})\n    let result:{outgoing} = {opcode} {operands}\n    return result\nend\n'
            value=1 if incoming[0] in 'iu' else {'bits':'3f800000' if incoming=='f32' else '3ff0000000000000'}
            inputs={'value':value} if extension.unary(opcode.split('.')[-1]) else {'left':value,'right':value}
            expected=extension.execute(opcode,inputs)
            for profile in PROFILES:
                with self.subTest(opcode=opcode,profile=profile):
                    interface,linked=embed(source,profile)
                    identity=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':incoming})
                    result=self.both(linked,[{'type_sha256':identity,'value':value}])
                    self.assertEqual('succeeded',result['status'])
                    self.assertEqual(expected,result['receipt']['result']['value'])
                    covered.add((profile,opcode))
        self.assertEqual({(p,o) for p in PROFILES for o in extension.OPERATIONS},covered)

    def test_constants_and_decimal_projection_all_profiles(self):
        for width,negative_zero,nan,tenth in ((32,'80000000','7fc00000','3dcccccd'),(64,'8000000000000000','7ff8000000000000','3fb999999999999a')):
            for spelling,expected in ((f'f{width}bits"{negative_zero}"',negative_zero),(f'f{width}bits"{nan}"',nan),(f'f{width}dec"0.1"',tenth)):
                source=f'ailig 0.3\nmodule float.constant\nprofile pure\nexport fn main() -> f{width}\n  block entry()\n    let result:f{width} = {spelling}\n    return result\nend\n'
                for profile in PROFILES:
                    with self.subTest(width=width,profile=profile,spelling=spelling):
                        _,linked=embed(source,profile)
                        outcome=self.both(linked,[])
                        self.assertEqual('succeeded',outcome['status'])
                        self.assertEqual({'bits':expected},outcome['receipt']['result']['value'])

    def test_strict_nan_and_resource_rejection_all_profiles(self):
        for width in (32,64):
            source=f'ailig 0.3\nmodule float.negative\nprofile pure\nexport fn main(a:f{width}) -> f{width}\n  block entry(a:f{width})\n    let result:f{width} = float.soft.f{width}.neg a\n    return result\nend\n'
            for profile in PROFILES:
                interface,linked=embed(source,profile)
                identity=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':f'f{width}'})
                for bits in ('7fa00001','ffc00000') if width==32 else ('7ff0000000000001','fff8000000000000'):
                    with self.subTest(width=width,profile=profile,bits=bits):
                        self.assertEqual('failed',self.both(linked,[{'type_sha256':identity,'value':{'bits':bits}}])['status'])
                limits=build_structured_linked_execution_limits_0_3(8,100,100,4096,1)
                self.assertEqual('failed',self.both(linked,[{'type_sha256':identity,'value':{'bits':'0'*(width//4)}}],limits)['status'])


if __name__=='__main__':unittest.main()
