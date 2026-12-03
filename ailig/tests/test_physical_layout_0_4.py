"""Independent target layout witnesses, including checked resource admission."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from ailig import physical_layout_0_4 as physical
from ailig.validator import ValidationError, canonical_bytes, canonical_hash

BIN=Path(__file__).parents[1]/'validator-rs/target/debug'/('ailig-validator.exe' if os.name=='nt' else 'ailig-validator')


def primitive(name): return {'kind':'primitive','name':name}


def request(node, profile='systems', bits=64, endian='little', representation='native'):
    return {'profile':profile,'target':{'pointer_bits':bits,'endianness':endian,'maximum_alignment':16},
            'type':node,'representation':representation}


class PhysicalLayoutTests(unittest.TestCase):
    def native(self, command, value, fails=False):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'input.json';path.write_bytes(canonical_bytes(value))
            result=subprocess.run([str(BIN),command,str(path)],capture_output=True,timeout=30)
        if fails:
            self.assertNotEqual(0,result.returncode)
            self.assertNotIn(b'panicked',result.stderr)
            self.assertFalse(result.stdout)
            return
        self.assertEqual(0,result.returncode,result.stderr.decode())
        return json.loads(result.stdout)

    def both(self,value):
        layout=physical.build(value)
        self.assertEqual(layout,self.native('build-physical-layout-0.4',value))
        self.assertEqual(layout,physical.validate(layout))
        self.assertEqual({'valid':True},self.native('check-physical-layout-0.4',layout))
        return layout['layout']

    def reject(self,value):
        with self.assertRaises(ValidationError):physical.build(value)
        self.native('build-physical-layout-0.4',value,True)

    def test_scalar_and_pointer_widths_in_both_endiannesses(self):
        for bits in (32,64):
            for endian in ('little','big'):
                for name,size in [('unit',0),('bool',1),('char',4),('f32',4),('f64',8),('address',bits//8)]+[(f'{sign}{width}',width//8) for sign in ('u','i') for width in (8,16,32,64,128)]:
                    node=self.both(request(primitive(name),bits=bits,endian=endian))
                    self.assertEqual(size,node['size_bytes'])
                pointer={'kind':'pointer','address_space':'ram','mutable':True,'target':primitive('u64')}
                self.assertEqual(bits//8,self.both(request(pointer,bits=bits,endian=endian))['size_bytes'])
                reference={'kind':'reference','region':'arena','access':'unique','target':primitive('u64')}
                self.assertEqual(bits//8,self.both(request(reference,bits=bits,endian=endian))['size_bytes'])
                self.assertEqual(bits//4,self.both(request({'kind':'slice','element':primitive('u8')},bits=bits,endian=endian))['size_bytes'])

    def test_record_tuple_array_padding_and_packed_unaligned_subobjects(self):
        fields=[{'name':'a','type':primitive('u8')},{'name':'b','type':primitive('u64')},{'name':'c','type':primitive('u16')}]
        record={'kind':'record','fields':fields}
        normal=self.both(request(record))
        self.assertEqual((24,8),(normal['size_bytes'],normal['alignment']))
        self.assertEqual([0,8,16],[f['offset_bytes'] for f in normal['fields']])
        packed=self.both(request(record,representation='packed'))
        self.assertEqual((11,1),(packed['size_bytes'],packed['alignment']))
        self.assertEqual([0,1,9],[f['offset_bytes'] for f in packed['fields']])
        array=self.both(request({'kind':'array','element':record,'length':3}))
        self.assertEqual((72,24),(array['size_bytes'],array['stride_bytes']))
        tup=self.both(request({'kind':'tuple','elements':[f['type'] for f in fields]}))
        self.assertEqual(normal['size_bytes'],tup['size_bytes'])
        zero=self.both(request({'kind':'array','element':primitive('u64'),'length':0}))
        self.assertEqual((0,8),(zero['size_bytes'],zero['alignment']))

    def test_variant_tags_payload_padding_and_bounded_buffers(self):
        variant={'kind':'variant','cases':[{'name':'empty','type':primitive('unit')},{'name':'full','type':primitive('u64')}]}
        layout=self.both(request(variant))
        self.assertEqual((16,8,4,8),(layout['size_bytes'],layout['alignment'],layout['tag_bytes'],layout['payload_offset_bytes']))
        packed=self.both(request(variant,representation='packed'))
        self.assertEqual((12,1,4),(packed['size_bytes'],packed['alignment'],packed['payload_offset_bytes']))
        for node in ({'kind':'option','value':primitive('u64')},{'kind':'result','ok':primitive('u64'),'error':primitive('bool')}):
            self.assertEqual(16,self.both(request(node))['size_bytes'])
        for bits in (32,64):
            for node in ({'kind':'bytes','max_bytes':5},{'kind':'string','max_utf8_bytes':5,'normalization':'none'}):
                layout=self.both(request(node,bits=bits))
                self.assertEqual(bits//8,layout['length_bytes'])
                self.assertEqual(5,layout['capacity_bytes'])
                self.assertEqual(12 if bits==32 else 16,layout['size_bytes'])

    def test_profile_gates_target_bounds_and_allocation_bombs_fail_closed(self):
        for profile in ('pure','hosted'):
            self.reject(request(primitive('u64'),profile=profile,representation='packed'))
        self.reject(request({'kind':'slice','element':primitive('u8')},profile='pure'))
        for bits in (True,0,128):self.reject(request(primitive('u8'),bits=bits))
        for capacity in (1048577,2**64-1):
            self.reject(request({'kind':'array','element':primitive('u128'),'length':capacity}))
        self.reject(request({'kind':'array','element':primitive('u128'),'length':65537}))
        self.assertEqual(1048576,self.both(request({'kind':'array','element':primitive('u128'),'length':65536}))['size_bytes'])
        deep=primitive('u8')
        for _ in range(40):deep={'kind':'array','element':deep,'length':1}
        self.reject(request(deep))
        cycle={'kind':'array','length':1};cycle['element']=cycle
        with self.assertRaises(ValidationError):physical.build(request(cycle))

    def test_forged_layout_with_rehashed_offsets_is_rejected(self):
        original=physical.build(request({'kind':'record','fields':[{'name':'a','type':primitive('u8')},{'name':'b','type':primitive('u64')}]}))
        forged=deepcopy(original);forged['layout']['fields'][1]['offset_bytes']=1
        forged['layout_sha256']=canonical_hash({k:v for k,v in forged.items() if k!='layout_sha256'})
        with self.assertRaises(ValidationError):physical.validate(forged)
        self.native('check-physical-layout-0.4',forged,True)
        scalar=physical.build(request(primitive('bool')))
        scalar['layout']['size_bytes']=True
        with self.assertRaises(ValidationError):physical.validate(scalar)
        self.native('check-physical-layout-0.4',scalar,True)
