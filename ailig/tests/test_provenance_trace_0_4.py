"""Compare complete independent context receipts and fail-closed traces."""
from copy import deepcopy
import unittest
from ailig import provenance_trace_0_4 as trace
from ailig.tests import test_physical_layout_0_4 as native_helpers
from ailig.tests.test_provenance_memory_0_4 import fixture, U64, OPS
from ailig.validator import ValidationError, canonical_bytes, canonical_hash


def allocation(name='value',node=U64,value=7,region='local',initialized=True,capability=None,representation='native'):
    return dict(op='allocate',name=name,region=region,type=node,value=value,initialized=initialized,
                capability=capability,representation=representation,result='owner-'+name)


def borrow(allocation='value',access='unique',result='ref'):
    return dict(op='borrow',allocation=allocation,access=access,result=result)


def unsafe():return dict(op='unsafe-enter',operations=OPS,obligations=['modeled provenance, bounds, alignment and initialization remain checked'])


def request(events,profile='systems',bits=64):
    memory=fixture(profile,bits)
    caps=[{key:value for key,value in cap.items() if key not in ('allocations','bytes')} for cap in memory.capabilities.values()]
    return dict(memory=memory.model,capabilities=caps,events=events)


class ProvenanceTraceTests(unittest.TestCase):
    native=native_helpers.PhysicalLayoutTests.native

    def both(self,events,**options):
        value=request(events,**options);before=deepcopy(value)
        receipt=trace.execute(value)
        self.assertEqual(before,value,'trace request must remain immutable')
        rust=self.native('execute-provenance-memory-trace-0.4',value)
        self.assertEqual(canonical_bytes(receipt),canonical_bytes(rust))
        return receipt

    def reject(self,events,**options):
        value=request(events,**options);before=deepcopy(value)
        with self.assertRaises(ValidationError):trace.execute(value)
        self.assertEqual(before,value)
        self.native('execute-provenance-memory-trace-0.4',value,True)

    def test_lifecycle_and_bytes_have_identical_receipts_in_four_profiles(self):
        events=[allocation(),borrow(),dict(op='write',type=U64,handle='ref',value=9),
                dict(op='read',type=U64,handle='ref',result='answer'),dict(op='end-borrow',handle='ref'),dict(op='free',allocation='value')]
        for profile in ('pure','hosted','systems','freestanding'):
            for bits in (32,64):
                receipt=self.both(events,profile=profile,bits=bits)
                self.assertEqual(9,next(v['value'] for v in receipt['values'] if v['name']=='answer'))
                self.assertEqual('',receipt['state']['allocations'][0]['bytes_hex'])

    def test_disjoint_subobjects_and_reborrow_parent_suspension(self):
        node={'kind':'record','fields':[{'name':'a','type':U64},{'name':'b','type':U64}]}
        prefix=[allocation('pair',node,{'a':1,'b':2}),borrow('pair'),
            dict(op='field',handle='ref',name='a',result='a'),dict(op='field',handle='ref',name='b',result='b'),
            dict(op='reborrow',handle='a',access='unique',result='child-a'),dict(op='reborrow',handle='b',access='unique',result='child-b')]
        self.reject(prefix+[dict(op='write',type=U64,handle='a',value=3)])
        self.both(prefix+[dict(op='write',type=U64,handle='child-a',value=7),dict(op='write',type=U64,handle='child-b',value=9),
            dict(op='end-borrow',handle='child-a'),dict(op='end-borrow',handle='child-b'),dict(op='read',type=node,handle='ref',result='pair-value')])

    def test_call_parameter_protection_local_escape_and_parent_chain_transfer(self):
        prefix=[allocation(),borrow(),dict(op='frame-enter',handles=['ref'],result='frame')]
        self.reject(prefix+[dict(op='end-borrow',handle='ref')])
        self.reject(prefix+[allocation('inner'),borrow('inner','shared','inner-ref'),dict(op='frame-leave',returned=['inner-ref'])])
        self.both(prefix+[dict(op='reborrow',handle='ref',access='unique',result='child'),
            dict(op='reborrow',handle='child',access='shared',result='grandchild'),dict(op='frame-leave',returned=['grandchild']),
            dict(op='read',type=U64,handle='grandchild',result='answer'),dict(op='end-borrow',handle='grandchild'),
            dict(op='end-borrow',handle='child'),dict(op='write',type=U64,handle='ref',value=13)])

    def test_unsafe_generation_integer_provenance_and_bounds_negatives(self):
        prefix=[allocation(),unsafe(),dict(op='raw',allocation='value',mutable=True,result='raw')]
        self.reject([allocation(),dict(op='raw',allocation='value',mutable=True,result='raw')])
        self.reject(prefix+[dict(op='free',allocation='value'),allocation('other'),
            dict(op='read',type=U64,handle='raw',result='answer')])
        for address in (0,4096):
            self.reject(prefix+[dict(op='from-address',type=U64,address=address,address_space='ram',mutable=True,result='integer'),
                dict(op='read',type=U64,handle='integer',result='answer')])
        for delta in (1,8):
            self.reject(prefix+[dict(op='offset',handle='raw',delta=delta,result='offset'),dict(op='read',type=U64,handle='offset',result='answer')])
        self.reject(prefix+[dict(op='offset',handle='raw',delta=9,result='offset')])
        self.both(prefix+[dict(op='write',type=U64,handle='raw',value=19),dict(op='read',type=U64,handle='raw',result='answer'),dict(op='unsafe-leave')])

    def test_stored_reference_sidecar_and_initializer_escape(self):
        ref={'kind':'reference','region':'local','access':'shared','target':U64}
        prefix=[allocation(),borrow(access='shared')]
        slot=dict(op='allocate-register',name='slot',region='local',type=ref,value_register='ref',capability=None,representation='native',result='slot-owner')
        events=prefix+[slot,borrow('slot','shared','slot-ref'),dict(op='read',type=ref,handle='slot-ref',result='loaded'),dict(op='read',type=U64,handle='loaded',result='answer')]
        self.both(events)
        self.reject(events+[dict(op='end-borrow',handle='ref')])
        escape={**slot,'region':'heap','capability':'allocator'}
        self.reject(prefix+[escape])

    def test_initialization_and_safe_aliasing_negatives(self):
        prefix=[allocation(region='scratch',initialized=False),unsafe(),dict(op='raw',allocation='value',mutable=True,result='raw')]
        self.reject(prefix+[dict(op='read',type=U64,handle='raw',result='answer')])
        self.both(prefix+[dict(op='write',type=U64,handle='raw',value=23),borrow(access='shared'),dict(op='read',type=U64,handle='ref',result='answer')])
        self.reject([allocation(),borrow(),borrow(access='shared',result='other')])
        self.reject([allocation(),borrow(),dict(op='free',allocation='value')])
        self.reject([allocation(),dict(op='free',allocation='value'),dict(op='free',allocation='value')])

    def test_resource_and_unknown_event_members_fail_closed(self):
        self.reject([{**allocation(),'unknown':True}])
        self.reject([allocation(),dict(op='pointer-magic',handle='ref')])
        self.reject([allocation(region='heap')])
        self.both([allocation(region='heap',capability='allocator')])

    def test_borrowed_slice_bounds_storage_and_nested_array_elements(self):
        node={'kind':'array','element':U64,'length':4}
        prefix=[allocation(node=node,value=[3,5,7,9]),borrow(),dict(op='slice',handle='ref',start=1,length=2,result='slice')]
        for profile in ('hosted','systems','freestanding'):
            self.both(prefix+[dict(op='slice-index',slice_register='slice',index=1,result='element'),dict(op='write',type=U64,handle='element',value=17)],profile=profile)
        self.reject(prefix,profile='pure')
        self.reject(prefix+[dict(op='slice-index',slice_register='slice',index=2,result='element')])
        matrix={'kind':'array','element':{'kind':'array','element':U64,'length':2},'length':3}
        self.both([allocation(node=matrix,value=[[1,2],[3,4],[5,6]]),borrow(),dict(op='slice',handle='ref',start=1,length=2,result='rows'),
            dict(op='slice-index',slice_register='rows',index=1,result='row'),dict(op='index',handle='row',index=0,length=None,result='element'),
            dict(op='read',type=U64,handle='element',result='answer')])

    def test_zero_sized_slice_logical_extent_cannot_be_expanded(self):
        unit={'kind':'primitive','name':'unit'};array={'kind':'array','element':unit,'length':2}
        prefix=[allocation(node=array,value=[None,None]),borrow(),dict(op='slice',handle='ref',start=0,length=2,result='units')]
        self.both(prefix+[dict(op='slice-index',slice_register='units',index=1,result='unit'),dict(op='read',type=unit,handle='unit',result='answer')])
        self.reject(prefix+[dict(op='slice-index',slice_register='units',index=2,result='unit')])
        # Existing minted h0001 is the slice pointer, but its length is an authority
        # bound too: zero byte size does not authorize a larger logical slice.
        sliced={'kind':'slice','element':unit}
        self.reject(prefix+[allocation('slot',sliced,{'pointer':{'id':'h0001','address':4096},'length':1000})])
        self.both([allocation(node=array,value=[None,None]),borrow(),dict(op='slice',handle='ref',start=2,length=0,result='empty')])

    def test_variant_projection_guards_and_inactive_case(self):
        node={'kind':'variant','cases':[{'name':'a','type':U64},{'name':'b','type':U64}]}
        prefix=[allocation(node=node,value={'case':'a','value':5}),borrow()]
        self.both(prefix+[dict(op='case',handle='ref',name='a',result='payload'),dict(op='read',type=U64,handle='payload',result='answer')])
        self.reject(prefix+[dict(op='case',handle='ref',name='b',result='payload')])
        self.reject(prefix+[dict(op='case',handle='ref',name='a',result='payload'),dict(op='write',type=node,handle='ref',value={'case':'b','value':9}),
            dict(op='read',type=U64,handle='payload',result='answer')])

    def test_public_schemas_and_replayed_receipt_reject_rehashed_mutation(self):
        from jsonschema import Draft202012Validator
        from referencing import Registry,Resource
        from referencing.jsonschema import DRAFT202012
        from pathlib import Path
        import json
        root=Path(__file__).parents[1]/'schemas';resources=[]
        for path in root.glob('*.schema.json'):
            schema=json.loads(path.read_text(encoding='utf-8'))
            resources.append((schema['$id'],Resource.from_contents(schema,default_specification=DRAFT202012)))
        registry=Registry().with_resources(resources)
        value=request([allocation(),borrow(),dict(op='read',type=U64,handle='ref',result='answer')])
        receipt=trace.execute(value)
        for filename,artifact in [('provenance-memory-trace-0.4.schema.json',value),('provenance-memory-state-0.4.schema.json',receipt['state']),('provenance-memory-receipt-0.4.schema.json',receipt)]:
            schema=json.loads((root/filename).read_text(encoding='utf-8'));Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema,registry=registry).validate(artifact)
        self.assertEqual(receipt,trace.validate_receipt(receipt,value))
        self.assertEqual({'valid':True},self.native('check-provenance-memory-receipt-0.4',{'trace':value,'receipt':receipt}))
        forged=deepcopy(receipt);forged['state']['total_bytes']+=1
        forged['state']['state_sha256']=canonical_hash({k:v for k,v in forged['state'].items() if k!='state_sha256'})
        forged['receipt_sha256']=canonical_hash({k:v for k,v in forged.items() if k!='receipt_sha256'})
        with self.assertRaises(ValidationError):trace.validate_receipt(forged,value)
        self.native('check-provenance-memory-receipt-0.4',{'trace':value,'receipt':forged},True)
