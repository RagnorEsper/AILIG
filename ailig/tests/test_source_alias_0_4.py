import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig.g_bounded_parser_0_3 import BoundedSyntaxError, compile_g_bounded_0_3, format_g_bounded_0_3
from ailig.g_bounded_transaction_0_3 import run_g_bounded_transaction_0_3
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3, format_g_structured_0_3
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.source_alias_0_4 import AliasError, expand
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.validator import canonical_bytes

BIN=Path(__file__).parents[1]/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')
BASE='ailig 0.3\nmodule aliases\nprofile pure\n{aliases}export fn main(value:size) -> size\n{block}    let answer:size = u64.add.checked value value\n    return answer\nend\n'


class SourceAliasTests(unittest.TestCase):
    def test_structured_identity_function_has_seven_required_lines(self):
        source='ailig 0.3\nmodule identity\nprofile pure\nexport fn main(value:u64) -> u64\n  block entry(value:u64)\n    return value\nend\n'
        interface,_,linked=compile_g_structured_0_3(source)
        for text in (source,source.replace('export fn','alias size = u64\nexport fn').replace('value:u64','value:size').replace('-> u64','-> size')):
            self.assertEqual(linked,compile_g_structured_0_3(text)[2])
            p=self.native('compile-g-structured-0.3',text)
            self.assertEqual(0,p.returncode,p.stderr.decode())
            self.assertEqual(interface,json.loads(p.stdout)['interface'])

    def native(self,command,source,*args):
        self.assertTrue(BIN.is_file(),'native conformance binary required')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'source.ailig';path.write_text(source,encoding='utf-8',newline='\n')
            return subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)

    def test_bounded_alias_transaction_maps_original_source_and_formats(self):
        source=BASE.format(aliases='alias word = u64\nalias size = word\n',block='')
        py=run_g_bounded_transaction_0_3(source,'aliases','main',[21],1024)
        p=self.native('run-g-bounded-transaction-0.3',source,'aliases','main','[21]','1024')
        self.assertEqual(0,p.returncode,p.stderr.decode())
        self.assertEqual('succeeded',py['status'],py)
        self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(p.stdout)))
        formatted=format_g_bounded_0_3(source)
        self.assertEqual(formatted,format_g_bounded_0_3(formatted))
        self.assertEqual(compile_g_bounded_0_3(source),compile_g_bounded_0_3(formatted))
        p=self.native('format-g-bounded-0.3',source)
        self.assertEqual(formatted,p.stdout.decode())
        self.assertEqual(7,py['compilation']['source_map']['entries'][0]['line'])

    def test_structured_aliases_and_field_names_are_independent(self):
        source='''ailig 0.3
module aliases.record
profile pure
alias pair = record<size:size,value:size>
alias size = u64
export fn main(value:size) -> size
  block entry(value:size)
    let item:pair = record.make value value
    let answer:size = record.get size item
    return answer
end
'''
        interface,_,_=compile_g_structured_0_3(source)
        tid=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':'u64'})
        args=[{'type_sha256':tid,'value':42}];limits=build_structured_linked_execution_limits_0_3(8,100,100,128,1024)
        py=run_g_structured_transaction_0_3(source,'aliases','main',args,limits)
        p=self.native('run-g-structured-transaction-0.3',source,'aliases','main',json.dumps(args),json.dumps(limits))
        self.assertEqual('succeeded',py['status'],py)
        self.assertEqual(0,p.returncode,p.stderr.decode())
        self.assertEqual(canonical_bytes(py),canonical_bytes(json.loads(p.stdout)))
        formatted=format_g_structured_0_3(source)
        self.assertEqual(formatted,format_g_structured_0_3(formatted))
        self.assertEqual(compile_g_structured_0_3(source),compile_g_structured_0_3(formatted))
        self.assertEqual(formatted,self.native('format-g-structured-0.3',source).stdout.decode())
        self.assertIn('record<size:u64,value:u64>',formatted)

    def test_cycles_duplicates_reserved_and_scope_fail_cross_runtime(self):
        definitions=['alias size = size\n','alias size = word\nalias word = size\n',
                     'alias size = u64\nalias size = u8\n','alias u64 = u8\nalias size = u64\n',
                     'alias size = ghost\n','alias size = u64\nalias unused = ghost\n']
        for aliases in definitions:
            source=BASE.format(aliases=aliases,block='')
            with self.subTest(aliases=aliases):
                with self.assertRaises(BoundedSyntaxError):compile_g_bounded_0_3(source)
                p=self.native('compile-g-bounded-0.3',source)
                self.assertNotEqual(0,p.returncode)
        source=BASE.format(aliases='',block='').replace('    return answer','alias size = u64\n    return answer')
        with self.assertRaises(BoundedSyntaxError):compile_g_bounded_0_3(source)
        self.assertNotEqual(0,self.native('compile-g-bounded-0.3',source).returncode)

    def test_alias_expansion_limits_fail_before_exponential_allocation(self):
        aliases='alias a0 = u64\n'+''.join(f'alias a{i} = tuple<a{i-1},a{i-1}>\n' for i in range(1,25))
        source=BASE.format(aliases=aliases+'alias size = u64\n',block='')
        with self.assertRaisesRegex(AliasError,'expanded alias type limit'):expand(source)
        p=self.native('compile-g-structured-0.3',source)
        self.assertNotEqual(0,p.returncode)
        self.assertIn('expanded alias type limit',p.stderr.decode())
        aliases=''.join(f'alias a{i} = u64\n' for i in range(65))
        with self.assertRaisesRegex(AliasError,'count limit'):expand(BASE.format(aliases=aliases,block=''))
        p=self.native('compile-g-bounded-0.3',BASE.format(aliases=aliases,block=''))
        self.assertNotEqual(0,p.returncode)
        self.assertIn('count limit',p.stderr.decode())

    def test_no_alias_source_is_unchanged_and_literals_not_rewritten(self):
        source=BASE.format(aliases='',block='').replace('size','u64')
        self.assertEqual((source,[]),expand(source))
        source=BASE.format(aliases='alias size = u64\n',block='').replace('    return answer','    let text:string<32> = "alias size = u8"\n    return answer')
        expanded,_=expand(source)
        self.assertIn('"alias size = u8"',expanded)
        compile_g_bounded_0_3(source)
