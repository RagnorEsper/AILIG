"""Authority foundation witnesses; source/CIR and Rust context remain separate gates."""
from copy import deepcopy
import unittest
from ailig.provenance_memory_0_4 import Memory
from ailig.memory_model_0_3 import build_memory_model_0_3
from ailig.tests.test_physical_layout_0_4 import primitive
from ailig.validator import ValidationError

U64=primitive('u64')
OPS=['memory.assume-initialized','memory.pointer-dereference','memory.raw-cast']


def fixture(profile='systems',bits=64):
    def region(name,storage,lifetime,allocation,access='unique',initialization='initialized',unsafe=False):
        return dict(name=name,storage=storage,lifetime=lifetime,allocation=allocation,access=access,initialization=initialization,unsafe=unsafe)
    regions=[region('heap','heap','dynamic','capability'),region('local','stack','lexical','implicit-stack')]
    if profile in ('systems','freestanding'):regions.append(region('scratch','stack','lexical','implicit-stack',initialization='uninitialized',unsafe=True))
    regions.append(region('static','static','static','static-image',access='shared',initialization='zeroed'))
    model=build_memory_model_0_3(profile,dict(pointer_bits=bits,endianness='little',maximum_alignment=16),regions,[],[],OPS if profile in ('systems','freestanding') else [])
    caps=[dict(id='allocator',region='heap',max_allocations=8,max_bytes=4096,alignment=16)]
    return Memory(model,caps)


