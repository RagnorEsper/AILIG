"""Primitive byte codecs and real structured SSA/temporal-memory integration."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.memory_access_plan_0_3 import build_memory_access_plan_0_3
from ailig.memory_model_0_3 import build_memory_model_0_3
from ailig.memory_program_0_3 import build_memory_program_0_3
from ailig.memory_value_program_0_3 import build_memory_value_program_0_3,execute_memory_value_program_0_3,_node_layout
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_memory_schedule_0_4 import build_structured_memory_schedule_0_4
from ailig.structured_memory_unified_0_4 import build_structured_memory_unified_plan_0_4
from ailig.structured_memory_ssa_0_4 import build_structured_memory_ssa_plan_0_4,execute_structured_memory_ssa_plan_0_4
from ailig.tests.test_memory_access_plan_0_3 import plan as baseline_plan
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.typed_module_0_2 import build_typed_module_interface
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.validator import canonical_bytes,ValidationError

ROOT=Path(__file__).parents[1]
BIN=ROOT/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')


def fixture(node,value,endianness='little',initial=None):
    base=baseline_plan()
    descriptor=build_language_type_descriptor('hosted',node)
    types={t['type_sha256']:t for t in [*base['interface']['types'],descriptor]}
    interface=build_typed_module_interface('memory.primitives','hosted',sorted(types.values(),key=lambda t:t['type_sha256']),base['interface']['functions'])
    original=base['program']['memory']
    size,alignment,_=_node_layout(node,'$')
    target={**original['target'],'endianness':endianness}
    layouts=[{'type_sha256':descriptor['type_sha256'],'size_bytes':size,'alignment':alignment,'endianness':endianness,'representation':'semantic','unsafe':False}]
    memory=build_memory_model_0_3('hosted',target,original['regions'],original['loans'],layouts,[])
    program=build_memory_program_0_3(memory,base['program']['operations'])
    accesses=[{'operation_id':name,'kind':kind,'loan':'request-view','type_sha256':descriptor['type_sha256'],'offset_bytes':0 if initial is None or kind=='write' else size} for name,kind in [('write','write'),('read-left','read'),('read-right','read')]]
    allocations=[{'region':'request','capacity_bytes':size*2,'capability':{'id':'primitive-allocation','allocator':'stack','max_allocations':1,'max_bytes':size*2,'alignment':alignment}}]
    plan=build_memory_access_plan_0_3(interface,program,allocations,accesses)
    raw=bytes(size*2) if initial is None else bytes(size)+initial
    return build_memory_value_program_0_3(plan,[{'region':'request','bytes_hex':raw.hex()}],[{'operation_id':'write','value':value}])


def ssa_fixture(width,endianness):
    source=f'''ailig 0.3
module memory.float
profile pure
export fn main(left:f{width}, right:f{width}) -> f{width}
  block entry(left:f{width}, right:f{width})
    let sum:f{width} = float.soft.f{width}.add left right
    return sum
end
'''
    pure,bodies,_=compile_g_structured_0_3(source)
    descriptors=[build_language_type_descriptor_0_3('hosted',t['type']) for t in pure['types']]
    identities={old['type_sha256']:new['type_sha256'] for old,new in zip(pure['types'],descriptors)}
    def convert(value):
        if isinstance(value,dict):return {k:convert(v) for k,v in value.items()}
        if isinstance(value,list):return [convert(v) for v in value]
        if isinstance(value,str):return identities.get(value,value)
        return value
    interface=build_typed_module_interface_0_3('memory.float','hosted',sorted(descriptors,key=lambda t:t['type_sha256']),convert(pure['functions']))
    hosted={name:build_structured_function_body_0_3(interface,name,b['entry_block'],convert(b['blocks'])) for name,b in bodies.items()}
    module=build_structured_linked_module_0_3(interface,hosted,['main'])
    identity=next(t['type_sha256'] for t in interface['types'] if t['type']=={'kind':'primitive','name':f'f{width}'})
    base=baseline_plan();original=base['program']['memory'];size=width//8
    memory=build_memory_model_0_3('hosted',{**original['target'],'endianness':endianness},original['regions'],original['loans'],[{'type_sha256':identity,'size_bytes':size,'alignment':size,'endianness':endianness,'representation':'semantic','unsafe':False}],[])
    ops={o['id']:o for o in base['program']['operations']}
    placements=[]
    for name,event,anchor,order in [('create','before-operation','sum',0),('borrow','before-operation','sum',1),('read-left','before-operation','sum',2),('read-right','before-operation','sum',3),('write','after-operation','sum',0),('release-loan','before-terminator','return',0),('release-region','before-terminator','return',1)]:
        placements.append({'operation':ops[name],'function':'main','block':'entry','event':event,'anchor':anchor,'occurrence':0,'order':order})
    placements.sort(key=lambda p:(p['function'],p['block'],p['event'],p['anchor'],p['occurrence'],p['order']))
    schedule=build_structured_memory_schedule_0_4(module,memory,placements)
    zero={'bits':'0'*(width//4)}
    arguments=[{'type_sha256':identity,'value':zero},{'type_sha256':identity,'value':zero}]
    limits=build_structured_linked_execution_limits_0_3(8,100,100,128,512)
    allocations=[{'region':'request','capacity_bytes':size*3,'capability':{'id':'float-allocation','allocator':'stack','max_allocations':1,'max_bytes':size*3,'alignment':size}}]
    accesses=[{'operation_id':name,'kind':kind,'loan':'request-view','type_sha256':identity,'offset_bytes':offset*size} for name,kind,offset in [('read-left','read',1),('read-right','read',2),('write','write',0)]]
    raw=bytes(size)+int('40e00000' if width==32 else '401c000000000000',16).to_bytes(size,endianness)+int('41100000' if width==32 else '4022000000000000',16).to_bytes(size,endianness)
    unified=build_structured_memory_unified_plan_0_4(schedule,'main',arguments,limits,allocations,accesses,[{'region':'request','bytes_hex':raw.hex()}],[{'operation_id':'write','value':zero}])
    reads=[{'operation_id':'read-'+name,'target':'parameter','function':'main','parameter':name,'type_sha256':identity} for name in ('left','right')]
    return build_structured_memory_ssa_plan_0_4(unified,reads,[{'operation_id':'write','source':'return','type_sha256':identity}],4)


class MemoryPrimitiveTests(unittest.TestCase):
    def rust(self,command,value,fails=False):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'program.json';path.write_bytes(canonical_bytes(value))
            process=subprocess.run([str(BIN),command,str(path)],capture_output=True,timeout=20)
        if fails:self.assertNotEqual(0,process.returncode);return
        self.assertEqual(0,process.returncode,process.stderr.decode())
        return json.loads(process.stdout)

    def test_integer_char_float_codecs_and_endianness(self):
        cases=[('bool',True),('char','🦀'),('f32',{'bits':'80000000'}),('f64',{'bits':'7ff8000000000000'})]
        for width in (8,16,32,64,128):
            cases.extend([(f'u{width}',(1<<width)-1),(f'i{width}',-(1<<(width-1)))])
        for name,value in cases:
            for endian in ('little','big'):
                program=fixture({'kind':'primitive','name':name},value,endian)
                receipt=execute_memory_value_program_0_3(program)
                self.assertEqual(value,receipt['reads'][0]['value'])
                self.assertEqual(receipt,self.rust('execute-memory-value-program-0.3',program))

    def test_float_nested_array_record_preserves_bits_and_padding(self):
        node={'kind':'record','fields':[{'name':'active','type':{'kind':'primitive','name':'bool'}},{'name':'samples','type':{'kind':'array','element':{'kind':'primitive','name':'f64'},'length':2}}]}
        value={'active':True,'samples':[{'bits':'8000000000000000'},{'bits':'7ff0000000000000'}]}
        for endian in ('little','big'):
            program=fixture(node,value,endian)
            receipt=execute_memory_value_program_0_3(program)
            self.assertEqual(value,receipt['reads'][0]['value'])
            self.assertEqual(receipt,self.rust('execute-memory-value-program-0.3',program))

    def test_invalid_physical_nan_and_unicode_scalar_rejected(self):
        for name,value,raw in [('f32',{'bits':'00000000'},'7fa00001'),('f64',{'bits':'0000000000000000'},'fff8000000000000'),('char','a','0000d800')]:
            for endian in ('little','big'):
                initial=int(raw,16).to_bytes(len(raw)//2,endian)
                program=fixture({'kind':'primitive','name':name},value,endian,initial)
                with self.assertRaises(ValidationError):execute_memory_value_program_0_3(program)
                self.rust('execute-memory-value-program-0.3',program,fails=True)

    def test_structured_ssa_reads_adds_and_writes_float_bytes(self):
        for width in (32,64):
            for endian in ('little','big'):
                program=ssa_fixture(width,endian)
                receipt=execute_structured_memory_ssa_plan_0_4(program)
                expected={'bits':'41800000' if width==32 else '4030000000000000'}
                self.assertEqual(expected,receipt['result']['value'])
                self.assertEqual(expected,receipt['write_bindings'][0]['value'])
                self.assertEqual(receipt,self.rust('execute-structured-memory-ssa-0.4',program))


if __name__=='__main__':unittest.main()
