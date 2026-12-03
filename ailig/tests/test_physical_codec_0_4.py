"""Physical byte roundtrips and negative representations across both runtimes."""
from copy import deepcopy
from ailig import physical_layout_0_4 as physical, physical_codec_0_4 as codec
from ailig.tests import test_physical_layout_0_4 as helpers
from ailig.validator import ValidationError

primitive=helpers.primitive
request=helpers.request


class PhysicalCodecTests(helpers.PhysicalLayoutTests):
    # Reuse the native harness, not the base layout test cases.
    test_forged_layout_with_rehashed_offsets_is_rejected=None
    test_profile_gates_target_bounds_and_allocation_bombs_fail_closed=None
    test_record_tuple_array_padding_and_packed_unaligned_subobjects=None
    test_scalar_and_pointer_widths_in_both_endiannesses=None
    test_variant_tags_payload_padding_and_bounded_buffers=None

    def roundtrip(self,node,value,**options):
        layout=physical.build(request(node,**options))
        encoded=codec.encode(layout,value)
        self.assertEqual(encoded,self.native('encode-physical-value-0.4',{'layout':layout,'value':value}))
        self.assertEqual(value,codec.decode(layout,encoded))
        self.assertEqual(value,self.native('decode-physical-value-0.4',{'layout':layout,'payload':encoded}))
        return layout,encoded

    def bad_payload(self,layout,payload):
        with self.assertRaises(ValidationError):codec.decode(layout,payload)
        self.native('decode-physical-value-0.4',{'layout':layout,'payload':payload},True)

    def test_scalars_preserve_integer_extremes_float_bits_and_unicode(self):
        cases=[('unit',None),('bool',True),('char','🦀'),('address',2**32-1),
               ('f32',{'bits':'80000000'}),('f64',{'bits':'7ff8000000000000'})]
        for sign in ('u','i'):
            for width in (8,16,32,64,128):
                cases.append((f'{sign}{width}',2**width-1 if sign=='u' else -(2**(width-1))))
        for endian in ('little','big'):
            for name,value in cases:
                with self.subTest(name=name,endian=endian):self.roundtrip(primitive(name),value,endian=endian)

    def test_nested_products_variants_and_bounded_buffers(self):
        variant={'kind':'variant','cases':[{'name':'empty','type':primitive('unit')},
                {'name':'full','type':{'kind':'tuple','elements':[primitive('u64'),primitive('bool')]}}]}
        node={'kind':'record','fields':[{'name':'data','type':{'kind':'bytes','max_bytes':7}},
             {'name':'name','type':{'kind':'string','max_utf8_bytes':8,'normalization':'none'}},
             {'name':'payload','type':variant}]}
        for bits in (32,64):
            for endian in ('little','big'):
                for representation in ('native','packed'):
                    for case in ({'case':'empty','value':None},{'case':'full','value':[2**64-1,True]}):
                        self.roundtrip(node,{'data':{'bytes':'YWJj'},'name':'é🦀','payload':case},bits=bits,endian=endian,representation=representation)
        for node,values in [({'kind':'option','value':primitive('u64')},[{'case':'none'},{'case':'some','value':9}]),
            ({'kind':'result','ok':primitive('u64'),'error':primitive('bool')},[{'case':'ok','value':9},{'case':'error','value':False}])]:
            for value in values:self.roundtrip(node,value)

    def test_invalid_tags_padding_buffers_scalars_and_sidecars_are_rejected(self):
        node={'kind':'record','fields':[{'name':'a','type':primitive('u8')},{'name':'b','type':primitive('u64')}]}
        layout,encoded=self.roundtrip(node,{'a':1,'b':2})
        bad=deepcopy(encoded);bad['bytes_hex']=bad['bytes_hex'][:2]+'ff'+bad['bytes_hex'][4:]
        self.bad_payload(layout,bad)
        bad=deepcopy(encoded);bad['relocations']=[{'offset_bytes':0,'handle':{}}];self.bad_payload(layout,bad)
        for node,value,badhex in [
            (primitive('bool'),True,'02'),(primitive('char'),'a','00d80000'),
            (primitive('f32'),{'bits':'00000000'},'0100807f')]:
            layout,_=self.roundtrip(node,value)
            self.bad_payload(layout,{'bytes_hex':badhex,'relocations':[]})
        node={'kind':'option','value':primitive('u64')};layout,encoded=self.roundtrip(node,{'case':'none'})
        bad=deepcopy(encoded);bad['bytes_hex']='02000000'+bad['bytes_hex'][8:];self.bad_payload(layout,bad)
        bad=deepcopy(encoded);bad['bytes_hex']=bad['bytes_hex'][:-2]+'01';self.bad_payload(layout,bad)
        node={'kind':'string','max_utf8_bytes':4,'normalization':'none'};layout,encoded=self.roundtrip(node,'a')
        for word in ('0500000000000000','0100000000000000'):
            bad=deepcopy(encoded);bad['bytes_hex']=word+'ff'+bad['bytes_hex'][18:];self.bad_payload(layout,bad)

    def test_provenance_requires_context_and_survives_storage_as_a_sidecar(self):
        node={'kind':'reference','region':'arena','access':'shared','target':primitive('u64')}
        layout=physical.build(request(node))
        handle={'allocation':'a','generation':1,'address':4096,'offset_bytes':0,'lower_bytes':0,'upper_bytes':8,'loan':'l','address_space':'ram'}
        def checker(node,value,extent):
            if value!=handle or extent is not None:raise ValidationError('$.handle','untrusted handle')
        with self.assertRaises(ValidationError):codec.encode(layout,handle)
        self.native('encode-physical-value-0.4',{'layout':layout,'value':handle},True)
        payload=codec.encode(layout,handle,checker)
        self.assertEqual('0010000000000000',payload['bytes_hex'])
        self.assertEqual([{'offset_bytes':0,'handle':handle}],payload['relocations'])
        self.assertEqual(handle,codec.decode(layout,payload,checker))
        self.bad_payload(layout,payload)
        for key in ('bytes_hex','relocations'):
            bad=deepcopy(payload)
            if key=='bytes_hex':bad[key]='0810000000000000'
            else:bad[key]=[]
            with self.assertRaises(ValidationError):codec.decode(layout,bad,checker)

    def test_zero_sized_expansion_bomb_rejected_before_decode(self):
        node={'kind':'array','element':{'kind':'array','element':primitive('unit'),'length':1048576},'length':1048576}
        self.reject(request(node))

    def test_full_one_mib_physical_payload_roundtrip_exceeds_old_wire_budget(self):
        node={'kind':'array','element':primitive('u128'),'length':65536}
        layout,encoded=self.roundtrip(node,[0]*65536)
        self.assertEqual(2*1048576,len(encoded['bytes_hex']))