class ProvenanceMemoryTests(unittest.TestCase):
    def reject_unchanged(self,memory,fn):
        before=memory.snapshot()
        with self.assertRaises(ValidationError):fn()
        self.assertEqual(before,memory.snapshot())

    def test_reference_read_write_aliasing_and_end_in_all_profiles(self):
        for profile in ('pure','hosted','systems','freestanding'):
            memory=fixture(profile);memory.allocate('value','local',U64,7,initialized=True)
            unique=memory.borrow('value','unique');self.assertEqual(7,memory.read(U64,unique))
            memory.write(U64,unique,9);self.assertEqual(9,memory.read(U64,unique))
            self.reject_unchanged(memory,lambda:memory.borrow('value','shared'))
            memory.end_borrow(unique)
            self.reject_unchanged(memory,lambda:memory.read(U64,unique))
            left=memory.borrow('value','shared');right=memory.borrow('value','shared')
            self.assertEqual(9,memory.read(U64,left));self.assertEqual(9,memory.read(U64,right))
            self.reject_unchanged(memory,lambda:memory.write(U64,left,1))
            self.reject_unchanged(memory,lambda:memory.free('value'))
            memory.end_borrow(left);memory.end_borrow(right);memory.free('value')
            self.reject_unchanged(memory,lambda:memory.free('value'))

    def test_disjoint_subobject_reborrows_suspend_only_conflicting_access(self):
        memory=fixture();node={'kind':'record','fields':[{'name':'a','type':U64},{'name':'b','type':U64}]}
        memory.allocate('pair','local',node,{'a':1,'b':2},initialized=True)
        root=memory.borrow('pair','unique');a=memory.field(root,'a');b=memory.field(root,'b')
        child_a=memory.reborrow(a,'unique');child_b=memory.reborrow(b,'unique')
        self.reject_unchanged(memory,lambda:memory.write(U64,a,3))
        memory.write(U64,child_a,7);memory.write(U64,child_b,9)
        self.reject_unchanged(memory,lambda:memory.end_borrow(root))
        memory.end_borrow(child_a);memory.end_borrow(child_b)
        self.assertEqual({'a':7,'b':9},memory.read(node,root))

    def test_array_bounds_and_handle_claims_cannot_be_forged(self):
        memory=fixture();node={'kind':'array','element':U64,'length':2}
        memory.allocate('array','local',node,[3,5],initialized=True);root=memory.borrow('array')
        self.assertEqual(5,memory.read(U64,memory.index(root,1)))
        for index in (-1,2,True):self.reject_unchanged(memory,lambda:memory.index(root,index))
        forged=deepcopy(root);forged['address']+=8
        self.reject_unchanged(memory,lambda:memory.read(node,forged))
        self.reject_unchanged(memory,lambda:memory.read(U64,root))

    def test_raw_access_requires_lexical_unsafe_and_generation_survives_reuse(self):
        memory=fixture();memory.allocate('value','local',U64,7,initialized=True)
        self.reject_unchanged(memory,lambda:memory.raw('value',True))
        memory.enter_unsafe(OPS,['modeled RAM bounds, alignment, lifetime and initialization checked'])
        raw=memory.raw('value',True);memory.write(U64,raw,9)
        self.assertEqual(9,memory.read(U64,raw))
        memory.free('value');memory.allocate('value','local',U64,13,initialized=True)
        self.reject_unchanged(memory,lambda:memory.read(U64,raw))
        memory.leave_unsafe()

    def test_integer_cast_does_not_mint_provenance_or_bypass_alignment(self):
        memory=fixture();memory.allocate('value','local',U64,7,initialized=True)
        memory.enter_unsafe(OPS,['casts preserve bounds and known invalid accesses remain rejected'])
        raw=memory.raw('value',True)
        integer_only=memory.from_address(U64,raw['address'],mutable=True)
        self.reject_unchanged(memory,lambda:memory.read(U64,integer_only))
        misaligned=memory.with_address(raw,raw['address']+1)
        self.reject_unchanged(memory,lambda:memory.read(U64,misaligned))
        past=memory.with_address(raw,raw['address']+8)
        self.reject_unchanged(memory,lambda:memory.read(U64,past))
        self.reject_unchanged(memory,lambda:memory.with_address(raw,raw['address']+9))
        self.reject_unchanged(memory,lambda:memory.from_address(U64,2**64))
        memory.leave_unsafe()

    def test_initialization_and_typed_representation_checked_before_safe_borrow(self):
        memory=fixture();memory.allocate('uninit','scratch',U64)
        self.reject_unchanged(memory,lambda:memory.borrow('uninit'))
        memory.enter_unsafe(OPS,['initialization is established by a complete typed store'])
        raw=memory.raw('uninit',True)
        self.reject_unchanged(memory,lambda:memory.read(U64,raw))
        memory.write(U64,raw,17);self.assertEqual(17,memory.read(U64,memory.borrow('uninit')))
        memory.leave_unsafe()

    def test_allocation_capability_and_static_lifetime(self):
        memory=fixture()
        self.reject_unchanged(memory,lambda:memory.allocate('h','heap',U64,1,initialized=True))
        memory.allocate('h','heap',U64,1,initialized=True,capability='allocator')
        memory.allocate('s','static',U64)
        self.assertEqual(0,memory.read(U64,memory.borrow('s')))
        self.reject_unchanged(memory,lambda:memory.free('s'))

    def test_call_frame_protects_parameters_and_rejects_local_reference_return(self):
        memory=fixture();memory.allocate('outer','local',U64,3,initialized=True);outer=memory.borrow('outer','unique')
        memory.enter_frame([outer])
        self.reject_unchanged(memory,lambda:memory.end_borrow(outer))
        memory.allocate('inner','local',U64,5,initialized=True);inner=memory.borrow('inner')
        self.reject_unchanged(memory,lambda:memory.leave_frame([inner]))
        memory.leave_frame([outer]);self.assertEqual(3,memory.read(U64,outer))
        self.reject_unchanged(memory,lambda:memory.read(U64,inner))
        memory.end_borrow(outer)

    def test_returned_reborrow_transfers_its_parent_chain(self):
        memory=fixture();memory.allocate('outer','local',U64,3,initialized=True);outer=memory.borrow('outer','unique')
        memory.enter_frame([outer]);child=memory.reborrow(outer,'unique');grandchild=memory.reborrow(child,'shared')
        memory.leave_frame([grandchild]);self.assertEqual(3,memory.read(U64,grandchild))
        self.reject_unchanged(memory,lambda:memory.write(U64,outer,4))
        memory.end_borrow(grandchild);memory.end_borrow(child);memory.write(U64,outer,4)

    def test_storing_borrow_preserves_authority_and_blocks_premature_end(self):
        memory=fixture();memory.allocate('value','local',U64,7,initialized=True);borrow=memory.borrow('value')
        ref={'kind':'reference','region':'local','access':'shared','target':U64}
        memory.allocate('slot','local',ref,borrow,initialized=True)
        slot=memory.borrow('slot');loaded=memory.read(ref,slot)
        self.assertEqual(7,memory.read(U64,loaded))
        loaded['id']='forged'
        self.assertEqual(borrow,memory.read(ref,slot))
        self.reject_unchanged(memory,lambda:memory.end_borrow(borrow))
        memory.end_borrow(slot);memory.free('slot');memory.end_borrow(borrow)

    def test_initializer_and_store_cannot_escape_stack_borrows_to_heap(self):
        memory=fixture();memory.allocate('value','local',U64,7,initialized=True);borrow=memory.borrow('value')
        ref={'kind':'reference','region':'local','access':'shared','target':U64}
        self.reject_unchanged(memory,lambda:memory.allocate('escape','heap',ref,borrow,initialized=True,capability='allocator'))

    def test_snapshot_is_detached_and_freed_backing_storage_is_released(self):
        memory=fixture();memory.allocate('value','local',U64,7,initialized=True);borrow=memory.borrow('value')
        state=memory.snapshot();state['allocations'][0]['layout']['type']['name']='bool'
        state['types'][0]['type']['name']='bool'
        self.assertEqual(7,memory.read(U64,borrow))
        memory.end_borrow(borrow);memory.free('value')
        self.assertEqual(0,memory.total_bytes);self.assertEqual(0,memory.layout_bytes)
        self.assertEqual('',memory.snapshot()['allocations'][0]['bytes_hex'])

    def test_type_table_admission_failure_does_not_publish_loan_or_charge(self):
        memory=fixture();memory.allocate('value','local',U64,7,initialized=True)
        memory.enter_unsafe(OPS,['bounded type metadata admission before mutation'])
        raw=memory.raw('value')
        # Distinct legal finite types fill the actual intern table, without
        # allocating their pointees or manufacturing an invalid host state.
        for index in range(100):
            node={'kind':'record','fields':[{'name':f'a{index:03d}.{field:03d}',
                 'type':{'kind':'tuple','elements':[{'kind':'primitive','name':'u8'} for _ in range(16)]}} for field in range(64)]}
            before=memory.snapshot()
            try:memory.cast(raw,node)
            except ValidationError as error:
                self.assertIn('type table budget',str(error));self.assertEqual(before,memory.snapshot());break
        else:self.fail('real type intern budget was not enforced')
