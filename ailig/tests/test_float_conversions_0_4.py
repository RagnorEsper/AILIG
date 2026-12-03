"""Expected edge cases and full Python/Rust transaction parity for conversions."""
import random
import struct
import unittest

from ailig import soft_float_0_4 as fp
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.tests import test_float_bounded_0_4 as bounded
from ailig.tests import test_float_structured_0_4 as structured_tests


class FloatConversionTests(unittest.TestCase):
    def pipeline(self, width, suffix, incoming, outgoing, value, expected, structured=False):
        source=f'''ailig 0.3
module conversion
profile pure
export fn main(a:{incoming}) -> {outgoing}
{('  block entry(a:'+incoming+')' + chr(10)) if structured else ''}  let result:{outgoing} = float.soft.f{width}.{suffix} a
  return result
end
'''
        if structured:
            interface,_,_=compile_g_structured_0_3(source)
            identity=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':incoming})
            result=structured_tests.FloatStructuredTests().both(source,'main',[{'type_sha256':identity,'value':value}])
        else:
            result=bounded.FloatBoundedTests().both(source,[value])
        self.assertEqual('succeeded',result['status'],result)
        self.assertEqual(expected,result['execution']['receipt']['result']['value'])

    def test_integer_conversion_all_widths_and_frontends(self):
        for width in (32,64):
            for sign in ('i','u'):
                for size in (8,16,32,64,128):
                    name=f'{sign}{size}'
                    value=-42 if sign=='i' else 42
                    bits=fp.from_integer(width,value)
                    for structured in (False,True):
                        self.pipeline(width,f'from-{name}',name,f'f{width}',value,{'bits':bits},structured)
                        self.pipeline(width,f'to-{name}-checked',f'f{width}',name,{'bits':bits},value,structured)

    def test_predicates_both_widths_and_frontends(self):
        values={32:['00000000','80000000','00000001','3f800000','7f800000','7fc00000'],64:['0000000000000000','8000000000000000','0000000000000001','3ff0000000000000','7ff0000000000000','7ff8000000000000']}
        for width,bits_list in values.items():
            for index,bits in enumerate(bits_list):
                kind=['zero','zero','subnormal','normal','infinite','nan'][index]
                for predicate in ['is-zero','is-subnormal','is-normal','is-infinite','is-nan','is-finite','is-sign-negative']:
                    expected=(index==1 if predicate=='is-sign-negative' else index<4 if predicate=='is-finite' else predicate==f'is-{kind}')
                    self.pipeline(width,predicate,f'f{width}','bool',{'bits':bits},expected,index%2==1)

    def test_rounding_boundaries_and_width_conversion(self):
        cases=[(16777217,'4b800000'),(16777219,'4b800002'),((1<<128)-1,'7f800000'),(-(1<<127),'ff000000')]
        for value,expected in cases:
            self.assertEqual(expected,fp.from_integer(32,value))
            self.pipeline(32,'from-i128' if value<0 else 'from-u128','i128' if value<0 else 'u128','f32',value,{'bits':expected})
        for bits,expected in [('3ff0000010000000','3f800000'),('3ff0000030000000','3f800002'),('8000000000000001','80000000'),('7fefffffffffffff','7f800000'),('7ff8000000000000','7fc00000')]:
            self.pipeline(64,'to-f32','f64','f32',{'bits':bits},{'bits':expected},True)
        self.pipeline(32,'to-f64','f32','f64',{'bits':'00000001'},{'bits':'36a0000000000000'})
        self.pipeline(64,'to-f64','f64','f64',{'bits':'8000000000000000'},{'bits':'8000000000000000'},True)

    def test_checked_conversion_rejects_nonfinite_and_overflow(self):
        source='''ailig 0.3
module invalid
profile pure
export fn main(a:f32) -> u8
  let result:u8 = float.soft.f32.to-u8-checked a
  return result
end
'''
        for bits in ['7fc00000','7f800000','ff800000','43800000','bf800000']:
            self.assertEqual('failed',bounded.FloatBoundedTests().both(source,[{'bits':bits}])['status'])
        self.pipeline(32,'to-u8-checked','f32','u8',{'bits':'bf400000'},0)

    def test_finite_conversion_matches_independent_host_oracle(self):
        rng=random.Random(404)
        for _ in range(1000):
            raw=rng.getrandbits(64)
            if (raw>>52)&2047==2047:continue
            bits=f'{raw:016x}'
            host=struct.unpack('>d',bytes.fromhex(bits))[0]
            try:expected=struct.pack('>f',host).hex()
            except OverflowError:expected='ff800000' if raw>>63 else '7f800000'
            self.assertEqual(expected,fp.convert_width(64,32,bits))

    def test_bounded_decimal_literals_in_both_frontends(self):
        cases=[(32,'0.1','3dcccccd'),(64,'0.1','3fb999999999999a'),(32,'-0','80000000'),(64,'-1e-5000','8000000000000000'),(32,'1e5000','7f800000'),(32,'1.000000059604644775390625','3f800000')]
        for width,text,expected in cases:
            self.assertEqual(expected,fp.from_decimal(width,text))
            source=f'''ailig 0.3
module decimal
profile pure
export fn main() -> f{width}
  let result:f{width} = f{width}dec"{text}"
  return result
end
'''
            for structured in (False,True):
                if structured:
                    converted=source.replace(f'export fn main() -> f{width}',f'export fn main() -> f{width}\n  block entry()')
                    result=structured_tests.FloatStructuredTests().both(converted,'main',[])
                else:result=bounded.FloatBoundedTests().both(source)
                self.assertEqual('succeeded',result['status'],result)
                self.assertEqual({'bits':expected},result['execution']['receipt']['result']['value'])
        for text in ['01','+1','1.','.5','NaN','Infinity','1e5001','1e01','1_000','1e','1'*129,'١']:
            with self.assertRaises(ValueError):fp.from_decimal(32,text)


if __name__=='__main__':unittest.main()
